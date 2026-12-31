"""评分规则管理：权重模板、AI 模型接入与参考分开关。

- 模板只作为岗位标准表单的可选起点；不直接改写任何已生效或待确认的岗位标准。
- 系统配置写入 app_setting，启动时覆盖 settings；API Key 不回显、不写审计/日志。
"""
from __future__ import annotations

from contextlib import closing
import json
import math

from . import errors
from .common import require_role, validate_criteria
from .config import settings
from .db import all_, connect
from .domain import get, insert, rows, update
from .security import ts as now_ts

AVAILABLE_RULES = {"weighted-v1": "内置权重计分（按岗位条件权重）"}
PROVIDERS = {
    "deepseek": "DeepSeek（经批准的远端模型）",
    "local": "内置规则分析（演示，不外发）",
    "none": "未配置（一律失败并转人工）",
}


def _now() -> str:
    return now_ts()


def _log(c, u, action, target_ref, before=None, after=None):
    insert(
        c, "audit", job_id=None, application_id=None, actor_id=u["id"], actor_name=u["name"],
        role="评分规则管理员", target_type="系统配置", target_ref=target_ref, action=action,
        before_ref=before, after_ref=after, result="ok", at=_now(),
    )


def _template_out(c, t):
    crit = rows(
        c,
        "SELECT id, seq, label, kind, group_no, logic, weight FROM score_template_criterion "
        "WHERE template_id=? ORDER BY seq",
        t["id"],
    )
    return {
        **t,
        "criteria": crit,
        "total_weight": sum(float(x["weight"] or 0) for x in crit),
    }


def templates_all(c):
    return [
        _template_out(c, x)
        for x in rows(c, "SELECT * FROM score_template ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END, updated_at DESC")
    ]


def templates_active(c):
    return [
        _template_out(c, x)
        for x in rows(c, "SELECT * FROM score_template WHERE status='active' ORDER BY updated_at DESC")
    ]


def _clean_criteria(raw):
    if not isinstance(raw, list) or not raw:
        raise errors.bad_request("模板至少需要一条筛选条件", {"criteria": "请至少添加一条条件"})
    for x in raw:
        if (
            not isinstance(x, dict)
            or not isinstance(x.get("label"), str)
            or type(x.get("group_no", 1)) is not int
            or x.get("group_no", 1) <= 0
        ):
            raise errors.bad_request("请核对条件内容与组号", {"criteria": "请检查条件内容与分组"})
    items = validate_criteria(raw)
    if any(x["weight"] is None or not math.isfinite(x["weight"]) for x in items):
        raise errors.bad_request("请为每条条件填写权重", {"criteria": "权重不能为空"})
    if sum(x["weight"] for x in items) <= 0:
        raise errors.bad_request("权重之和须大于 0", {"criteria": "权重之和须大于 0"})
    groups = {}
    for x in items:
        pair = (x["logic"], x["kind"])
        if groups.setdefault(x["group_no"], pair) != pair:
            raise errors.bad_request("同一组条件请使用相同类别和组合关系", {"criteria": "同一组条件须使用相同类别和组合关系"})
    return items


def _insert_criteria(c, template_id, items):
    from .privacy import validate_rules
    validate_rules(c,items)
    for i, x in enumerate(items):
        insert(
            c, "score_template_criterion", template_id=template_id, seq=i + 1,
            label=x["label"], kind=x["kind"], group_no=x["group_no"], logic=x["logic"], weight=x["weight"],
        )


def create_template(c, u, d):
    require_role(u, "admin")
    name = _text(d, "name", "模板名称")
    desc = _text(d, "description", "模板说明", required=False)
    items = _clean_criteria(d.get("criteria"))
    now = _now()
    tid = insert(
        c, "score_template", name=name, description=desc, score_rule="weighted-v1",
        status="active", created_by=u["id"], created_at=now, updated_at=now,
    )
    _insert_criteria(c, tid, items)
    _log(c, u, "创建评分模板", tid, None, f"{name}（{len(items)} 条，总权重 {sum(x['weight'] for x in items):g}）")
    return _template_out(c, get(c, "score_template", tid))


