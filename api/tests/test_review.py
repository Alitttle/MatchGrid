import time
from threading import Event
import pytest
from api.app import worker,ai
from api.app.domain import insert
from .test_flow import flow,db,BASE,settings,rows,get,update
from .test_jobs import view


def prepare(f,scored=False):
    if scored:
        settings.ai_provider='local'
        settings.score_rule='weighted-v1'
    f.begin()
    f.publish(f.upload(phone='123'))
    return '/applications/'+f.a['id']


def test_analysis(flow,monkeypatch):
    f=flow
    path=prepare(f)
    settings.ai_provider='local'
    assert f.analyze()['raw_score'] is None
    v=view(f,'chen',path)
    x=v['rounds'][0]['analysis']
    assert x['groups']=={'1':'met'} and x['evidence'][0]['location']=='第 1 页'
    assert x['evidence'][1]['finding']=='unknown' and v['status']=='pending_specialist'
    f.publish(f.upload(phone='123'),f.a['id'])
    def fake(cfg,crit,text):
        return ai.AnalysisResult(True,[ai.Finding(i['id'],'unmet','invented',None,None) for i in crit],99)
    monkeypatch.setattr(ai,'run_analysis',fake)
    x=f.analyze()
    assert x['failure_kind']=='untrusted' and x['raw_score'] is None and not x['evidence']
    monkeypatch.setattr(ai,'run_analysis',lambda *_:ai.AnalysisResult(True,[],100))
    assert f.analyze()['failure_kind']=='untrusted'
    assert len(view(f,'chen',path)['rounds'][0]['attempts'])==2


def test_timeout(flow,monkeypatch):
    f=flow
    path=prepare(f,True)
    started,release,done=Event(),Event(),Event()
    run=ai.run_analysis
    def slow(*args):
        started.set()
        release.wait(3)
        done.set()
        return run(*args)
    monkeypatch.setattr(ai,'run_analysis',slow)
    settings.ai_total_timeout=.3
    f.act('chen','analyze',202)
    assert started.wait(1)
    assert view(f,'chen')['total']==1
    assert view(f,'chen',path)['analysis_status']=='分析中'
    time.sleep(.45)
    a=view(f,'chen',path)
    assert a['rounds'][0]['analysis']['failure_kind']=='timeout'
    f.a['rev']=a['rev']
    f.act('chen','manual',facts='原件第1页',items='相关',gaps='经验',unknowns='职责',reason='待访谈')
    release.set()
    assert done.wait(1)
    time.sleep(.1)
    a=view(f,'chen',path)
    assert a['score'] is None and a['analysis_status']=='人工核验'
    f.decide('chen')
    assert view(f,'liu',path)['rounds'][0]['manual']['facts']=='原件第1页'


def test_restart(flow,monkeypatch):
    f=flow
    path=prepare(f)
    with monkeypatch.context() as paused:
        paused.setattr(worker,'dispatch',lambda *_:None)
        f.act('chen','analyze',202)
    worker.recover()
    v=view(f,'chen',path)
    assert v['rounds'][0]['analysis']['failure_kind']=='restart'
    f.a['rev']=v['rev']
    f.manual()
    assert view(f,'chen',path)['score'] is None


@pytest.mark.parametrize('choice,value',[('adopted',66),('rejected',10)])
def test_scores(flow,choice,value):
    f=flow
    path=prepare(f,True)
    assert f.analyze()['raw_score']==10
    f.act('chen','correct',422,score=101,reason='错分')
    f.act('chen','correct',422,score=66,reason='')
    f.act('chen','correct',score=66,reason='相关主导经历')
    f.decide('chen')
    f.decide('liu',code=409)
    v=view(f,'liu',path)
    corr=v['rounds'][0]['corrections'][0]
    with db() as c:
        insert(c,'grant_role',account_id='chen',org_id='m',role='manager')
    f.post('chen','/session/active-role',{'role':'manager'})
    d=dict(choice=choice,correction_id=corr['id'],opinion='复核意见')
    f.act('chen','resolve',403,**d)
    f.act('liu','resolve',**d)
    v=view(f,'liu',path)
    assert v['score']==value and v['rounds'][0]['analysis']['raw_score']==10
    assert v['status']=='pending_manager' and not view(f,'li')['applications']
    f.decide('liu')
    assert view(f,'li',path)['score']==value


