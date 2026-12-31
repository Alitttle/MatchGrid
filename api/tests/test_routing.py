from .test_flow import flow, db, rows
from .test_jobs import view
from .test_outcomes import timepoint


def test_direct_and_optional_interview(flow):
    f=flow
    f.begin(False)
    f.jobdo('wang','close',409,confirmed=True)
    f.publish(f.upload())
    f.manual()
    f.act('chen','hold',opinion='补资料')
    f.act('chen','supplement',opinion='已核实')
    assert f.a['status']=='pending_specialist'
    f.decide('chen')
    assert f.a['status']=='pending_dept'
    path='/applications/'+f.a['id']
    assert view(f,'li',path)['rounds'][0]['direct']
    f.decide('li',slot='周五')
    assert not view(f,'chen',path)['todo']
    f.act('li','assist')
    assert view(f,'chen',path)['assist'] and view(f,'li',path)['todo']
    f.act('chen','outcome',403,kind='passed',at=timepoint())
    f.act('li','outcome',kind='passed',at=timepoint())
    assert not view(f,'chen',path)['assist']
    with db() as c:
        assert not rows(c,"SELECT * FROM decision WHERE stage='manager'")


def test_ordinary_dispute_and_resubmission(flow):
    f=flow
    f.begin(False)
    f.publish(f.upload())
    f.manual()
    f.decide('chen',code=422,disputed=True)
    f.decide('chen',dispute='职责存疑')
    assert f.a['status']=='pending_manager' and not view(f,'li')['applications']
    f.decide('liu')
    f.decide('li','return')
    f.act('chen','supplement',opinion='新证据')
    assert f.a['status']=='pending_manager'
    assert '新证据' not in str(view(f,'li','/applications/'+f.a['id']))
