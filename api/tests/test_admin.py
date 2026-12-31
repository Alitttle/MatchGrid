from .test_flow import flow, BASE, db, rows, settings
from .test_jobs import view
from api.app import admin as admin_mod


def test_admin_access_and_templates(flow):
    f = flow
    assert f.client('chen').get(BASE + '/admin/overview').status_code == 403
    assert f.client('wang').post(BASE + '/admin/config', json={}).status_code == 403
    admin = f.client('admin')
    o = admin.get(BASE + '/admin/overview')
    assert o.status_code == 200
    data = o.json()
    assert data['templates'][0]['id'] == 'tpl-process-engineer' and data['templates'][0]['criteria']
    assert data['score_rule'] == 'off' and data['providers']['deepseek']

    criteria = [
        {'label': '3 年工艺经验', 'kind': 'required', 'group_no': 1, 'logic': 'and', 'weight': 70},
        {'label': '主导导入项目', 'kind': 'bonus', 'group_no': 2, 'logic': 'or', 'weight': 30},
    ]
    t = f.post('admin', '/admin/score-templates', {'name': '测试模板', 'description': '说明', 'criteria': criteria})
    assert t['status'] == 'active' and t['total_weight'] == 100 and len(t['criteria']) == 2
    # 权重缺失、同组类别不一致应被拒绝
    f.post('admin', '/admin/score-templates', {'name': '缺权重', 'criteria': [{'label': 'A', 'kind': 'required', 'group_no': 1, 'logic': 'and', 'weight': None}]}, 422)
    f.post('admin', '/admin/score-templates', {'name': '混组', 'criteria': [
        {'label': 'A', 'kind': 'required', 'group_no': 1, 'logic': 'and', 'weight': 10},
        {'label': 'B', 'kind': 'bonus', 'group_no': 1, 'logic': 'and', 'weight': 20},
    ]}, 422)

    active = f.client('wang').get(BASE + '/score-templates')
    assert active.status_code == 200 and any(x['id'] == t['id'] for x in active.json())
    assert f.client('chen').get(BASE + '/score-templates').status_code == 403

    # 修改模板不触碰已有岗位标准
    request = dict(title='原岗位', headcount=1, jd='原 JD', rev=0, submit=True, priority=False)
    f.post('wang', '/jobs', dict(request, criteria=[]), 422)
    f.job = f.post('wang', '/jobs', dict(request, criteria=t['criteria']))
    before = view(f, 'wang', '/jobs/' + f.job['id'])['standards'][0]['criteria']
    u = f.post('admin', '/admin/score-templates/' + t['id'], {
        'name': '测试模板 V2', 'description': '已更新',
        'criteria': [{'label': '更新后的条件', 'kind': 'required', 'group_no': 1, 'logic': 'and', 'weight': 100}],
    })
    assert u['name'] == '测试模板 V2' and len(u['criteria']) == 1
    after = view(f, 'wang', '/jobs/' + f.job['id'])['standards'][0]['criteria']
    assert after == before and [x['label'] for x in after] == [x['label'] for x in criteria]

    f.post('admin', '/admin/score-templates/' + t['id'] + '/status', {'status': 'archived'})
    assert not any(x['id'] == t['id'] for x in f.client('wang').get(BASE + '/score-templates').json())
    f.post('admin', '/admin/score-templates/' + t['id'] + '/status', {'status': 'active'})
    assert any(x['id'] == t['id'] for x in f.client('wang').get(BASE + '/score-templates').json())


def test_admin_config_and_audit(flow):
    f = flow
    f.post('admin', '/admin/config', {
        'score_rule': 'weighted-v1', 'provider': 'deepseek', 'model': 'deepseek-flash',
        'base_url': 'https://api.deepseek.com', 'api_key': '', 'total_timeout_seconds': 30,
    }, 422)
    r = f.post('admin', '/admin/config', {
        'score_rule': 'weighted-v1', 'provider': 'local', 'model': 'deepseek-flash',
        'base_url': 'https://api.deepseek.com', 'api_key': '', 'total_timeout_seconds': 30,
    })
    assert r['ok'] and r['score_rule'] == 'weighted-v1'
    assert settings.score_rule == 'weighted-v1' and settings.ai_provider == 'local' and settings.ai_total_timeout == 30
    assert settings.allow_remote is False
    test = f.post('admin', '/admin/ai/test', {})
    assert test['ok'] and '内置规则' in test['message']
    with db() as c:
        logs = rows(c, "SELECT before_ref,after_ref FROM audit WHERE action='更新评分与 AI 配置'")
        assert len(logs) == 1 and 'sk-' not in str(logs[0])
    # 启动时从 app_setting 恢复配置
    settings.score_rule = None
    settings.ai_provider = 'none'
    admin_mod.apply_runtime_config()
    assert settings.score_rule == 'weighted-v1' and settings.ai_provider == 'local'

    # 管理员不获得业务数据范围
    assert view(f, 'admin')['total'] == 0 and view(f, 'admin')['jobs'] == []
    assert f.client('admin').get(BASE + '/applications/missing').status_code == 404