def test_expired(flow):
    f=flow
    path=prepare(f,True)
    f.analyze()
    f.act('chen','correct',score=50,reason='核实')
    f.publish(f.upload(phone='123'),f.a['id'])
    v=view(f,'chen',path)
    assert v['score'] is None and v['rounds'][1]['corrections'][0]['status']=='expired'


def test_manual(flow):
    f=flow
    path=prepare(f)
    assert f.analyze()['raw_score'] is None
    f.act('chen','correct',409,score=55,reason='不可改')
    f.act('chen','manual',422,facts='')
    f.decide('chen',code=422)
    f.manual()
    f.decide('chen',code=422,reason='')
    f.decide('chen',code=422,gaps='')
    f.decide('chen')
    assert view(f,'liu',path)['score'] is None


def test_visibility(flow):
    f=flow
    path=prepare(f,True)
    f.analyze()
    f.decide('liu',code=404)
    f.decide('chen',code=422,opinion='')
    f.decide('chen')
    assert not view(f,'li')['applications']
    assert view(f,'liu',path)['score']==10
    f.decide('chen',code=409)
    f.decide('li',code=404)
    payload=dict(rev=f.a['rev'],round_id=f.a['round_id'],choice='approve',opinion='同意')
    f.a.update(f.post('liu',path+'/decide',payload,key='manager'))
    assert f.post('liu',path+'/decide',payload,key='manager')['replayed']
    f.post('liu',path+'/decide',payload,409)
    assert view(f,'li')['total']==1
    f.decide('zhao',code=404)
    f.decide('li','reject',422,opinion='')
    f.decide('li','reject',opinion='未达到要求')
    assert view(f,'chen',path)['status']=='stopped'


def test_returns(flow):
    f=flow
    path=prepare(f)
    f.manual()
    f.decide('chen')
    f.decide('liu','return',422,opinion='')
    f.decide('liu','return',opinion='补充项目')
    assert view(f,'chen')['total']==1 and not view(f,'li')['applications']
    f.act('chen','supplement',opinion='负责质控')
    f.decide('liu')
    old=f.a.copy()
    f.decide('li','return',422,opinion='')
    f.decide('li','return',opinion='补充职责')
    f.decide('li',code=409,rev=old['rev'])
    f.act('chen','supplement',422,opinion=' ')
    f.act('chen','supplement',opinion='新证据待核')
    before=view(f,'li',path)
    assert '新证据待核' not in str(before) and not before['todo']
    assert view(f,'liu')['total']==1
    f.decide('li',code=409)
    f.decide('liu')
    after=view(f,'li',path)
    assert '新证据待核' in str(after) and after['todo']
    assert after['rounds'][0]['delivered_at']>after['rounds'][0]['first_delivered_at']
    f.decide('li')
    assert view(f,'chen',path)['status']=='pending_arrange'
    f.publish(f.upload())
    f.manual()
    f.decide('chen')
    f.decide('liu','reject')
    assert len(view(f,'li')['applications'])==1


def test_poll_revision_is_from_same_snapshot(flow, monkeypatch):
    """在读取应聘版本和分析材料的间隙完成写入，避免成功结果配上旧版本。"""
    from api.app import reviews
    f = flow
    path = prepare(f, True)
    queued = []
    monkeypatch.setattr(worker, 'dispatch', queued.append)
    f.act('chen','analyze',202)
    rev = f.a['rev']
    uid, = queued
    with db() as c:
        completed = worker.evaluate(c, get(c, 'analysis', uid))
    assert completed.ok
    original = reviews.materials
    def commit_during_read(c, r):
        monkeypatch.setattr(reviews, 'materials', original)
        worker.finish(settings.db_path, uid, completed)
        return original(c, r)
    monkeypatch.setattr(reviews, 'materials', commit_during_read)
    poll = lambda: f.client('chen').get(BASE+path+'/analyses').json()
    snapshot = poll()
    assert (snapshot['analysis']['status'],snapshot['rev']) == ('running',rev)
    latest = poll()
    assert (latest['analysis']['status'],latest['rev']) == ('success',rev+1)
    f.a['rev'] = latest['rev']
    f.act('chen','correct',score=64,reason='按新分析提交')
