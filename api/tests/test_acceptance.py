"""已核对功能用例的验收级自动化测试（第 2 轮）。

用例编号对应 qa/01_测试用例表.md；除 TC-X* 回归外，断言期望均来自 PRD/Spec。
TC-X01~X06 为已确认代码评审问题，失败时用于暴露真实实现缺陷，不放宽预期。
"""
import hashlib
import json
from contextlib import closing

from fastapi.testclient import TestClient

from api.app import ai, security
from api.app.db import SCHEMA, V2, connect, init_db
from api.app.main import app
from .test_flow import BASE, flow, settings
from .test_jobs import view
from .test_review import prepare


def test_tc_a02_login_rejects_missing_and_wrong(flow):
    raw = TestClient(app, headers={'X-XH-Request': '1'})
    assert raw.post(BASE + '/login', json={'username': 'chen', 'password': 'wrong-password'}).status_code == 401
    assert raw.post(BASE + '/login', json={}).status_code == 422
    assert raw.post(BASE + '/login', json={'username': 'chen', 'password': ''}).status_code == 422


def test_tc_a10_csrf_guard_and_same_origin(flow):
    f = flow
    raw = TestClient(app)  # 不带 X-XH-Request，模拟跨站表单
    r = raw.post(BASE + '/login', json={'username': 'chen', 'password': 'test'})
    assert r.status_code == 403 and r.json()['error']['code'] == 'forbidden'
    c = f.client('chen')
    bad = c.post(BASE + '/jobs', headers={'Origin': 'https://evil.example'}, json=dict(title='x', rev=0))
    assert bad.status_code == 403


def test_tc_l01_v2_migration_preserves_data(tmp_path):
    path = tmp_path / 'v2.db'
    with closing(connect(path)) as c:
        c.executescript(SCHEMA + "CREATE TABLE schema_version(version INTEGER);INSERT INTO schema_version VALUES(1);")
        c.execute("INSERT INTO org(id,parent_id,name) VALUES('m',NULL,'制造部')")
        c.execute(
            "INSERT INTO account(id,org_id,name,username,password_hash,enabled) VALUES('u1','m','测试用户','u1',?,1)",
            (security.hash_password('test'),),
        )
        c.execute(
            "INSERT INTO job(id,org_id,owner_id,title,headcount,jd,status,rev,created_at) "
            "VALUES('j1','m','u1','旧岗位',1,'旧职责','recruiting',0,'2026-01-01T00:00:00')"
        )
        c.executescript(V2)
        c.executescript("""
            INSERT INTO standard(id,job_id,version,jd,status,created_at)
            VALUES('st','j1',1,'旧要求','active','2025-01-01');
            INSERT INTO application(id,job_id,name,phone,source,created_by,created_at)
            VALUES('a','j1','样本','+86 138-1111-2222','测试','u1','2025-01-01');
            INSERT INTO resume(id,application_id,version,file_name,storage_key,size,sha256,has_text,uploaded_by,uploaded_at)
            VALUES ('v1','a',1,'a.pdf','pdf-a',100,'a',1,'u1','2025-01-02'),
                   ('v2','a',2,'b.pdf','pdf-b',100,'b',1,'u1','2025-01-03');
            INSERT INTO review_round(id,application_id,round_no,standard_id,resume_id,status,created_at,entered)
            VALUES('r1','a',1,'st','v1','stopped','2025-01-02','2025-01-02'),
                  ('r2','a',2,'st','v2','pending_specialist','2025-01-03','2025-01-03');
            INSERT INTO audit(id,job_id,application_id,actor_id,target_type,target_ref,action,at,round_id)
            VALUES('log','j1','a','u1','评审','v2','核对后追加版本','2025-01-03T10:20:00','r2');
            INSERT INTO receipt(id,actor_id,action,request_key,params_hash,response,created_at)
            VALUES('old','u1','jobs/j1/upload','key','hash','{"id":"old-id","matches":[{"phone":"13811112222"}]}','2025-01-01');
        """)
    init_db(path)
    init_db(path)
    with closing(connect(path)) as c:
        assert c.execute('SELECT version FROM schema_version').fetchone()['version'] == 3
        assert c.execute("SELECT title FROM job WHERE id='j1'").fetchone()['title'] == '旧岗位'
        assert c.execute('SELECT count(*) n FROM account').fetchone()['n'] == 1
        assert c.execute('SELECT count(*) n FROM score_template').fetchone()['n'] == 1
        assert c.execute('SELECT count(*) n FROM app_setting').fetchone()['n'] == 0
        from api.app.duplicates import fingerprint
        assert c.execute("SELECT match_phone FROM resume WHERE id='v1'").fetchone()[0]==fingerprint('13811112222')
        assert c.execute("SELECT match_phone FROM resume WHERE id='v2'").fetchone()[0] is None
        assert c.execute("SELECT priority FROM standard WHERE id='st'").fetchone()[0] is None
        assert c.execute("SELECT entered FROM review_round WHERE id='r1'").fetchone()[0] is None
        assert c.execute("SELECT entered FROM review_round WHERE id='r2'").fetchone()[0]=='2025-01-03T10:20:00'
        assert 'matches' not in c.execute("SELECT response FROM receipt WHERE id='old'").fetchone()[0]


