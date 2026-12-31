from datetime import timedelta
import pytest
from api.app.security import now
from .test_flow import flow,db,ts,rows,get,BASE,update
from .test_jobs import view
from .test_review import prepare


def timepoint(i=0):
    return ts(now()-timedelta(days=10-i))+'Z'


def select(f):
    f.manual()
    for who in ('chen','liu','li'):
        f.decide(who)


@pytest.mark.parametrize('last',['failed','withdrew','no_show','onboarded'])
def test_outcomes(flow,last):
    f=flow
    path=prepare(f)
    f.act('chen','arrange',409,at=timepoint())
    f.manual()
    f.decide('chen')
    f.decide('liu')
    f.act('chen','arrange',409,at=timepoint())
    f.decide('li')
    f.act('liu','arrange',403,at=timepoint())
    if last!='withdrew':
        f.act('chen','arrange',409,at=timepoint())
        f.act('li','assist')
        scheduled=timepoint()
        f.act('chen','arrange',at=scheduled,note='现场')
        f.act('li','outcome',409,kind='passed',at=scheduled)
        f.act('li','outcome',422,kind='passed',at=timepoint(15))
        if last!='failed':
            for i,k in enumerate(['passed','offered','declined','accepted'],1):
                f.act('li' if k=='passed' else 'chen','outcome',kind=k,at=timepoint(i))
            f.act('chen','outcome',422,kind='expected',at=timepoint(5))
            f.act('chen','outcome',kind='expected',at=timepoint(5),date='2027-02-01')
            f.act('chen','outcome',422,kind='onboarded',at=timepoint(6))
            assert view(f,'wang')['jobs'][0]['hired']==0
    payload=dict(kind=last,note='面试反馈',other_reason=True,rev=f.a['rev'],round_id=f.a['round_id'],at=timepoint(7),proof='已核实')
    actor='li' if last=='failed' else 'chen'
    f.act(actor,'outcome',key='k',**payload)
    assert f.post(actor,path+'/outcome',payload,key='k')['replayed']
    f.act(actor,'outcome',409,kind=last,at=timepoint(8))
    x=view(f,'li',path)
    assert len(x['outcomes'])=={'withdrew':1,'failed':2,'no_show':7,'onboarded':7}[last]
    assert view(f,'wang')['jobs'][0]['hired']==int(last=='onboarded')
    assert x['kind']==last and x['status']=='finished'
    if last=='onboarded':
        assert x['outcomes'][1]['detail']['date']=='2027-02-01'
        assert x['outcomes'][0]['detail']['proof']=='已核实'


def test_close(flow):
    f=flow
    path=prepare(f)
    f.jobdo('wang','close',409,confirmed=True)
    assert view(f,'wang','/jobs/'+f.job['id'])['work'][0]['n']==1
    for i in range(2):
        if i:
            f.publish(f.upload(name='张伟'))
        select(f)
        f.act('li','assist')
        # 每个应聘自有有效事件序列。
        for n,k in enumerate(['arranged','passed','offered','accepted','onboarded']):
            f.act('li' if k=='passed' else 'chen','arrange' if not n else 'outcome',kind=k,at=timepoint(n),proof='已到岗')
    v=view(f,'wang')['jobs'][0]
    assert v['status']=='recruiting' and v['hired']==v['headcount']==2
    for w in ('liu','li','chen'):
        f.jobdo(w,'close',403,confirmed=True)
    f.jobdo('wang','close',422,confirmed=False)
    f.jobdo('wang','close',confirmed=True)
    f.upload(409)
    f.decide('chen',code=409)
    f.act('chen','outcome',409,kind='onboarded',at=timepoint(9))
    assert view(f,'liu',path)['history']
    assert view(f,'wang')['jobs'][0]['status']=='closed'
    assert all(view(f,w)['total']==0 for w in ('chen','liu','wang','li'))


def test_history(flow):
    f=flow
    path=prepare(f)
    assert not view(f,'wu')['jobs'] and not view(f,'zhao')['applications']
    assert not view(f,'chen','/workbench?org_id=f')['jobs']
    assert not view(f,'chen','/workbench?job_id=other')['applications']
    f.manual()
    f.decide('chen')
    f.decide('liu')
    with db() as c:
        entered=timepoint()
        update(c,'review_round',f.a['round_id'],entered=entered)
    board=view(f,'li')
    assert board['total']==1 and board['applications'][0]['entered']==entered
    assert board['applications'][0]['assigned'] and board['applications'][0]['label']=='待部门选择'
    f.decide('li','return')
    assert view(f,'li')['total']==0 and view(f,'chen')['total']==1
    f.act('chen','supplement',opinion='补充说明')
    f.decide('liu')
    f.decide('li')
    f.hire()
    x=view(f,'li',path)
    h=view(f,'li',path+'/history')
    actions=[e['action'] for e in h]
    assert actions.count('实际入职')==1 and '人工核验' in actions and '选择面试' in actions
    assert h[0]['version']==h[0]['file_version']==1
    assert x['outcomes'][0]['round_id']==x['rounds'][0]['id']
    assert x['rounds'][0]['standard']['jd'] and len(x['rounds'][0]['decisions'])==6
    assert x['rounds'][0]['file']['id']==f.a['resume_id']
    assert f.client('wu').get(BASE+path+'/history').status_code==404
    assert f.client('li').delete(BASE+path+'/history').status_code in (404,405)
    assert f.client('li').get(BASE+path+'/export').status_code in (404,405)
    assert f.client('li').post(BASE+path+'/export',json={}).status_code in (404,405,409,422)
    assert f.client('li').patch(BASE+path+'/history',json={}).status_code in (404,405)


def test_early_withdrawal(flow):
    f=flow
    path=prepare(f)
    select(f)
    f.act('li','assist')
    f.act('chen','arrange',at=timepoint(16))
    f.act('chen','outcome',kind='withdrew',at=timepoint(9))
    v=view(f,'chen',path)
    assert v['kind']=='withdrew' and v['result']=='候选人放弃'
    assert not v['todo'] and v['status']=='finished'
