"""隔离企业数据目录，模拟远端服务响应，不访问真实模型。"""
import json
import hashlib
from datetime import timedelta
import httpx
from fastapi.testclient import TestClient
from api.app.main import app
from api.app.security import ts,now,verify_password
from api.app.privacy import mask
from api.app.platform_access import change
from .test_flow import flow,db,BASE,settings,JD
from .test_jobs import view
from .test_review import prepare


def enable(f):
    change('admin', True)
    f.clients.pop('admin',None)
    return f.client('admin')


def test_public_leads_and_revocation(flow):
    f=flow
    public=TestClient(app,headers={'X-XH-Request':'1','Idempotency-Key':'test-lead-0001'})
    target=BASE+'/platform/overview'
    assert public.get(target).status_code==401
    assert f.client('admin').get(target).status_code==403
    assert f.client('chen').get(target).status_code==403
    data=dict(company='测试企业',contact='测试用户',channel='test@example.com',scale='1',needs='试用')
    assert public.post(BASE+'/leads',json=data).status_code==422
    data.update(consent=True)
    saved=public.post(BASE+'/leads',json=data)
    assert saved.status_code==200 and public.post(BASE+'/leads',json=data).json()==saved.json()
    admin=enable(f)
    leads=admin.get(target).json()['leads']
    assert len(leads)==1 and leads[0]['id'].endswith(saved.json()['receipt'])
    path='/platform/leads/'+leads[0]['id']
    record=dict(state='跟进中',updated_at=leads[0]['updated_at'],note='待联系')
    f.post('chen',path,record,403)
    changed=f.post('admin',path,record)['lead']
    assert set(changed)=={'state','note','updated_at'}
    assert changed['state']=='跟进中' and changed['note']=='待联系' and changed['updated_at']!=leads[0]['updated_at']
    f.post('admin',path,record,409)
    change('admin',False)
    assert admin.get(target).status_code==401


def test_masks_and_confirmation(flow):
    f=flow
    f.begin()
    tel='13800138000'
    f.publish(f.upload(phone=tel,email='x@example.com'))
    path='/applications/'+f.a['id']
    assert tel not in json.dumps(view(f,'chen',path))
    assert tel not in json.dumps(view(f,'chen'))
    assert tel not in json.dumps(f.upload(phone=tel))
    f.post('chen',path+'/contact',{},422)
    f.post('li',path+'/contact',{'confirmed':True},403)
    assert f.post('chen',path+'/contact',{'confirmed':True})['phone']==tel
    assert '查看联系方式' in str(view(f,'chen',path+'/history'))
    assert mask('2018-2022，证件 12345619900101001X，电话 138-0013-8000')=='2018-2022，证件 [已隐藏]，电话 [已隐藏]'
    salt='00'*16
    old=hashlib.pbkdf2_hmac('sha256',b'test',bytes.fromhex(salt),60000)
    assert verify_password('test',salt+'$'+old.hex())


def test_usage_prompt_feedback(flow,monkeypatch):
    f=flow
    adm=enable(f)
    overview=lambda:adm.get(BASE+'/platform/overview').json()
    conf=overview()['tenant']
    saved=f.post('admin','/platform/tenant',dict(conf,input_rate=1,output_rate=2,blocked='限制词'))
    assert saved['tenant']==overview()['tenant'] and saved['tenant']['rev']==conf['rev']+1
    f.post('admin','/platform/tenant',conf,409)
    jd=dict(JD,criteria=[dict(JD['criteria'][0],label='限 制 词')],submit=True,rev=0)
    f.post('wang','/jobs',jd,422)
    revision=f.post('admin','/platform/prompts',dict(body='模拟指令',note='测试',model='test-model'))
    assert revision['version']==revision['prompt']['version']==2 and not revision['prompt']['active']
    switch=dict(current=1,review='模拟报告')
    f.post('admin','/platform/prompts/2/activate',switch,422)
    active=f.post('admin','/platform/prompts/2/activate',dict(switch,confirmed=True))
    assert active['prompt']['active'] and active['prompt']['review']=='模拟报告'
    path=prepare(f,True)
    monkeypatch.setattr(settings,'ai_provider','deepseek')
    monkeypatch.setattr(settings,'deepseek_api_key','fake')
    monkeypatch.setattr(settings,'allow_remote',True)
    def fake(url,**kwargs):
        body=kwargs['json']
        assert body['model']=='test-model' and body['messages'][0]['content']=='模拟指令'
        items=json.loads(body['messages'][1]['content'])['岗位条件']
        answer=[dict(id=x['id'],finding='met',quote='process') for x in items]
        return httpx.Response(200,request=httpx.Request('POST',url),json={
            'usage':{'prompt_tokens':100,'completion_tokens':40},
            'choices':[{'message':{'content':json.dumps(answer)}}]})
    monkeypatch.setattr(httpx,'post',fake)
    assert f.analyze()['status']=='success'
    row=overview()['calls'][0]
    assert row['cost']==0.00018 and row['elapsed_ms']>=0 and row['prompt_version']==2
    f.post('admin','/platform/prompts/1/activate',dict(switch,current=2,confirmed=True))
    f.act('chen','correct',score=60,reason='不应出现在导出文件内')
    f.decide('chen')
    corr=view(f,'liu',path)['rounds'][0]['corrections'][0]
    f.act('liu','resolve',choice='adopted',correction_id=corr['id'],opinion='模拟')
    f.post('liu','/platform/export',dict(confirmed=True),403)
    f.post('admin','/platform/export',{},422)
    data=f.post('admin','/platform/export',dict(confirmed=True,version='2'))
    assert len(data)==1 and data[0]['final_score']==60 and '不应出现' not in str(data)
    assert f.post('admin','/platform/export',dict(confirmed=True,version='1'))==[]


def test_remind(flow):
    f=flow
    f.job=f.post('wang','/jobs',dict(**JD,submit=True,rev=0))
    f.jobdo('liu','send_back',content='补充条件')
    path='/jobs/'+f.job['id']+'/remind'
    f.post('liu',path,{},409)
    with db() as c:
        c.execute('UPDATE job SET entered=?',(ts(now()-timedelta(days=2)),))
    f.post('liu',path,{})
    f.post('liu',path,{},409)
    assert view(f,'wang')['jobs'][0]['reminded']


def test_redline_and_scheduled_backup(flow,tmp_path,monkeypatch):
    from api.app.ai import Finding,_score
    from api.app.scheduled_backup import run
    from api.app.recovery import copy_store
    from api.app.db import connect
    from contextlib import closing
    criteria=[dict(x,redline=i==1) for i,x in enumerate(JD['criteria'])]
    job=flow.post('wang','/jobs',dict(JD,criteria=criteria,submit=True,rev=0))
    standard=view(flow,'wang','/jobs/'+job['id'])['standards'][0]
    items=standard['criteria']
    assert items[1]['redline']
    assert _score(items,[Finding(items[0]['id'],'met','x',None,None)],{1:'met'}) is None
    monkeypatch.setenv('MATCHGRID_BACKUPS',str(tmp_path/'copies'))
    backup=run()
    restored=tmp_path/'restored'
    assert (backup/'verified').exists()
    copy_store(backup,restored)
    with closing(connect(restored/'xinghe.db')) as c:
        assert c.execute('SELECT count(*) FROM tenant').fetchone()[0]==1
        assert c.execute('SELECT count(*) FROM criterion WHERE redline=1').fetchone()[0]==1
        assert c.execute('SELECT count(*) FROM session WHERE revoked=0').fetchone()[0]==0
