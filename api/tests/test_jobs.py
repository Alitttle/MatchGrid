from .test_flow import flow,JD,db,BASE,update,rows,get,pdf,settings


def view(f,who,path='/workbench'):
    r=f.client(who).get(BASE+path)
    assert r.status_code==200,r.text
    return r.json()


def test_jobs(flow):
    f=flow
    f.job=f.post('wang','/jobs',{'rev':0})
    assert view(f,'liu')['total']==0 and not view(f,'liu')['jobs']
    for d in ({'headcount':0},{'headcount':1.5},{'title':' '},{'jd':''}):
        assert f.jobdo('wang','submit',422,**dict(JD,**d))['error']['fields']
    f.jobdo('wang','submit',422,**dict(JD,criteria=[]))
    f.jobdo('wang','submit',**JD)
    assert view(f,'liu')['total']==1
    with db() as c:
        update(c,'account','wu',enabled=0)
    f.jobdo('liu','assign',422,ids=['wu'])
    f.jobdo('liu','send_back',422,content=' ')
    f.jobdo('liu','send_back',content='需核权重')
    assert view(f,'wang')['total']==1
    f.jobdo('wang','confirm',409)
    f.jobdo('wang','change',**dict(JD,jd='修订职责'))
    f.jobdo('liu','assign',ids=['chen','zhang'])
    j=view(f,'zhang','/jobs/'+f.job['id'])
    assert j['status']=='recruiting' and j['standards'][0]['manager_name']=='刘经理'
    assert [x['name'] for x in j['exchanges'][:2]]==['刘经理']
    assert j['standards'][0]['dept_name']=='王主任' and len(j['assigned'])==2


def test_versions(flow):
    f=flow
    f.begin()
    f.publish(f.upload())
    f.manual()
    for w in ('chen','liu','li'):
        f.decide(w)
    old=f.a.copy()
    f.publish(f.upload())
    f.decide('chen','reject')
    f.jobdo('wang','change',**dict(JD,jd='新版'))
    f.upload(409)
    f.act('chen','reevaluate',409,standard_id=f.job['standard_id'])
    stale=f.job.copy()
    f.jobdo('liu','send_back',content='请补充')
    f.jobdo('wang','change',**JD)
    f.jobdo('liu','assign',409,ids=['chen'],rev=stale['rev'],standard_id=stale['standard_id'])
    f.jobdo('liu','assign',ids=['chen','zhang'])
    f.act('chen','reevaluate',standard_id=f.job['standard_id'])
    assert [r['standard']['version'] for r in view(f,'chen','/applications/'+f.a['id'])['rounds']]==[3,1]
    v=view(f,'chen','/applications/'+old['id'])
    assert v['version']==1 and v['status']=='pending_arrange'


def test_pdf(flow,monkeypatch):
    f=flow
    f.begin()
    f.upload(415,data=b'fake')
    f.upload(422,data=b'%PDF-broken')
    f.upload(415,files=[('files',('a.doc',pdf()))])
    f.upload(422,files=[('files',('x.pdf',pdf()))]*2)
    with monkeypatch.context() as m:
        m.setattr(settings,'upload_max_bytes',10)
        f.upload(413)
    assert not view(f,'chen')['applications']
    t=f.upload(data=pdf(''))
    assert t['has_text']==0
    f.publish(t)
    f.manual()
    assert not f.upload()['matches']
    f.publish(f.upload(phone='123-45',email='Test@a.com'))
    aid=f.a['id']
    t=f.upload(phone='12345')
    assert t['matches'][0]['id']==aid
    f.publish(t,None,422)
    f.publish(t,aid)
    assert f.a['version']==2
    t=f.upload(email='test@A.com')
    assert t['matches']
    f.publish(t)
    assert f.a['id']!=aid
    f.begin()
    t=f.upload(phone='12345')
    assert not t['matches']
    f.publish(t)
    f.decide('chen','reject')
    assert view(f,'chen','/applications/'+aid)['status']=='pending_specialist'


def test_files(flow):
    f=flow
    f.begin()
    f.publish(f.upload(phone='123'))
    first=f.a.copy()
    t,u=f.upload(phone='123'),f.upload(phone='123')
    f.publish(t,first['id'])
    f.publish(u,first['id'],409)
    path='/applications/'+first['id']
    x=view(f,'zhang',path)
    assert x['rounds'][1]['file']['id']==first['resume_id'] and x['files'][0]['author']=='小陈'
    assert f.client('zhang').get(BASE+'/resume-versions/'+first['resume_id']+'/content').status_code==200
    assert f.client('wu').get(BASE+path).status_code==404
    f.manual()
    f.decide('chen')
    f.publish(f.upload(phone='123'),first['id'])
    assert len(view(f,'liu',path)['files'])==1
    assert view(f,'liu',path)['file_version']==2
    assert f.client('liu').get(BASE+'/resume-versions/'+f.a['resume_id']+'/content').status_code==404
