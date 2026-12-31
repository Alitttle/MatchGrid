"""共享领域逻辑：编号、审计、幂等、权限范围、视图裁剪。

权限校验顺序（design §5）：先确认主体 → 按资源反查岗位范围 → 按角色与阶段准入 → 输出前裁剪。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Callable

from . import errors
from .db import all_, one
from .security import ts

# ---------- 标签 ----------

JOB_STATUS = {
    "draft": "草稿", "pending_assign": "待经理审核", "clarifying": "澄清中",
    "pending_dept": "待部门确认", "pending_spec": "待专员确认",
    "recruiting": "招聘中", "closed": "已结束",
}
ROUND_STATUS = {
    "pending_specialist": "待专员核验", "pending_manager": "待经理核验",
    "need_supplement": "待补充", "pending_dept": "待部门选择",
    "pending_arrange": "待面试", "tracking": "结果跟进中",
    "stopped": "未推进", "finished": "已完成",
}
OUTCOME_KIND = {
    "arranged": "已安排面试", "passed": "面试通过", "failed": "面试未通过",
    "withdrew": "候选人放弃", "offered": "已发 Offer", "accepted": "接受 Offer",
    "declined": "拒绝 Offer", "expected": "预计入职", "onboarded": "实际入职",
    "no_show": "未入职",
}
FINDING = {"met": "符合", "unmet": "不符合", "unknown": "信息不足"}
ROLE = {"dept": "用人部门", "selector": "部门选人者", "specialist": "招聘专员", "manager": "招聘经理", "admin": "账号维护"}
TERMINAL_OUTCOMES = {"failed", "withdrew", "onboarded", "no_show"}


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


# ---------- 审计与幂等 ----------

def audit(conn: sqlite3.Connection, user: dict, *, job_id=None, application_id=None,
          target_type: str, target_ref: str, action: str,
          before: Any = None, after: Any = None, result: str = "ok") -> None:
    conn.execute(
        """INSERT INTO audit (id, job_id, application_id, actor_id, actor_name,
                              target_type, target_ref, action, before_ref, after_ref, result, at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (new_id("EV"), job_id, application_id, user["id"], user["name"],
         target_type, target_ref, action,
         json.dumps(before, ensure_ascii=False) if before is not None else None,
         json.dumps(after, ensure_ascii=False) if after is not None else None,
         result, ts()),
    )


