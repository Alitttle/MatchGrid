from .test_flow import flow,db,get,update,rows,pdf,BASE,settings,JD
from .test_jobs import view
from api.app.duplicates import contacts
from api.app.resume_retention import cleanup,retire
from api.app.db import init_db


def test_extraction():
    assert contacts('(+86) 138-1111-2222  User@EXAMPLE.com','','')==('13811112222','user@example.com',False)
    assert contacts('13811112222 13911112222','','')==('','',True)
    assert contacts('referee: 13911112222','','')==('','',True)
    assert contacts('13811112222','+86 (139) 1111-2222','')==('13911112222','',True)


def test_exact_contacts_and_cancel(flow):
    f=flow
    f.begin()
    raw=pdf('138-1111-2222  example@EXAMPLE.com')
    f.publish(f.upload(data=raw))
    aid=f.a['id']
    assert not f.upload(data=pdf('no contacts'))['history']
    assert not f.upload(data=pdf(''))['history']
    for query in [dict(phone='+86 (138) 1111-2222'),dict(email=' Example@example.com ')]:
        t=f.upload(name='另一人',**query)
        assert t['history'][0]['kind']=='疑似同一人' and t['matches'][0]['id']==aid
    t=f.upload(files=[('files',('copy.pdf',raw,'application/pdf'))])
    assert len(t['history'])==1 and t['history'][0]['kind']=='同一份文件'
    path='/resume-intakes/'+t['id']+'/cancel'
    f.post('zhang',path,{},404)
    with db() as c:
        tmp=settings.staging_dir/get(c,'upload',t['id'])['storage_key']
        assert tmp.exists()
    f.post('chen',path,{},key='cancel')
    assert f.post('chen',path,{},key='cancel')['replayed']
    f.publish(t,code=409)
    with db() as c:
        assert not tmp.exists() and get(c,'upload',t['id'])['matches'] is None
        assert len(rows(c,'SELECT id FROM application'))==1
        assert len(rows(c,"SELECT id FROM audit WHERE action='取消上传简历'"))==1
    blank=pdf('')
    f.publish(f.upload(data=blank))
    t=f.upload(data=blank)
    assert t['history'][0]['kind']=='同一份文件' and not t['matches']
    f.publish(t,f.a['id'],422)
    f.publish(t)


def test_access_and_replay(flow):
    f=flow
    f.begin()
    jid=f.job['id']
    raw=pdf('same person')
    f.publish(f.upload(name='历史姓名',data=raw,phone='13811112222'))
    aid=f.a['id']
    f.decide('chen','reject')
    f.begin()
    j=f.job
    def replay():
        return f.post('chen','/jobs/'+j['id']+'/resume-intakes',
            dict(name='新人',source='招聘',rev=j['rev'],standard_id=j['standard_id']),
            key='repeat',files=[('files',('same.pdf',raw,'application/pdf'))])
    t=replay()
    assert not t['matches'] and t['history'][0]['result']=='未推荐'
    assert t['history'][0]['job']==JD['title']
    f.publish(t,aid,422)
    with db() as c:
        assert '历史姓名' not in str(rows(c,'SELECT response FROM receipt'))
        assert '历史姓名' not in str(rows(c,'SELECT matches FROM upload'))
        c.execute("UPDATE assignment SET active=0 WHERE job_id=? AND account_id='chen'",(jid,))
    f.publish(t,code=409)
    t=replay()
    assert t['replayed'] and t['restricted'] and not t['history'] and not t['matches']
    assert all(v not in str(t) for v in [aid,jid,'历史姓名','13811112222','未推荐',JD['title']])
    with db() as c:
        update(c,'job',jid,org_id='f')
    t=replay()
    assert not t['history'] and not t['restricted']
    f.publish(t)
    assert f.a['id']!=aid


def test_expiry_and_migration(flow):
    f=flow
    f.begin()
    raw=pdf('first version')
    f.publish(f.upload(phone='13811112222',email='join@example.com',data=raw))
    old=f.a.copy()
    f.publish(f.upload(phone='13911112222',email='join@example.com'),old['id'])
    fid=f.a['resume_id']
    path='/resume-versions/'+old['resume_id']+'/content'
    t=f.upload(phone='13811112222')
    with db() as c:
        retire(c,old['resume_id'],'2020-01-01T00:00:00Z')
    assert f.client('chen').get(BASE+path).status_code==404
    f.publish(t,code=409)
    assert not f.upload(data=raw,phone='13811112222')['history']
    assert f.upload(phone='13911112222')['history']
    assert cleanup()['indices_cleared']==1
    with db() as c:
        retire(c,fid)
        retire(c,fid)
        update(c,'upload',t['id'],expires_at='2020-01-01')
    assert cleanup()['stage_failures']==0
    assert cleanup()['indices_cleared']==0
    init_db(settings.db_path)
    assert not f.upload(phone='13911112222',email='join@example.com')['history']
    assert view(f,'chen','/applications/'+old['id'])['files'][0]['unavailable']
    with db() as c:
        assert not rows(c,'SELECT id FROM resume WHERE match_phone IS NOT NULL OR match_email IS NOT NULL')
        assert get(c,'upload',t['id'])['status']=='expired'


def test_duplicate_does_not_change_analysis(flow,monkeypatch):
    from api.app import ai
    f=flow
    settings.ai_provider='local'
    settings.score_rule='weighted-v1'
    run=ai.run_analysis
    inputs=[]
    def record(cfg,criteria,text):
        inputs.append((criteria,text))
        return run(cfg,criteria,text)
    monkeypatch.setattr(ai,'run_analysis',record)
    f.begin()
    data=pdf('process engineering')
    f.publish(f.upload(data=data))
    original=f.a['id']
    before=f.analyze()
    duplicate=f.upload(data=data)
    assert duplicate['history'][0]['kind']=='同一份文件'
    f.publish(duplicate)
    assert f.a['id']!=original
    after=f.analyze()
    assert len(inputs)==2 and inputs[0]==inputs[1]
    assert before['raw_score'] is not None and before['raw_score']==after['raw_score']
