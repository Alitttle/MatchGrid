"""单实例有界分析队列。超时独立结算，阻塞调用返回后不得覆盖。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict
from datetime import timedelta, datetime
from threading import Timer, BoundedSemaphore

from .domain import *
from . import ai
from .common import criteria_of, latest_analysis, latest_manual
from .storage import pages
from .config import settings
from .db import connect, tx
from .security import now

pool=ThreadPoolExecutor(max_workers=settings.workers)
slots=BoundedSemaphore(settings.workers*2)
system={'id':'system','name':'分析服务','role':'系统'}


def schedule(c,r):
    num=one(c,'SELECT count(*) n FROM analysis WHERE round_id=?',(r['id'],))['n']+1
    uid=insert(c,'analysis',round_id=r['id'],attempt=num,status='running',created_at=ts(),started_at=ts(),
        model_ref=settings.ai_provider,deadline_at=ts(now()+timedelta(seconds=settings.ai_total_timeout)),
        rule=json.dumps({'rule':settings.score_rule,'standard':r['standard_id'],'file':r['resume_id']}))
    p=one(c,'SELECT version,model FROM prompt_revision WHERE active=1')
    c.execute("""INSERT INTO ai_call(analysis_id,prompt_version,provider,model,started_at,input_rate,output_rate)
                 SELECT ?,?,?,?,?,input_rate,output_rate FROM tenant""",
              (uid,p['version'],settings.ai_provider,p['model'] or settings.deepseek_model,ts()))
    return uid


def failed(kind,reason):
    return ai.AnalysisResult(False,failure_kind=kind,reason=reason)


def evaluate(c,x):
    r=get(c,'review_round',x['round_id'])
    f=get(c,'resume',r['resume_id'])
    from .duplicates import available
    if not available(f):
        return failed("file","原件已失效")
    from hashlib import sha256
    path=settings.files_dir/f['storage_key']
    if sha256(path.read_bytes()).hexdigest()!=f['sha256']:
        return failed('file','原件校验失败')
    texts=pages(path)
    criteria=criteria_of(c,r['standard_id'])
    from copy import copy
    cfg=copy(settings)
    call=one(c,"""SELECT a.model,a.provider,p.body FROM ai_call a JOIN prompt_revision p
                  ON p.version=a.prompt_version WHERE analysis_id=?""",(x['id'],))
    if call and call['provider']!=cfg.ai_provider:
        return failed('changed','接入方式已变更，请重新核验')
    if call:
        cfg.prompt_text=call['body']
        cfg.deepseek_model=call['model']
    cfg.usage={}
    output=ai.run_analysis(cfg,criteria,'\n'.join(texts))
    tokens=[cfg.usage.get(k) for k in ('prompt_tokens','completion_tokens')]
    if all(type(n) is int and 0<=n<10**10 for n in tokens):
        c.execute("""UPDATE ai_call SET input_tokens=?,output_tokens=?,
                     cost=(?*input_rate+?*output_rate)/1000000 WHERE analysis_id=?""",(*tokens,*tokens,x['id']))
    if not output.ok:
        return output
    if sorted(y.criterion_id for y in output.findings)!=sorted(y['id'] for y in criteria):
        return failed('untrusted','分析缺少条件或重复返回')
    for y in output.findings:
        if y.finding not in ('met','unmet','unknown'):
            return failed('untrusted','分析结论无法识别')
        if y.finding!='unknown' or y.quote:
            page=next((i for i,s in enumerate(texts,1) if y.quote and y.quote.strip() and y.quote in s),None)
            if not page:
                return failed('untrusted','引用无法定位，请人工核验')
            y.location='第 '+str(page)+' 页'
        else:
            y.location=None
        if y.finding!='met' and not y.gap:
            y.gap='待核实 · '+next(v['label'] for v in criteria if v['id']==y.criterion_id)
    output.gaps='；'.join(y.gap for y in output.findings if y.gap)
    groups=ai._group_results(criteria,output.findings)
    output.raw_score=ai._score(criteria,output.findings,groups) if settings.score_rule=='weighted-v1' else None
    return output


def finish(db,uid,out):
    with closing(connect(db)) as c,tx(c):
        x=get(c,'analysis',uid)
        c.execute('UPDATE ai_call SET elapsed_ms=? WHERE analysis_id=? AND elapsed_ms IS NULL',
                  (max(0,round((now()-datetime.fromisoformat(x['started_at'])).total_seconds()*1000)),uid))
        if x['status']!='running':
            return
        r=get(c,'review_round',x['round_id'])
        a=get(c,'application',r['application_id'])
        j=get(c,'job',a['job_id'])
        if latest_analysis(c,r['id'])['id']!=uid or current_round(c,a['id'])['id']!=r['id'] or latest_manual(c,r['id']) or r['status']!='pending_specialist':
            update(c,'analysis',uid,status='expired',finished_at=ts())
            return
        if ts()>=x['deadline_at']:
            out=failed('timeout','分析超时，请重试或转人工')
        if j['status']!='recruiting':
            out=failed('changed','岗位标准正在确认，请稍后再试')
        from .duplicates import available
        if not available(get(c,'resume',r['resume_id'])):
            out=failed('file','原件已失效')
        rule=json.loads(x['rule'])
        if out.ok:
            rule['groups']=ai._group_results(criteria_of(c,r['standard_id']),out.findings)
            for y in out.findings:
                insert(c,'evidence',analysis_id=uid,**asdict(y))
        update(c,'analysis',uid,finished_at=ts(),status='success' if out.ok else 'failed',
               raw_score=out.raw_score if out.ok else None,reason=out.reason,gaps=out.gaps,
               failure_kind=out.failure_kind,rule=json.dumps(rule),model_ref=out.model_ref or x['model_ref'])
        bump(c,a)
        log(c,system,j['id'],'分析完成' if out.ok else '分析失败','分析中',out.reason,r,uid)


def dispatch(uid):
    db=settings.db_path
    if not slots.acquire(blocking=False):
        finish(db,uid,failed('busy','分析繁忙，请重试或转人工'))
        return
    def work():
        try:
            with closing(connect(db)) as c:
                x=get(c,'analysis',uid)
                if x['status']!='running':
                    return
                out=evaluate(c,x) if x['deadline_at']>ts() else failed('timeout','分析超时')
            finish(db,uid,out)
        except Exception:
            finish(db,uid,failed('service_error','分析服务或原件暂不可用'))
        finally:
            timer.cancel()
            slots.release()
    timer=Timer(settings.ai_total_timeout,finish,(db,uid,failed('timeout','分析超时')))
    timer.daemon=True
    timer.start()
    pool.submit(work)


def recover():
    with closing(connect(settings.db_path)) as c:
        for x in rows(c,"SELECT id FROM analysis WHERE status='running'"):
            finish(settings.db_path,x['id'],failed('restart','服务重启，分析中断，请重试或转人工'))