def update_template(c, u, tid, d):
    require_role(u, "admin")
    old = get(c, "score_template", tid)
    name = _text(d, "name", "模板名称")
    desc = _text(d, "description", "模板说明", required=False)
    items = _clean_criteria(d.get("criteria"))
    before = f"{old['name']}（{len(rows(c, 'SELECT id FROM score_template_criterion WHERE template_id=?', tid))} 条）"
    c.execute("DELETE FROM score_template_criterion WHERE template_id=?", (tid,))
    _insert_criteria(c, tid, items)
    update(c, "score_template", tid, name=name, description=desc, updated_at=_now())
    _log(c, u, "更新评分模板", tid, before, f"{name}（{len(items)} 条，总权重 {sum(x['weight'] for x in items):g}）")
    return _template_out(c, get(c, "score_template", tid))


def set_template_status(c, u, tid, status):
    require_role(u, "admin")
    if status not in ("active", "archived"):
        raise errors.bad_request("状态无效", {"status": "仅支持启用或停用"})
    t = get(c, "score_template", tid)
    update(c, "score_template", tid, status=status, updated_at=_now())
    _log(c, u, "启用评分模板" if status == "active" else "停用评分模板", tid, t["status"], status)
    return _template_out(c, get(c, "score_template", tid))


def _text(d, key, label, required=True):
    v = d.get(key, "")
    if not isinstance(v, str) or (required and not v.strip()):
        raise errors.bad_request(f"请填写{label}", {key: f"请填写{label}"})
    return v.strip()


def ai_view():
    key = settings.deepseek_api_key or ""
    return {
        "provider": settings.ai_provider,
        "provider_label": settings.ai_provider_label,
        "model": settings.deepseek_model,
        "base_url": settings.deepseek_base_url,
        "has_key": bool(key),
        "key_hint": ("••••" + key[-4:]) if key else "",
        "total_timeout_seconds": settings.ai_total_timeout,
    }


def overview(c, u):
    require_role(u, "admin")
    rule = settings.score_rule if settings.score_rule in AVAILABLE_RULES else "off"
    return {
        "templates": templates_all(c),
        "score_rule": rule,
        "available_rules": AVAILABLE_RULES,
        "ai": ai_view(),
        "providers": PROVIDERS,
    }


def _put_setting(c, key, value, u):
    c.execute(
        "INSERT INTO app_setting(key,value,updated_by,updated_at) VALUES(?,?,?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_by=excluded.updated_by,updated_at=excluded.updated_at",
        (key, value, u["id"], _now()),
    )


def save_config(c, u, d):
    require_role(u, "admin")
    rule = d.get("score_rule")
    if rule not in ("weighted-v1", "off"):
        raise errors.bad_request("请选择有效的评分算法版本", {"score_rule": "请选择评分算法"})
    provider = d.get("provider")
    if provider not in PROVIDERS:
        raise errors.bad_request("请选择有效的 AI 接入方式", {"provider": "请选择接入方式"})
    model = str(d.get("model") or "").strip()
    base = str(d.get("base_url") or "").strip().rstrip("/")
    try:
        timeout = float(d.get("total_timeout_seconds", settings.ai_total_timeout))
    except (TypeError, ValueError):
        raise errors.bad_request("超时须为数字", {"total_timeout_seconds": "请输入 5–300 秒"})
    if not math.isfinite(timeout) or not (5 <= timeout <= 300):
        raise errors.bad_request("超时须在 5–300 秒之间", {"total_timeout_seconds": "请输入 5–300 秒"})
    raw_key = d.get("api_key")
    new_key = raw_key.strip() if isinstance(raw_key, str) else ""
    if provider == "deepseek":
        if not model:
            raise errors.bad_request("请填写模型名称", {"model": "例如 deepseek-flash"})
        if not (base.startswith("https://") and len(base) > 8):
            raise errors.bad_request("接口地址须为 https:// 开头的地址", {"base_url": "请输入 https:// 地址"})
        if not (new_key or settings.deepseek_api_key):
            raise errors.bad_request("请填写 API Key", {"api_key": "首次接入需填写密钥"})
    else:
        model = model or settings.deepseek_model or "deepseek-chat"
        base = base if base.startswith("https://") else (settings.deepseek_base_url or "https://api.deepseek.com")
    effective_key = new_key or settings.deepseek_api_key
    before = json.dumps(
        {"score_rule": settings.score_rule, "provider": settings.ai_provider,
         "model": settings.deepseek_model, "base_url": settings.deepseek_base_url,
         "timeout": settings.ai_total_timeout}, ensure_ascii=False,
    )
    _put_setting(c, "score_rule", rule, u)
    _put_setting(c, "ai_config", json.dumps({
        "provider": provider, "model": model, "base_url": base,
        "api_key": effective_key, "total_timeout_seconds": timeout,
    }, ensure_ascii=False), u)
    settings.score_rule = rule if rule in AVAILABLE_RULES else None
    settings.ai_provider = provider
    settings.ai_provider_label = PROVIDERS[provider]
    settings.allow_remote = provider == "deepseek"
    settings.deepseek_model = model
    settings.deepseek_base_url = base
    settings.deepseek_api_key = effective_key
    settings.ai_total_timeout = timeout
    after = json.dumps(
        {"score_rule": rule, "provider": provider, "model": model,
         "base_url": base, "timeout": timeout, "key_changed": bool(new_key)}, ensure_ascii=False,
    )
    _log(c, u, "更新评分与 AI 配置", "config", before, after)
    return {"ok": True, "score_rule": rule, "ai": ai_view()}