def test_tc_x01_stopped_candidate_reapply_opens_new_round(flow):
    """PRD F04 验收：未通过者重投可开新轮（评审 H-01）。"""
    f = flow
    f.begin()
    f.publish(f.upload(phone='123'))
    f.manual()
    f.decide('chen')
    f.decide('liu', 'reject', opinion='不合适')
    aid = f.a['id']
    assert view(f, 'chen', '/applications/' + aid)['status'] == 'stopped'
    f.publish(f.upload(phone='123', name='李明'), aid)
    v = view(f, 'chen', '/applications/' + aid)
    assert len(v['rounds']) == 2 and v['rounds'][0]['status'] == 'pending_specialist' \
        and v['rounds'][0]['file']['version'] == 2 and v['todo'] is True, \
        f"stopped 同标准重投应开启新轮；实际 rounds={len(v['rounds'])}, status={v['status']}, todo={v['todo']}, file_version={v['file_version']}"


def test_tc_x02_selector_cannot_see_internal_corrections(flow):
    """F10/F12：部门只收两级意见与本次材料，不应看到内部改分与复核意见（评审 H-02）。"""
    f = flow
    path = prepare(f, True)
    f.analyze()
    f.act('chen', 'correct', score=66, reason='内部改分理由XYZ')
    f.decide('chen')
    corr = view(f, 'liu', path)['rounds'][0]['corrections'][0]
    f.act('liu', 'resolve', choice='adopted', correction_id=corr['id'], opinion='经理复核意见XYZ')
    f.decide('liu')
    v = view(f, 'li', path)
    text = json.dumps(v, ensure_ascii=False)
    assert '内部改分理由XYZ' not in text and '经理复核意见XYZ' not in text \
        and not v['rounds'][0].get('corrections'), \
        '部门选人者视图包含了内部改分/经理复核记录，违反 F10/F12 可见范围'


def test_tc_x03_deepseek_mask_preserves_year_range_and_quotes(flow, monkeypatch):
    """F08 引用定位 & 评审 H-03：脱敏不得破坏任职年份区间，证据引用应可核对。"""
    f = flow
    for k, v in {
        'ai_provider': 'deepseek', 'allow_remote': True, 'deepseek_api_key': 'test-key',
        'deepseek_base_url': 'https://api.deepseek.com', 'deepseek_model': 'deepseek-flash',
        'score_rule': 'weighted-v1', 'ai_total_timeout': 30.0,
    }.items():
        monkeypatch.setattr(settings, k, v)
    captured = {}

    class Resp:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {'choices': [{'message': {'content': json.dumps([
                {'id': 'c1', 'finding': 'met', 'quote': '2018-2022 在制造企业从事工艺工作', 'location': '1', 'gap': None},
            ], ensure_ascii=False)}}]}

    import httpx

    def fake_post(url, headers=None, json=None, timeout=None):
        captured['payload'] = json
        return Resp()

    monkeypatch.setattr(httpx, 'post', fake_post)
    criteria = [{'id': 'c1', 'label': '3 年及以上制造业工艺经验', 'kind': 'required',
                 'group_no': 1, 'logic': 'and', 'weight': 100}]
    text = '2018-2022 在制造企业从事工艺工作，电话 138-0013-8000，邮箱 test@example.com'
    out = ai.run_analysis(settings, criteria, text)
    sent = json.dumps(captured.get('payload'), ensure_ascii=False)
    assert '2018-2022' in sent, f'DeepSeek 请求中任职年份被错误脱敏；payload={sent[:400]}'
    assert '138-0013-8000' not in sent and 'test@example.com' not in sent, '联系方式未脱敏'
    assert out.ok, f'分析失败：{out.failure_kind} {out.reason}'


def test_tc_x04_history_appended_version_label(flow):
    """F19：追加版本历史应显示新原件版本，而非旧轮绑定的原件版本（评审 M-01）。"""
    f = flow
    f.begin()
    f.publish(f.upload(phone='123'))
    f.manual()
    f.decide('chen')
    aid = f.a['id']
    assert view(f, 'chen', '/applications/' + aid)['status'] == 'pending_manager'
    r = f.publish(f.upload(phone='123', name='李明'), aid)
    assert r['version'] == 2
    h = view(f, 'chen', '/applications/' + aid + '/history')
    ev = [x for x in h if x['action'] == '核对后追加版本'][0]
    assert ev['file_version'] == 2, f"历史版本显示错误：{ev['file_version']}，应为 2"


def test_tc_x06_password_hash_iteration_baseline(monkeypatch):
    """评审 L-01：口令哈希迭代次数应达到安全基线（600,000 次）。"""
    real = hashlib.pbkdf2_hmac
    seen = {}

    def spy(name, password, salt, iterations, *args, **kwargs):
        seen['iterations'] = iterations
        return real(name, password, salt, iterations, *args, **kwargs)

    monkeypatch.setattr(hashlib, 'pbkdf2_hmac', spy)
    security.hash_password('123456')
    assert seen['iterations'] >= 600000, f"口令哈希迭代仅 {seen['iterations']}，低于基线 600000"
