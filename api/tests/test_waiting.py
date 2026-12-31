from datetime import datetime,timedelta
from api.app import waiting
from .test_flow import flow,db,ts,update,BASE
from .test_jobs import view


def test_calendar():
    entered='2026-06-01T15:59:00'
    assert waiting.calendar_days(entered,datetime(2026,6,1,15,59))==0
    assert waiting.calendar_days(entered,datetime(2026,6,2,15,59))==1
    assert waiting.calendar_days(entered,datetime(2026,6,2,16))==2
    assert waiting.calendar_days(None) is None


def test_thresholds(flow):
    f=flow
    f.begin()
    f.publish(f.upload())
    path='/admin/stage-days'
    day=view(f,'admin',path)['days']
    assert set(day.values())=={2}
    f.post('chen',path,day,403)
    f.post('admin',path,dict(day,pending_specialist=0),422)
    stamp=ts(waiting.now()-timedelta(days=2))
    with db() as c:
        update(c,'review_round',f.a['round_id'],entered=stamp)
    assert view(f,'chen')['applications'][0]['overdue']
    f.post('admin',path,dict(day,pending_specialist=3))
    f.manual()
    row=view(f,'chen')['applications'][0]
    assert not row['overdue'] and row['entered']==stamp and len(row['handlers'])==2
    assert not view(f,'wu')['applications'] and not view(f,'zhao')['applications']
    f.decide('chen')
    row=view(f,'liu')['applications'][0]
    assert row['wait_days']==0 and row['handlers']==['刘经理']
    with db() as c:
        update(c,'review_round',f.a['round_id'],entered=None)
        waiting.backfill(c)
    assert view(f,'liu')['applications'][0]['time_source']=='audit'
    with db() as c:
        update(c,'review_round',f.a['round_id'],entered=None)
        c.execute("DELETE FROM audit WHERE round_id=?",(f.a['round_id'],))
        waiting.backfill(c)
    row=view(f,'liu')['applications'][0]
    assert row['wait_days'] is None and not row['overdue']


def test_pause_return_and_reminder(flow):
    from .test_flow import JD
    f=flow
    f.begin()
    f.publish(f.upload())
    f.manual()
    f.decide('chen')
    f.decide('liu','return')
    rid=f.a['round_id']
    path='/jobs/'+f.job['id']+'/remind'
    d={'round_id':rid}
    f.post('liu',path,d,409)
    with db() as c:
        old=ts(waiting.now()-timedelta(days=3))
        update(c,'review_round',rid,entered=old)
    f.jobdo('wang','change',**JD)
    row=view(f,'chen')['applications'][0]
    assert row['paused'] and not row['overdue']
    f.post('liu',path,d,409)
    f.jobdo('liu','assign',ids=['chen'])
    assert not view(f,'zhang')['applications']
    f.post('liu',path,d)
    f.post('liu',path,d,409)
    row=view(f,'chen')['applications'][0]
    assert row['overdue'] and row['entered']==old and row['reminded']
    f.act('chen','supplement',opinion='补充资料')
    f.decide('liu','return')
    row=view(f,'chen')['applications'][0]
    assert not row['reminded'] and not row['overdue'] and row['wait_days']==0
    with db() as c:
        update(c,'review_round',rid,entered=None)
        c.execute("UPDATE audit SET at=? WHERE round_id=?",(ts(),rid))
        waiting.backfill(c)
    assert view(f,'chen')['applications'][0]['wait_days'] is None