def apply_runtime_config():
    """服务启动时应用数据库中保存的系统配置（优先于配置文件）。"""
    with closing(connect(settings.db_path)) as c:
        try:
            saved = {x["key"]: x["value"] for x in all_(c, "SELECT key,value FROM app_setting")}
        except Exception:
            return
    rule = saved.get("score_rule")
    if rule is not None:
        settings.score_rule = rule if rule in AVAILABLE_RULES else None
    raw = saved.get("ai_config")
    if not raw:
        return
    try:
        cfg = json.loads(raw)
    except (TypeError, ValueError):
        return
    provider = cfg.get("provider")
    if provider in PROVIDERS:
        settings.ai_provider = provider
        settings.ai_provider_label = PROVIDERS[provider]
        settings.allow_remote = provider == "deepseek"
    if isinstance(cfg.get("model"), str) and cfg["model"].strip():
        settings.deepseek_model = cfg["model"].strip()
    if isinstance(cfg.get("base_url"), str) and cfg["base_url"].startswith("https://"):
        settings.deepseek_base_url = cfg["base_url"].rstrip("/")
    if isinstance(cfg.get("api_key"), str):
        settings.deepseek_api_key = cfg["api_key"]
    try:
        timeout = float(cfg.get("total_timeout_seconds"))
        if math.isfinite(timeout) and 5 <= timeout <= 300:
            settings.ai_total_timeout = timeout
    except (TypeError, ValueError):
        pass


def test_ai(c, u):
    require_role(u, "admin")
    provider = settings.ai_provider
    if provider == "local":
        return {"ok": True, "message": "当前为内置规则分析，不调用外部模型。", "models": []}
    if provider == "none":
        return {"ok": True, "message": "当前未配置外部模型，分析会直接失败并转人工。", "models": []}
    if provider != "deepseek":
        return {"ok": False, "message": "当前接入方式无法测试。", "models": []}
    if not settings.allow_remote or not settings.deepseek_api_key:
        return {"ok": False, "message": "缺少 API Key 或未开启外发授权。", "models": []}
    import httpx

    url = settings.deepseek_base_url.rstrip("/") + "/models"
    try:
        resp = httpx.get(url, headers={"Authorization": "Bearer " + settings.deepseek_api_key}, timeout=15)
        if resp.status_code != 200:
            return {"ok": False, "message": f"远端返回 HTTP {resp.status_code}，请核对密钥、模型与接口地址。", "models": []}
        ids = [x.get("id") for x in resp.json().get("data", []) if isinstance(x, dict) and x.get("id")]
        return {"ok": True, "message": "连接成功，可用模型如下：", "models": ids}
    except httpx.TimeoutException:
        return {"ok": False, "message": "连接超时，请检查服务器网络或接口地址。", "models": []}
    except Exception:
        return {"ok": False, "message": "连接失败，请检查服务器网络或接口地址。", "models": []}
