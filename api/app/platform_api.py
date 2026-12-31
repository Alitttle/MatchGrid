"""平台操作只允许显式授权的超管。一个部署对应一个租户，部门仍为 org。"""
import base64
import hashlib
import math
import re
from contextlib import closing
from datetime import timedelta
from fastapi import APIRouter,Request
from .config import settings
from .db import connect,tx,one
from .domain import candidate,field,insert,rows,check,need,log,update,get,forbidden,ts,access
from .security import COOKIE,current_user,now
from .errors import bad_request
from .common import require_role
from . import admin, waiting

router=APIRouter()


def db():
    return closing(connect(settings.db_path))


def actor(c,request,platform=True):
    u=current_user(c,request.cookies.get(COOKIE))
    if platform and not u['is_super_admin']:
        raise forbidden('仅平台超管可操作')
    return u


def audit(c,u,action,ref):
    insert(c,'audit',actor_id=u['id'],actor_name=u['name'],role='平台超管',
           target_type='平台',target_ref=str(ref),action=action,at=ts())


def text(d,k,label,size,required=True):
    s=field(d,k,label,required)
    need(len(s)<=size,label+'过长',k)
    return s


@router.post('/leads')
def receive(request:Request,d:dict):
    if request.url.scheme!='https' and request.client.host not in ('127.0.0.1','::1','testclient'):
        raise forbidden('请通过 HTTPS 提交')
    need(d.get('consent') is True,'请确认联系授权')
    values={k:text(d,k,label,n) for k,label,n in [
        ('company','企业名称',100),('contact','联系人',50),('channel','邮箱或电话',120),
        ('scale','招聘规模',60),('needs','需求说明',1000)]}
    need(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+|\+?[\d ()-]{7,24}',values['channel'])
         and ('@' in values['channel'] or len(re.sub(r'\D','',values['channel']))>=7),'请核对邮箱或电话')
    key=request.headers.get('idempotency-key','')
    need(12<=len(key)<=100,'请刷新后提交')
    client=hashlib.sha256((ts()[:10]+request.client.host).encode()).hexdigest()
    with db() as c,tx(c):
        old=one(c,'SELECT id FROM lead WHERE request_key=?',(key,))
        if old:
            return {'receipt':old[0][-10:]}
        count=one(c,'SELECT count(*) FROM lead WHERE client=? AND created_at>?',(client,ts(now()-timedelta(minutes=10))))[0]
        check(count<5,'提交过于频繁，请稍后再试')
        uid=insert(c,'lead',**values,created_at=ts(),updated_at=ts(),request_key=key,client=client)
        return {'receipt':uid[-10:]}


@router.post('/applications/{uid}/contact')
def reveal(uid:str,request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request,False)
        require_role(u,'specialist','manager')
        j,a,rr=candidate(c,u,uid)
        need(d.get('confirmed') is True,'请先确认查看联系方式')
        log(c,u,j['id'],'查看联系方式',None,None,rr[0])
        return {k:a[k] for k in ('phone','email')}


@router.get('/admin/stage-days')
def stage_days(request:Request):
    with db() as c:
        require_role(actor(c,request,False),'admin')
        return dict(labels=waiting.STAGES,days=waiting.limits(c))


@router.post('/admin/stage-days')
def save_days(request:Request,d:dict):
    with db() as c,tx(c):
        return waiting.save(c,actor(c,request,False),d)


@router.post('/jobs/{uid}/remind')
def remind(uid:str,request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request,False)
        require_role(u,'manager')
        j=access(c,u,uid)
        rid=d.get('round_id')
        stage=j
        if rid:
            stage=get(c,'review_round',rid)
            job,application,rr=candidate(c,u,stage['application_id'])
            check(job['id']==uid and rr[0]['id']==rid and stage['status'] in ('need_supplement','pending_dept','pending_arrange','tracking'))
        else:
            check(j['status'] in ('clarifying','pending_dept','pending_spec'))
        if rid:
            from .queries import app_view
            check(app_view(c,u,job,application,rr)['overdue'],'当前阶段未超时或已暂停')
        else:
            check(stage['entered']<=ts(now()-timedelta(hours=24)),'当前节点未超过 24 小时')
        check(not one(c,'SELECT 1 FROM reminder WHERE job_id=? AND round_id IS ? AND sent_at>?',
                      (uid,rid,ts(now()-timedelta(hours=1)))),'一小时内已催办')
        insert(c,'reminder',job_id=uid,round_id=rid,sender=u['id'],stage=stage['status'],sent_at=ts())
        log(c,u,uid,'站内催办',None,None,stage if rid else None)
        return {'sent':True}


@router.get('/platform/overview')
def overview(request:Request):
    with db() as c:
        c.execute('BEGIN')
        actor(c,request)
        calls=rows(c,"""SELECT date(m.started_at,'+8 hours') day,m.model,m.provider,m.prompt_version,
                    m.input_tokens,m.output_tokens,m.cost,m.elapsed_ms,a.status,a.failure_kind,m.started_at
                    FROM ai_call m JOIN analysis a ON a.id=m.analysis_id ORDER BY m.started_at DESC""")
        return dict(tenant=get(c,'tenant','default'),prompts=rows(c,'SELECT * FROM prompt_revision ORDER BY version DESC'),
                    calls=calls,templates=admin.templates_all(c),
                    leads=rows(c,'SELECT id,company,contact,channel,scale,needs,state,note,updated_at,created_at FROM lead ORDER BY created_at DESC'),
                    jobs=rows(c,'SELECT id,title FROM job WHERE status!=? ORDER BY created_at DESC','draft'),
                    feedback=rows(c,"""SELECT status,count(*) n FROM correction GROUP BY status"""))


