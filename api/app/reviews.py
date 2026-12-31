"""核验、送达、安排与结果命令。"""
from datetime import date
from .domain import *
from .common import (latest_analysis, latest_manual, analysis_out, manual_out, ROUND_STATUS,
                     OUTCOME_KIND, OUTCOME_TRANSITIONS, TERMINAL_OUTCOMES, effective_outcome)
from .storage import start_round, original
from .config import settings
from . import reasons


def materials(c,r):
    ana=latest_analysis(c,r['id'])
    man=latest_manual(c,r['id'])
    corr=rows(c,"SELECT * FROM correction WHERE analysis_id=?",ana['id']) if ana else []
    for x in corr:
        x.update(author=person(c,x['author_id']),reviewer=person(c,x['reviewer_id']))
    out=analysis_out(c,ana)
    if out:
        out['groups']=json.loads(ana['rule'] or '{}').get('groups',{})
    return dict(analysis=out,manual=(manual_out(man) | {'author':person(c,man['author_id'])}) if man else None,corrections=corr,
                attempts=rows(c,'SELECT attempt,status,reason,started_at,finished_at FROM analysis WHERE round_id=? ORDER BY attempt',r['id']))


def result(c,u,a,r,d,action):
    prev=effective_outcome(c,a['id'])
    kind='arranged' if action=='arrange' else field(d,'kind','实际结果')
    require_role(u,'selector' if kind in ('passed','failed') else 'specialist')
    if action=='arrange':
        check(r['assistance'],'请在部门请求协助后再登记面试安排')
    check(r['status'] in ('pending_arrange','tracking') and (action=='arrange' or kind!='arranged')
          and kind in OUTCOME_TRANSITIONS[prev['kind'] if prev else None],'当前环节不允许登记此结果')
    at=instant(d.get('at'))
    detail={'note':field(d,'note','说明',False)}
    if kind!='arranged':
        need(at<=ts(),'实际发生时间不能晚于当前时间','at')
        if prev and (prev['kind']!='arranged' or kind!='withdrew'):
            check(at>prev['occurred_at'],'发生时间重复或早于上一事件，请人工核对')
        if kind=='expected':
            try:
                detail['date']=date.fromisoformat(d.get('date')).isoformat()
            except (TypeError,ValueError):
                raise bad_request('请填写预计入职日期',{'date':'请选择日期'})
        if kind=='onboarded':
            detail['proof']=field(d,'proof','到岗核实依据')
    event=insert(c,'outcome',application_id=a['id'],round_id=r['id'],actor_id=u['id'],kind=kind,
           occurred_at=at,recorded_at=ts(),detail=json.dumps(detail),previous_id=prev and prev['id'])
    update(c,'review_round',r['id'],assistance=0)
    return ('finished' if kind in TERMINAL_OUTCOMES else 'tracking'),OUTCOME_KIND[kind],reasons.record(c,r,event,u['role'],kind,d)


