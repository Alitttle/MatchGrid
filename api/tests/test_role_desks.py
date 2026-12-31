"""工作台的办理提示只出现在对应角色、对应阶段，不能改变原有可见范围。"""
from datetime import timedelta

from api.app.security import now
from .test_board import same_summary
from .test_flow import flow, JD, db, ts, BASE
from .test_jobs import view
from .test_outcomes import timepoint
from .test_review import prepare


def test_requester_revision_and_switch(flow):
    f = flow
    f.job = f.post('wang', '/jobs', dict(JD, submit=True, rev=0))
    f.jobdo('liu', 'send_back', content='请补上设备类型，咨询 qa@example.com')
    stamp = ts(now() - timedelta(days=2))
    with db() as c:
        c.execute('UPDATE job SET entered=?', (stamp,))
    f.post('liu', '/jobs/'+f.job['id']+'/remind', {})
    owner, = view(f, 'wang')['jobs']
    assert owner['revision_note'] == '请补上设备类型，咨询 [已隐藏]'
    manager, = view(f, 'liu')['jobs']
    assert manager['reminded'] and manager['reminded'] == owner['reminded']
    assert 'revision_note' not in manager
    f.post('wang', '/session/active-role', {'role':'selector'})
    switched, = view(f, 'wang')['jobs']
    assert 'revision_note' not in switched and not switched['mine'] and not switched['todo']
    assert f.client('wang').get(BASE+'/platform/overview').status_code == 403
    f.post('wang', '/session/active-role', {'role':'dept'})
    f.jobdo('wang', 'change', **JD)
    assert 'revision_note' not in view(f, 'wang')['jobs'][0]


def test_review_flags_do_not_follow_recommendation(flow):
    f = flow
    prepare(f, True)
    f.analyze()
    f.act('chen','correct',score=77,reason='修正依据')
    assert not view(f,'liu')['applications']
    f.decide('chen',dispute='争议材料')
    reviewer = same_summary(f, 'liu')
    assert reviewer['needs_score_review'] and reviewer['disputed']
    assert '争议材料' not in str(reviewer) and '修正依据' not in str(reviewer)
    assert not view(f,'li')['applications']
    assert 'disputed' not in same_summary(f, 'chen')
    change = view(f,'liu','/applications/'+f.a['id'])['rounds'][0]['corrections'][0]
    f.act('liu','resolve',choice='rejected',correction_id=change['id'],opinion='理由不足')
    assert not same_summary(f,'liu')['needs_score_review']
    f.decide('liu')
    for who in ('liu','li','chen'):
        assert not {'disputed','needs_score_review'}.intersection(same_summary(f,who))
    assert not view(f,'wang')['applications']
    selection = same_summary(f,'li')
    ev = view(f,'li','/applications/'+f.a['id'])['rounds'][0]['analysis']['evidence']
    assert selection['findings'] == {k:sum(x['finding']==k for x in ev) for k in ('met','unmet','unknown')}
    assert 'evidence' not in selection and 'findings' not in same_summary(f,'liu')
    f.decide('li')
    assert 'findings' not in same_summary(f,'li')


def test_interview_schedule_follows_current_role(flow):
    f = flow
    prepare(f)
    f.manual()
    for who in ('chen','liu'):
        f.decide(who)
    assert 'findings' not in same_summary(f,'li')
    f.decide('li', slot='周二下午，咨询 hr@example.com')
    selector = same_summary(f,'li')
    assert not selector['assistance_requested'] and selector['interview_at'] is None
    assert selector['available_slot'] == '周二下午，咨询 [已隐藏]'
    for who in ('chen','liu'):
        assert 'available_slot' not in same_summary(f,who)
    f.act('li','assist')
    assert same_summary(f,'li')['assistance_requested']
    assert same_summary(f,'chen')['assist']
    assert same_summary(f,'chen')['available_slot'] == selector['available_slot']
    scheduled = timepoint()
    f.act('chen','arrange',at=scheduled,note='会议室')
    selector = same_summary(f,'li')
    assert 'available_slot' not in selector and 'available_slot' not in same_summary(f,'chen')
    assert selector['interview_at'] == scheduled.removesuffix('Z')
    assert not selector['assistance_requested'] and '会议室' not in str(selector)
    for who in ('liu','chen'):
        assert 'interview_at' not in same_summary(f,who)
    f.act('li','outcome',kind='passed',at=timepoint(1))
    assert 'interview_at' not in same_summary(f,'li')
    assert same_summary(f,'chen')['todo']