def idempotent(conn: sqlite3.Connection, user: dict, action: str, key: str | None,
               params: Any, produce: Callable[[], dict]) -> tuple[dict, int]:
    """同一操作者 + 动作 + 请求键：相同内容复用结果；同键异参返回 409。"""
    if not key:
        raise errors.bad_request("缺少请求键")
    action = user["role"] + ":" + action
    params_hash = hashlib.sha256(json.dumps(params, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    row = one(conn, "SELECT params_hash, response FROM receipt WHERE actor_id=? AND action=? AND request_key=?",
              (user["id"], action, key))
    if row:
        if row["params_hash"] != params_hash:
            raise errors.conflict("相同请求键提交了不同内容，请核对后使用新请求键")
        payload = json.loads(row["response"])
        payload["replayed"] = True
        return payload, 200
    payload = produce()
    conn.execute(
        "INSERT INTO receipt (id, actor_id, action, request_key, params_hash, response, created_at) VALUES (?,?,?,?,?,?,?)",
        (new_id("RC"), user["id"], action, key, params_hash,
         json.dumps(payload, ensure_ascii=False), ts()),
    )
    return payload, 201


# ---------- 权限范围 ----------

def require_role(user: dict, *roles: str) -> None:
    if not any(r in user["roles"] for r in roles):
        raise errors.forbidden(f"需要{'或'.join(ROLE.get(r, r) for r in roles)}身份")


def get_job(conn: sqlite3.Connection, job_id: str) -> sqlite3.Row:
    job = one(conn, "SELECT * FROM job WHERE id=?", (job_id,))
    if job is None:
        raise errors.not_found("岗位不存在或不在可见范围内")
    return job


def is_assigned(conn: sqlite3.Connection, user_id: str, job_id: str) -> bool:
    return one(conn, "SELECT id FROM assignment WHERE job_id=? AND account_id=? AND active=1",
               (job_id, user_id)) is not None


def job_access(conn: sqlite3.Connection, user: dict, job: sqlite3.Row) -> str | None:
    """返回用户对该岗位的访问层级，None 表示不可见。"""
    if job["org_id"] != user["org_id"] or (job["status"]=="draft" and user["id"]!=job["owner_id"]):
        return None
    if "manager" in user["roles"]:
        return "manager"
    if "selector" in user["roles"] and one(conn,"SELECT 1 FROM selector_access WHERE account_id=? AND job_id=?",(user["id"],job["id"])):
        return "selector"
    if "dept" in user["roles"]:
        return "dept"
    if "specialist" in user["roles"] and is_assigned(conn, user["id"], job["id"]):
        return "specialist"
    return None


def require_job_access(conn: sqlite3.Connection, user: dict, job: sqlite3.Row,
                       modes: tuple[str, ...]) -> str:
    mode = job_access(conn, user, job)
    if mode is None:
        raise errors.not_found()  # 不泄露岗位存在性
    if mode not in modes:
        raise errors.forbidden()
    return mode


def assigned_specialists(conn: sqlite3.Connection, job_id: str) -> list[sqlite3.Row]:
    return all_(conn, """
        SELECT a.id, a.name FROM assignment s JOIN account a ON a.id = s.account_id
        WHERE s.job_id=? AND s.active=1 ORDER BY s.created_at
    """, (job_id,))


# ---------- 标准与条件 ----------

def criteria_of(conn: sqlite3.Connection, standard_id: str) -> list[dict]:
    rows = all_(conn, "SELECT * FROM criterion WHERE standard_id=? ORDER BY seq", (standard_id,))
    return [dict(r) for r in rows]


def standard_out(conn: sqlite3.Connection, std: sqlite3.Row) -> dict:
    return {
        "id": std["id"], "job_id": std["job_id"], "version": std["version"],
        "priority":std["priority"], "return_note":std["return_note"], "approved_at":std["approved_at"],
        "jd": std["jd"], "status": std["status"],
        "dept_confirmed_by": std["dept_confirmed_by"], "dept_confirmed_at": std["dept_confirmed_at"],
        "spec_confirmed_by": std["spec_confirmed_by"], "spec_confirmed_at": std["spec_confirmed_at"],
        "criteria": [
            {
                "id": c["id"], "seq": c["seq"], "label": c["label"], "kind": c["kind"],
                "group_no": c["group_no"], "logic": c["logic"], "weight": c["weight"], "redline": bool(c["redline"]),
            } for c in criteria_of(conn, std["id"])
        ],
    }


def validate_criteria(items: list[dict]) -> list[dict]:
    """校验条件组输入：标签非空、组合关系合法、权重非负数值；不自动补权重。"""
    out = []
    if not items:
        raise errors.bad_request("提交标准前至少填写一条必备条件", {"criteria": "至少一条必备条件"})
    for i, c in enumerate(items):
        label = str(c.get("label") or "").strip()
        if not label:
            raise errors.bad_request("条件内容不能为空", {"criteria": f"第 {i + 1} 条内容为空"})
        kind = c.get("kind")
        if kind not in ("required", "bonus"):
            raise errors.bad_request("条件类别须为必备或加分", {"criteria": f"第 {i + 1} 条类别无效"})
        logic = c.get("logic")
        if logic not in ("and", "or"):
            raise errors.bad_request("组合关系须为“且”或“或”", {"criteria": f"第 {i + 1} 条组合关系无效"})
        weight = c.get("weight")
        if weight is not None:
            try:
                weight = float(weight)
            except (TypeError, ValueError):
                raise errors.bad_request("权重须为数值", {"criteria": f"第 {i + 1} 条权重无效"})
            if weight < 0:
                raise errors.bad_request("权重不能为负数", {"criteria": f"第 {i + 1} 条权重为负"})
        if c.get("redline") and kind != "required":
            raise errors.bad_request("只有必备条件可以标记为红线")
        out.append({"label": label, "kind": kind, "group_no": int(c.get("group_no") or 1),"redline":c.get("redline") is True,
                    "logic": logic, "weight": weight})
    if not any(c["kind"] == "required" for c in out):
        raise errors.bad_request("提交标准前至少填写一条必备条件", {"criteria": "缺少必备条件"})
    return out


def insert_criteria(conn: sqlite3.Connection, standard_id: str, items: list[dict]) -> None:
    for i, c in enumerate(items):
        conn.execute(
            "INSERT INTO criterion (id, standard_id, seq, label, kind, group_no, logic, weight,redline) VALUES (?,?,?,?,?,?,?,?,?)",
            (new_id("C"), standard_id, i + 1, c["label"], c["kind"], c["group_no"], c["logic"], c["weight"],c.get("redline",False)),
        )


def create_standard(conn: sqlite3.Connection, job_id: str, jd: str, items: list[dict]) -> sqlite3.Row:
    version_row = one(conn, "SELECT MAX(version) v FROM standard WHERE job_id=?", (job_id,))
    version = (version_row["v"] or 0) + 1
    sid = new_id("B")
    conn.execute(
        "INSERT INTO standard (id, job_id, version, jd, status, created_at) VALUES (?,?,?,?,'pending',?)",
        (sid, job_id, version, jd, ts()),
    )
    insert_criteria(conn, sid, items)
    return one(conn, "SELECT * FROM standard WHERE id=?", (sid,))


# ---------- 评审轮次与材料 ----------

def current_round(conn: sqlite3.Connection, application_id: str) -> sqlite3.Row | None:
    return one(conn, "SELECT * FROM review_round WHERE application_id=? ORDER BY round_no DESC LIMIT 1",
               (application_id,))


def latest_analysis(conn: sqlite3.Connection, round_id: str) -> sqlite3.Row | None:
    return one(conn, "SELECT * FROM analysis WHERE round_id=? ORDER BY attempt DESC LIMIT 1", (round_id,))


def latest_manual(conn: sqlite3.Connection, round_id: str) -> sqlite3.Row | None:
    return one(conn, "SELECT * FROM manual WHERE round_id=? ORDER BY created_at DESC LIMIT 1", (round_id,))


def adopted_correction(conn: sqlite3.Connection, analysis_id: str) -> sqlite3.Row | None:
    return one(conn, "SELECT * FROM correction WHERE analysis_id=? AND status='adopted' ORDER BY reviewed_at DESC LIMIT 1",
               (analysis_id,))


def pending_corrections(conn: sqlite3.Connection, analysis_id: str) -> list[sqlite3.Row]:
    return all_(conn, "SELECT * FROM correction WHERE analysis_id=? AND status='pending'", (analysis_id,))


def round_delivered(conn: sqlite3.Connection, round_id: str) -> bool:
    return one(conn, "SELECT id FROM decision WHERE round_id=? AND delivered=1",
               (round_id,)) is not None


def analysis_out(conn: sqlite3.Connection, ana: sqlite3.Row | None) -> dict | None:
    if ana is None:
        return None
    ev = all_(conn, "SELECT * FROM evidence WHERE analysis_id=?", (ana["id"],))
    corr_adopted = adopted_correction(conn, ana["id"])
    corr_pending = pending_corrections(conn, ana["id"])
    return {
        "id": ana["id"], "round_id": ana["round_id"], "attempt": ana["attempt"],
        "status": ana["status"], "raw_score": ana["raw_score"],
        "adopted_score": corr_adopted["proposed"] if corr_adopted else ana["raw_score"],
        "score_corrected": corr_adopted is not None,
        "reason": ana["reason"], "gaps": ana["gaps"],
        "model_ref": ana["model_ref"], "failure_kind": ana["failure_kind"],
        "started_at": ana["started_at"], "finished_at": ana["finished_at"],
        "evidence": [
            {"id": e["id"], "criterion_id": e["criterion_id"], "finding": e["finding"],
             "finding_label": FINDING[e["finding"]], "quote": e["quote"],
             "location": e["location"], "gap": e["gap"]}
            for e in ev
        ],
        "pending_corrections": [
            {"id": c["id"], "proposed": c["proposed"], "reason": c["reason"]} for c in corr_pending
        ],
    }


def manual_out(man: sqlite3.Row | None) -> dict | None:
    if man is None:
        return None
    return {
        "id": man["id"], "round_id": man["round_id"], "facts": man["facts"],
        "items": json.loads(man["items"]), "unknowns": man["unknowns"],
        "gaps": man["gaps"], "opinion": man["opinion"],
        "author_id": man["author_id"], "created_at": man["created_at"],
    }


def score_summary(conn: sqlite3.Connection, round_row: sqlite3.Row) -> dict:
    """当前轮采用分：优先已采纳修正，其次 AI 原分；人工路径无分。失败与无分区分。"""
    ana = latest_analysis(conn, round_row["id"])
    if ana and ana["status"] == "success":
        corr = adopted_correction(conn, ana["id"])
        return {"value": corr["proposed"] if corr else ana["raw_score"],
                "source": "ai_corrected" if corr else "ai",
                "raw": ana["raw_score"]}
    if latest_manual(conn, round_row["id"]):
        return {"value": None, "source": "manual", "raw": None}
    if ana and ana["status"] == "failed":
        return {"value": None, "source": "failed", "raw": None}
    return {"value": None, "source": "none", "raw": None}


# ---------- 结果跟进 ----------

OUTCOME_TRANSITIONS: dict[str | None, set[str]] = {
    None: {"arranged", "withdrew", "passed", "failed"},
    "arranged": {"passed", "failed", "withdrew"},
    "passed": {"offered", "withdrew"},
    "offered": {"accepted", "declined", "withdrew"},
    "declined": {"accepted","withdrew"},
    "accepted": {"expected", "onboarded", "no_show", "withdrew"},
    "expected": {"onboarded", "no_show", "withdrew", "expected"},
    "failed": set(), "no_show": set(), "onboarded": set(), "withdrew": set(),
}


def outcomes_of(conn: sqlite3.Connection, application_id: str) -> list[sqlite3.Row]:
    return all_(conn, "SELECT * FROM outcome WHERE application_id=? ORDER BY occurred_at, recorded_at, rowid",
                (application_id,))


def effective_outcome(conn: sqlite3.Connection, application_id: str) -> sqlite3.Row | None:
    """最新有效结果：按实际发生时间取最新；补录更早事实不回退。"""
    rows = outcomes_of(conn, application_id)
    facts=[x for x in rows if x['kind']!='arranged']
    return facts[-1] if facts else rows[-1] if rows else None


def hired_count(conn: sqlite3.Connection, job_id: str) -> int:
    # 与 effective_outcome 相同的事实顺序，不加载每份应聘的面试详情。
    return one(conn, """
        SELECT COUNT(*) FROM (
            SELECT o.kind, ROW_NUMBER() OVER (
                PARTITION BY o.application_id ORDER BY o.occurred_at DESC, o.recorded_at DESC, o.rowid DESC
            ) AS place
            FROM outcome o JOIN application a ON a.id=o.application_id
            WHERE a.job_id=? AND o.kind!='arranged'
        ) WHERE place=1 AND kind='onboarded'""", (job_id,))[0]


def wait_text(since: str | None) -> str:
    if not since:
        return ""
    delta = datetime.now() - datetime.strptime(since, "%Y-%m-%d %H:%M:%S")
    hours = int(delta.total_seconds() // 3600)
    if hours < 1:
        return "1 小时内"
    if hours < 24:
        return f"{hours} 小时"
    return f"{hours // 24} 天"