def command(c,u,j,a,r,action,d):
    role=u['role']
    check(j['status']!='closed' and d.get('rev')==a['rev'] and d.get('round_id')==r['id']
          and current_round(c,a['id'])['id']==r['id'])
    reason_ref=None
    old=status=r['status']
    rid=r['id']
    if action=='reevaluate':
        require_role(u,'specialist')
        check(j['status']=='recruiting' and old=='stopped' and r['standard_id']!=j['active_standard_id']
              and d.get('standard_id')==j['active_standard_id'],'需已生效的新标准及未推进记录')
        f=one(c,"""SELECT id FROM resume WHERE application_id=? AND deleted_at IS NULL
            AND (expires_at IS NULL OR expires_at>?) ORDER BY version DESC""",(a['id'],ts()))
        check(f,'没有可用原件，请上传有效简历')
        r=start_round(c,a,j['active_standard_id'],f['id'])
        log(c,u,j['id'],'按新标准重评',ROUND_STATUS[old],'待专员核验',r)
        return dict(**bump(c,a),round_id=r['id'])
    if action in ('arrange','outcome'):
        status,label,reason_ref=result(c,u,a,r,d,action)
    elif action=='assist':
        require_role(u,'selector')
        check(old=='pending_arrange' and not r['assistance'])
        update(c,'review_round',rid,assistance=1)
        label='请求专员协调面试'
    elif action=='hold':
        require_role(u,'specialist')
        check(j['status']=='recruiting' and old=='pending_specialist')
        decision(c,u,r,role,'hold',field(d,'opinion','待补内容'),{})
        status,label='need_supplement','专员待补材料'
    elif action=='decide' and role=='selector':
        check(old=='pending_dept')
        choice=d.get('choice')
        need(choice in ('approve','return','reject'),'请选择处理结果')
        opinion=field(d,'opinion','补充问题',choice=='return')
        status,label={'approve':('pending_arrange','选择面试'),'return':('need_supplement','要求补充'),'reject':('stopped','不选择')}[choice]
        if choice=='approve':
            update(c,'review_round',rid,slot=field(d,'slot','可面试时段',False))
        event=decision(c,u,r,'dept',choice,opinion,{})
        reason_ref=reasons.record(c,r,event,'dept',choice,d)
    else:
        check(j['status']=='recruiting','标准确认期间暂停分析和选送')
        m=materials(c,r)
        ana=m['analysis']
        corr=next((x for x in m['corrections'] if x['status']=='pending'),None)
        if action in ('manual','correct','analyze','supplement'):
            require_role(u,'specialist')
            check(old==('need_supplement' if action=='supplement' else 'pending_specialist'))
        if action=='manual':
            check(ana and ana['status']=='failed' and not m['manual'],'请先发起分析，失败后再转人工')
            original(c,u,r['resume_id'])
            insert(c,'manual',round_id=rid,analysis_id=ana['id'],author_id=u['id'],created_at=ts(),
                facts=field(d,'facts','原件位置和事实'),items=json.dumps(field(d,'items','核验判断')),
                gaps=field(d,'gaps','差距'),unknowns=field(d,'unknowns','待核实项'),opinion=field(d,'reason','推荐理由'))
            label='人工核验'
        elif action=='analyze':
            from .duplicates import available
            check(available(get(c,'resume',r['resume_id'])),'原件已失效，请上传有效简历')
            check(not m['manual'] and (not ana or ana['status']=='failed'))
            from .worker import schedule
            attempt=schedule(c,r)
            label='发起分析'
        elif action=='correct':
            check(ana and ana['raw_score'] is not None and not corr,'当前没有可修正的分数')
            score=d.get('score')
            need(type(score) in (int,float) and 0<=score<=100,'请核对建议分','score')
            insert(c,'correction',analysis_id=ana['id'],proposed=score,reason=field(d,'reason','修正理由'),
                   status='pending',author_id=u['id'],created_at=ts())
            label='提出分数修正'
        elif action=='resolve':
            require_role(u,'manager')
            check(old=='pending_manager' and corr and corr['id']==d.get('correction_id'))
            if corr['author_id']==u['id']:
                raise forbidden('申请人不能自行复核')
            need(d.get('choice') in ('adopted','rejected'),'请选择复核结论')
            update(c,'correction',corr['id'],status=d['choice'],reviewer_id=u['id'],reviewed_at=ts(),
                   review_opinion=field(d,'opinion','复核理由'))
            label='采纳修正' if d['choice']=='adopted' else '拒绝修正'
        elif action=='supplement':
            opinion=field(d,'opinion','补充说明')
            own=one(c,"SELECT action FROM decision WHERE round_id=? ORDER BY rowid DESC LIMIT 1",(rid,))['action']=='hold'
            decision(c,u,r,'specialist','supplement' if own else 'approve',opinion,dict(**m,supplement=True))
            status,label=('pending_specialist','补充后重新核验') if own else ('pending_manager','补充并重新送审')
        elif action=='decide':
            require_role(u,'specialist','manager')
            choice=d.get('choice')
            need(choice in ('approve','return','reject'),'请选择处理结果')
            opinion=field(d,'opinion','核验意见')
            if role=='specialist':
                check(old=='pending_specialist' and choice!='return')
                if choice=='approve':
                    need(m['manual'] or (ana and ana['status']=='success'),'请先完成分析或人工核验')
                    m.update(reason=field(d,'reason','推荐理由'),gap=field(d,'gaps','差距',bool(ana['gaps'] or (m['manual'] and m['manual']['gaps']))))
                    dispute=field(d,'dispute','争议说明',False)
                    if d.get('disputed'):
                        need(dispute,'请填写争议说明','dispute')
                    priority=get(c,'standard',r['standard_id'])['priority']
                    direct=priority==0 and not corr and not dispute
                    update(c,'review_round',rid,dispute=dispute,direct=int(direct))
                    status,label=('pending_dept','专员直推用人部门') if direct else ('pending_manager','选送招聘经理')
                else:
                    check(not ana or ana['status']!='running')
                    if corr:
                        update(c,'correction',corr['id'],status='expired')
                    status,label='stopped','不选送'
            else:
                check(old=='pending_manager')
                check(not corr,'请先复核分数修正')
                status,label={'approve':('pending_dept','选送用人部门'),'return':('need_supplement','退回补充'),'reject':('stopped','不同意')}[choice]
            if choice=='approve':
                original(c,u,r['resume_id'])
            if status=='pending_dept':
                update(c,'review_round',rid,first_delivered_at=r['first_delivered_at'] or ts(),delivered_at=ts(),direct=int(role=='specialist'))
            event=decision(c,u,r,role,choice,opinion,m,delivered=status=='pending_dept')
            reason_ref=reasons.record(c,r,event,role,choice,d)
        else:
            raise not_found()
    update(c,'review_round',rid,status=status,entered=ts() if old!=status else r['entered'],
           time_source='state' if old!=status else r['time_source'])
    log(c,u,j['id'],label,ROUND_STATUS[old],ROUND_STATUS[status],r,ref=reason_ref)
    response=dict(**bump(c,a),round_id=rid,status=status)
    if action=='analyze':
        response['attempt']=attempt
    return response


def decision(c,u,r,stage,choice,opinion,snapshot,delivered=False):
    return insert(c,'decision',round_id=r['id'],actor_id=u['id'],stage=stage,action=choice,opinion=opinion,delivered=int(delivered),
           snapshot=json.dumps(dict(**snapshot,resume_id=r['resume_id'],standard_id=r['standard_id'])),created_at=ts())
