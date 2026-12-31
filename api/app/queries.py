"""工作台、详情与历史共享相同的可见性和送达边界。"""
from .domain import *
from .common import (JOB_STATUS,ROUND_STATUS,OUTCOME_KIND,OUTCOME_TRANSITIONS,
                     hired_count,assigned_specialists,standard_out)
from .jobs import latest,active_work,eligible
from .reviews import materials
from .privacy import mask
from . import reasons, waiting, board_data
from functools import cache
from .config import settings

JOB_OWNER={'pending_assign':'manager','clarifying':'specialist','pending_dept':'dept','pending_spec':'specialist'}
ROUND_OWNER={'pending_specialist':'specialist','pending_manager':'manager','pending_dept':'selector',
             'need_supplement':'specialist','pending_arrange':'specialist','tracking':'specialist'}


def standard(c,s):
    out=standard_out(c,s)
    out.update(manager_name=person(c,s['manager_id']),dept_name=person(c,s['dept_confirmed_by']),spec_name=person(c,s['spec_confirmed_by']))
    return out


def job_view(c,u,j,detail=False):
    jid=j['id']
    s=latest(c,jid)
    owner=JOB_OWNER.get(j['status'])
    mine=j['owner_id']==u['id'] and u['role']=='dept'
    out=dict(**j,label=JOB_STATUS[j['status']],version=s['version'],standard_id=s['id'],owner=person(c,j['owner_id']),
             mine=mine,org=u['org'],hired=hired_count(c,jid),next=ROLE.get(owner,''),
             assigned=[x['name'] for x in assigned_specialists(c,jid)],
             todo=owner==u['role'] and (owner!='dept' or mine))
    out.update(priority=s['priority'])
    if s['return_note']:
        out['label']='待修改标准'
        if mine and out['todo']:
            out['revision_note']=mask(s['return_note'])[:180]
    if detail:
        out['standards']=[standard(c,x) for x in rows(c,'SELECT * FROM standard WHERE job_id=? ORDER BY version DESC',jid)]
        out['exchanges']=rows(c,"""SELECT e.*,a.name,s.version FROM exchange e JOIN account a ON a.id=e.actor_id
           JOIN standard s ON s.id=e.standard_id WHERE e.job_id=? ORDER BY e.created_at""",jid)
        out['eligible']=eligible(c,u['org_id'],'specialist') if u['role']=='manager' else []
        out['work']=[dict(label=ROUND_STATUS[w['status']],n=w['n']) for w in active_work(c,jid)] if mine else []
        out['history']=history(c,jid)
    return out


def history(c,jid,aid=None):
    return rows(c,"""SELECT e.*,s.version,rs.version file_version FROM audit e
       LEFT JOIN review_round r ON r.id=e.round_id LEFT JOIN resume rs ON rs.id=
         CASE WHEN e.action='核对后追加版本' THEN e.target_ref ELSE r.resume_id END
       LEFT JOIN standard s ON s.id=coalesce(r.standard_id,e.target_ref)
       WHERE e.job_id=? AND e.application_id IS ? ORDER BY at DESC""",jid,aid)


def file_view(c,uid):
    f=get(c,'resume',uid)
    from .duplicates import available
    if not available(f):
        return dict(version=f['version'],uploaded_at=f['uploaded_at'],author=person(c,f['uploaded_by']),
                    id=uid,source='',file_name='原件已失效',has_text=False,unavailable=True)
    return {k:f[k] for k in ('version','source','uploaded_at','file_name','has_text','id')} | {'author':person(c,f['uploaded_by'])}


