"""真实 FastAPI、文件系统和 SQLite。所有身份及 PDF 为合成测试资料。"""
import io
import time
import uuid
from contextlib import closing
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from api.app.main import app, settings, db
from api.app import security
from api.app.seed import setup
from api.app.domain import get, rows, ts, insert, one, update

BASE='/api/v1'
JD=dict(title='生产工艺工程师',headcount=2,jd='生产工艺导入',criteria=[
    dict(label=x,weight=w,kind='required',logic='or',group_no=1) for x,w in [('process',10),('lead',90)]])


def pdf(text='process engineering'):
    f=io.BytesIO()
    p=canvas.Canvas(f)
    p.drawString(50,700,text)
    p.showPage()
    p.save()
    return f.getvalue()


class Flow:
    def __init__(self):
        self.clients={}
        self.job={}
        self.a={}

    def client(self,who):
        if who not in self.clients:
            h=TestClient(app,headers={'X-XH-Request':'1'})
            assert h.post(BASE+'/login',json=dict(username=who,password='test')).status_code==200
            self.clients[who]=h
        return self.clients[who]

    def post(self,who,path,d,code=200,key=None,files=None):
        kw=dict(data=d,files=files) if files else dict(json=d)
        r=self.client(who).post(BASE+path,headers={'Idempotency-Key':key or str(uuid.uuid4())},**kw)
        assert r.status_code==code,(path,r.text)
        return r.json()

    def jobdo(self,who,act,code=200,key=None,**kw):
        j=self.job
        result=self.post(who,'/jobs/'+j['id']+'/'+act,dict({'rev':j['rev'],'standard_id':j['standard_id']},**kw),code,key)
        if code==200:
            self.job=result
        return result

    def begin(self,priority=True,headcount=2):
        self.job=self.post('wang','/jobs',dict(JD,priority=priority,headcount=headcount,submit=True,rev=0))
        self.jobdo('liu','assign',ids=['chen','zhang'])

    def upload(self,code=200,data=None,files=None,**kw):
        j=self.job
        d=dict(dict(rev=j['rev'],standard_id=j['standard_id'],name='李明',source='现场'),**kw)
        return self.post('chen','/jobs/'+j['id']+'/resume-intakes',d,code,files=files or [('files',('a.pdf',pdf() if data is None else data,'application/pdf'))])

    def publish(self,t,target='new',code=200):
        result=self.post('chen','/resume-intakes/'+t['id']+'/confirm',dict(rev=self.job['rev'],target=target),code)
        if code==200:
            self.a=result
        return result

    def act(self,who,action,code=200,key=None,**kw):
        a=self.a
        result=self.post(who,'/applications/'+a['id']+'/'+action,dict({'rev':a['rev'],'round_id':a['round_id']},**kw),code,key)
        if code<300:
            self.a.update(result)
        return result

    def analyze(self):
        self.act('chen','analyze',202)
        for _ in range(150):
            v=self.client('chen').get(BASE+'/applications/'+self.a['id']+'/analyses').json()
            if v['analysis']['status']!='running':
                self.a['rev']=v['rev']
                return v['analysis']
            time.sleep(.02)
        raise AssertionError('分析超时')

    def manual(self):
        assert self.analyze()['status']=='failed'
        self.act('chen','manual',facts='第一页工艺项目',items='符合要求',unknowns='是否主导',gaps='待核对',reason='相关经历')

    def decide(self,who,choice='approve',code=200,**kw):
        return self.act(who,'decide',code,**dict(dict(opinion='已核验',reason='有经验',gaps='项目职责待核对',choice=choice,other_reason=True),**kw))

    def hire(self):
        start=security.now()-timedelta(days=10)
        self.act('li','assist')
        self.act('chen','arrange',at=ts(start)+'Z')
        for i,k in enumerate(['passed','offered','declined','accepted','expected','onboarded'],1):
            self.act('li' if k=='passed' else 'chen','outcome',at=ts(start+timedelta(days=i))+'Z',kind=k,proof='人事核实名单',date='2027-01-01')
            with db() as c:
                from api.app.common import hired_count
                assert hired_count(c,self.job['id'])==int(i==6)


@pytest.fixture
def flow(tmp_path,monkeypatch):
    from api.app.config import Settings
    for k,v in vars(Settings({'data_dir':tmp_path,'analysis':{'provider':'none'}})).items():
        monkeypatch.setattr(settings,k,v)
    setup('test')
    with TestClient(app):
        yield Flow()


def test_core(flow):
    f=flow
    f.begin(headcount=1)
    f.publish(f.upload())
    f.manual()
    for who in ('chen','liu','li'):
        f.decide(who)
    f.hire()
    f.jobdo('wang','close',confirmed=True)
    with db() as c:
        assert get(c,'job',f.job['id'])['status']=='closed'
        assert len(rows(c,'SELECT * FROM outcome'))==7
        assert len(rows(c,'SELECT * FROM decision'))==3
        assert len(rows(c,'SELECT * FROM manual'))==1