@router.post('/platform/tenant')
def save_tenant(request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request)
        tenant=get(c,'tenant','default')
        check(tenant['rev']==d.get('rev'))
        name=text(d,'name','企业名',40)
        color=field(d,'color','主题色')
        need(re.fullmatch('#[0-9a-fA-F]{6}',color),'主题色格式错误')
        logo=text(d,'logo','标志',150000,False)
        if logo:
            need(re.fullmatch(r'data:image/(png|jpeg|webp);base64,[a-zA-Z0-9+/]+=*',logo),'请上传小于 100 KB 的 PNG、WebP 或 JPG')
            try:
                raw=base64.b64decode(logo.split(',')[1],validate=True)
            except ValueError:
                raise bad_request('图片编码错误')
            need(len(raw)<=102400 and raw.startswith((b'\x89PNG',b'\xff\xd8\xff',b'RIFF')),'图片格式或大小不符')
        blocked='\n'.join(''.join(x.split()) for x in text(d,'blocked','限制词',500,False).splitlines() if x.strip())
        rates={}
        for k in ('input_rate','output_rate'):
            x=d.get(k)
            if x=='': x=None
            need(x is None or type(x) in (int,float) and math.isfinite(x) and 0<=x<=1000000,'请检查每百万 Token 单价')
            rates[k]=x
        update(c,'tenant','default',name=name,logo=logo,color=color,blocked=blocked,rev=tenant['rev']+1,**rates)
        audit(c,u,'更新企业配置',tenant['rev']+1)
        return {'ok':True,'tenant':get(c,'tenant','default')}


@router.post('/platform/prompts')
def create_prompt(request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request)
        body=text(d,'body','提示词',6000)
        note=text(d,'note','变更说明',300)
        model=text(d,'model','模型名称',100)
        need(re.fullmatch(r'[A-Za-z0-9._/-]+',model),'模型名称格式有误')
        v=c.execute('INSERT INTO prompt_revision(body,note,model,author,created_at) VALUES(?,?,?,?,?)',
                    (body,note,model,u['name'],ts())).lastrowid
        audit(c,u,'新增提示词',v)
        return {'version':v,'prompt':dict(one(c,'SELECT * FROM prompt_revision WHERE version=?',(v,)))}


@router.post('/platform/prompts/{version}/activate')
def activate(version:int,request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request)
        v=one(c,'SELECT * FROM prompt_revision WHERE version=?',(version,))
        check(v and not v['active'] and one(c,'SELECT version FROM prompt_revision WHERE active=1')[0]==d.get('current'))
        need(d.get('confirmed') is True,'需确认已通过 OpenJudge 回归')
        review=text(d,'review','OpenJudge 回归报告编号或路径',300)
        c.execute('UPDATE prompt_revision SET active=0 WHERE active=1')
        c.execute('UPDATE prompt_revision SET active=1,review=? WHERE version=?',(review,version))
        audit(c,u,'切换提示词 V'+str(version),review)
        return {'version':version,'prompt':dict(one(c,'SELECT * FROM prompt_revision WHERE version=?',(version,)))}


@router.post('/platform/leads/{uid}')
def follow(uid:str,request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request)
        lead=get(c,'lead',uid)
        check(d.get('updated_at')==lead['updated_at'])
        state=field(d,'state','跟进状态')
        allowed={'待联系':['跟进中','已关闭'],'跟进中':['已转化','已关闭'],'已转化':[],'已关闭':['跟进中']}
        need(state==lead['state'] or state in allowed[lead['state']],'请先标记跟进中，或检查当前状态')
        update(c,'lead',uid,state=state,note=text(d,'note','跟进备注',1000,False),updated_at=ts())
        audit(c,u,'更新线索 · '+state,uid)
        saved=one(c,'SELECT state,note,updated_at FROM lead WHERE id=?',(uid,))
        return {'ok':True,'lead':dict(saved)}


@router.post('/platform/export')
def export(request:Request,d:dict):
    with db() as c,tx(c):
        u=actor(c,request)
        need(d.get('confirmed') is True,'请确认导出')
        # 只导出判定与数值，不导出自由文本、简历或联系方式。
        data=rows(c,"""SELECT k.id sample_id,j.id job_id,s.version standard_version,m.prompt_version,
                  date(k.created_at,'+8 hours') day,a.raw_score,k.proposed,k.status,
                  CASE WHEN k.status='adopted' THEN k.proposed ELSE a.raw_score END final_score,
                  (SELECT count(*) FROM evidence e WHERE e.analysis_id=a.id AND e.finding='met') matched,
                  (SELECT count(*) FROM evidence e WHERE e.analysis_id=a.id AND e.finding='unknown') unknowns
                  FROM correction k JOIN analysis a ON a.id=k.analysis_id JOIN review_round r ON r.id=a.round_id
                  JOIN standard s ON s.id=r.standard_id JOIN application b ON b.id=r.application_id
                  JOIN job j ON j.id=b.job_id LEFT JOIN ai_call m ON m.analysis_id=a.id
                  WHERE k.status IN ('adopted','rejected') AND (?='' OR j.id=?)
                  AND (?='' OR m.prompt_version=?) AND (?='' OR date(k.created_at,'+8 hours')>=?)
                  AND (?='' OR date(k.created_at,'+8 hours')<=?) ORDER BY k.created_at""",
                  *(v for key in ('job','version','start','end') for v in [str(d.get(key) or '')]*2))
        audit(c,u,'导出改分评测样本',len(data))
        return data