def round_view(c,u,r):
    decisions=rows(c,"""SELECT d.*,a.name FROM decision d JOIN account a ON a.id=d.actor_id
        WHERE d.round_id=? ORDER BY d.rowid""",r['id'])
    cutoff=None
    if u['role']=='selector':
        last=max(i for i,d in enumerate(decisions) if d['delivered'])
        decisions=decisions[:last+1]+[d for d in decisions[last+1:] if d['stage']=='dept']
        if decisions[-1]['action']=='return':
            cutoff=decisions[-1]['created_at']
    for d in decisions:
        if (d['stage'],d['action']) in reasons.ACTIONS:
            d['reason_labels']=reasons.labels(c,d['id'])
        d['snapshot']=json.loads(d['snapshot'])
        if u['role']=='selector':
            d['snapshot']['corrections']=[]
            if d['snapshot'].get('analysis'):
                d['snapshot']['analysis']['pending_corrections']=[]
    m=materials(c,r)
    if u['role']=='selector':
        r=dict(r,dispute='')
        snap=decisions[last]['snapshot']
        m={k:snap[k] for k in m}
    return dict(**r,**m,decisions=decisions,file=file_view(c,r['resume_id']),standard=standard(c,get(c,'standard',r['standard_id'])),
                label=ROUND_STATUS[r['status']],cutoff=cutoff)


def _summary(u,j,a,r,m,updated,outcome,assigned,owners,clock):
    """详情与工作台共用状态、权限、超时和显示分的计算。"""
    kind=outcome['kind'] if outcome else None
    status=r['status']
    current=bool(r['is_current'])
    owner=ROUND_OWNER.get(status) if current else None
    paused=j['status']!='recruiting' and status in ('pending_specialist','pending_manager','need_supplement')
    if current and (status=='pending_arrange' or (status=='tracking' and kind=='arranged')):
        owner='selector'
    assist=current and r['assistance'] and status=='pending_arrange' and u['role']=='specialist'
    ana=m['analysis']
    result=dict(**a,job=j['title'],job_status=j['status'],label=ROUND_STATUS[status],status=status,updated=updated,
       entered=r['entered'],round_id=r['id'],standard_id=r['standard_id'],version=r['version'],
       file_version=r['file_version'],next=ROLE.get(owner,''),paused=paused,
       todo=bool(owner==u['role'] and not paused or assist),assist=bool(assist),assigned=assigned,
       score=ana and ana['adopted_score'],analysis_status='人工核验' if m['manual'] else
       ({'failed':'分析失败','running':'分析中','success':'已分析','expired':'已失效'}[ana['status']] if ana else '未分析'),
       gaps=bool(m['manual'] and m['manual']['unknowns'] or ana and ana['gaps']),
       result=OUTCOME_KIND.get(kind,'—'),kind=kind,current=current,active=j['active_standard_id'])
    thresholds,at=clock
    result.update(waiting.timing(r,thresholds,at),time_source=r['time_source'],
                  handlers=list(owners(owner)),priority=r['priority'])
    if current and r['assistance'] and status=='pending_arrange':
        result['handlers']+=owners('specialist')
    result['in_progress']=bool(current and owner and j['status']!='closed')
    result['overdue']=result['overdue'] and result['in_progress'] and not paused
    # 仅投影当前办理身份在详情已有的线索，选人者不接收改分或争议信息。
    if u['role']=='manager' and status=='pending_manager' and result['todo']:
        result['needs_score_review']=bool(ana and (ana.get('pending_review') or ana.get('pending_corrections')))
        result['disputed']=bool(r['dispute'])
    if u['role']=='selector' and result['todo'] and status=='pending_dept' and not m['manual'] and ana:
        # 只按已送达快照中的判断计数，不读取其他轮次或在列表中传输原文。
        findings=[x['finding'] for x in ana.get('evidence',())]
        if findings:
            result['findings']={k:findings.count(k) for k in ('met','unmet','unknown')}
    if u['role']=='selector' and result['todo'] and status in ('pending_arrange','tracking'):
        result['assistance_requested']=bool(r['assistance'])
        result['interview_at']=outcome['occurred_at'] if kind=='arranged' else None
    if result['todo'] and status=='pending_arrange' and r['slot']:
        result['available_slot']=mask(r['slot'])[:100]
    return result


def app_view(c,u,j,a,rr,detail=False,clock=None):
    r=rr[0]
    out=rows(c,"""SELECT o.*,a.name FROM outcome o JOIN account a ON a.id=o.actor_id
                  WHERE o.application_id=? AND o.round_id=?
                  ORDER BY occurred_at DESC, recorded_at DESC, o.rowid DESC""",a['id'],r['id'])
    for x in out:
        if detail and x['kind']=='failed':
            x['reason_labels']=reasons.labels(c,x['id'])
        x.update(label=OUTCOME_KIND[x['kind']],detail=json.loads(x['detail']))
    outcome=next((x for x in out if x['kind']!='arranged'),out[0] if out else None)
    kind=outcome['kind'] if outcome else None
    views=[round_view(c,u,x) for x in rr] if detail else []
    m=views[0] if detail else (round_view(c,u,r) if u['role']=='selector' else materials(c,r))
    updated=one(c,'SELECT max(at) t FROM audit WHERE round_id=?',(r['id'],))['t']
    standard_row=get(c,'standard',r['standard_id'])
    summary_round=dict(r,is_current=current_round(c,a['id'])['id']==r['id'],version=standard_row['version'],
                       priority=standard_row['priority'],file_version=get(c,'resume',r['resume_id'])['version'])
    result=_summary(u,j,a,summary_round,m,updated,outcome,[x['name'] for x in assigned_specialists(c,j['id'])],
                    lambda role: waiting.owners(c,j,role),clock or (waiting.limits(c),waiting.now()))
    if detail:
        opts=OUTCOME_TRANSITIONS[kind]-{'arranged'} if r['status'] in ('tracking','pending_arrange') else set()
        opts=opts.intersection({'passed','failed'} if u['role']=='selector' else {'offered','declined','accepted','withdrew','expected','onboarded','no_show'})
        cuts={x['id']:x['cutoff'] for x in views}
        events=[x for x in history(c,j['id'],a['id']) if x['round_id'] in cuts and
                (not cuts[x['round_id']] or x['at']<=cuts[x['round_id']] or
                 (x['role']==ROLE['selector'] and x['action']=='要求补充'))]
        if u['role']=='selector':
            events=[x for x in events if '修正' not in x['action']]
        allowed={x['resume_id'] for x in rr}
        if u['role']!='specialist':
            events=[x for x in events if not x['action'].startswith('核对后') or x['target_ref'] in allowed]
        files=[file_view(c,x['id']) for x in rows(c,'SELECT id FROM resume WHERE application_id=? ORDER BY version DESC',a['id'])
               if x['id'] in allowed or u['role']=='specialist']
        result.update(history=events,rounds=views,files=files,outcomes=out,options={k:v for k,v in OUTCOME_KIND.items() if k in opts})
    return result


def board(c,u,org=None,jid=None):
    jobs,apps=[],[]
    clock=(waiting.limits(c),waiting.now())
    if not org or org==u['org_id']:
        from .common import job_access
        for j in rows(c,'SELECT * FROM job WHERE org_id=? ORDER BY entered DESC',u['org_id']):
            if (jid and j['id']!=jid) or not job_access(c,u,j):
                continue
            job=job_view(c,u,j)
            jobs.append(job)
            group=[]
            if u['role'] in ('specialist','manager','selector'):
                # 缓存仅在当前请求、当前岗位内复用，权限变更后下次请求重新计算。
                owners=cache(lambda role: waiting.owners(c,j,role))
                for a,r,m,updated,outcome in board_data.summaries(c,u,j['id']):
                    group.append(_summary(u,j,a,r,m,updated,outcome,job['assigned'],owners,clock))
                apps.extend(group)
            board_data.attach_reminders(c,j['id'],[job,*group],manager=u['role']=='manager')
    apps.sort(key=lambda a:(not a['overdue'],a['wait_days'] is None,-(a['wait_days'] or 0),a['id']))
    return dict(jobs=jobs,applications=apps,server_time=ts(),timezone=settings.timezone,limit=settings.upload_max_bytes,
                total=sum(x['todo'] for x in jobs+apps))
