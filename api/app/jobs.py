"""岗位标准提交、经理审核分配与旧版确认兼容。"""
import math
from .domain import *
from .common import create_standard, validate_criteria, criteria_of, JOB_STATUS, hired_count


def eligible(c,org,role):
    return rows(c,"""SELECT a.id,a.name FROM account a JOIN grant_role g ON a.id=g.account_id
        WHERE a.enabled=1 AND a.org_id=? AND g.org_id=a.org_id AND role=?
        AND (valid_to IS NULL OR valid_to>?) ORDER BY a.name""",org,role,ts())


def active_work(c,jid):
    return rows(c,"""SELECT r.status,count(*) n FROM review_round r JOIN application a ON a.id=r.application_id
        WHERE a.job_id=? AND r.status NOT IN ('stopped','finished')
        AND r.round_no=(SELECT max(round_no) FROM review_round WHERE application_id=a.id) GROUP BY r.status""",jid)


def latest(c,jid):
    return dict(one(c,'SELECT * FROM standard WHERE job_id=? ORDER BY version DESC LIMIT 1',(jid,)))


def form(c,j,d,submit,initial):
    title=field(d,'title','岗位名称',submit)
    n=d.get('headcount')
    need((n in (None,'') and not submit) or (type(n)==int and 0<n<=2147483647),'招聘人数须为正整数','headcount')
    jd=field(d,'jd','岗位职责',submit)
    items=d.get('criteria',[])
    need(isinstance(items,list) and all(isinstance(x,dict) and isinstance(x.get('label'),str)
        and type(x.get('group_no',1))==int and x.get('group_no',1)>0 for x in items),'请核对条件分组','criteria')
    items=validate_criteria(items) if items else []
    if submit:
        need(items and all(x['weight'] is not None for x in items) and sum(x['weight'] for x in items)>0,
             '请补齐必备条件及权重','criteria')
    from .privacy import validate_rules
    validate_rules(c,items)
    groups={}
    for x in items:
        need(x['weight'] is None or math.isfinite(x['weight']),'权重无效','criteria')
        pair=(x['logic'],x['kind'])
        need(groups.setdefault(x['group_no'],pair)==pair,'同一组条件请使用相同类别和组合关系','criteria')
    if not initial:
        if j['status']!='draft' and (j['active_standard_id'] or not latest(c,j['id'])['return_note']):
            need(title==j['title'] and n==j['headcount'],'标准变更仅允许修改职责和条件')
        c.execute("UPDATE standard SET status='superseded' WHERE job_id=? AND status='pending'",(j['id'],))
    update(c,'job',j['id'],title=title,headcount=n or None,jd=jd)
    return create_standard(c,j['id'],jd,items)['id']


def job_command(c,u,j,action,d):
    role=u['role']
    if not j:
        require_role(u,'dept')
        jid=insert(c,'job',owner_id=u['id'],org_id=u['org_id'],title='',created_at=ts(),entered=ts(),status='draft')
        j=get(c,'job',jid)
        # 选人授权在建岗时固化为岗位 ACL，后续仍逐次检查账号及同部门授权。
        for x in eligible(c,j['org_id'],'selector'):
            c.execute('INSERT INTO selector_access VALUES(?,?)',(jid,x['id']))
        st=None
    else:
        st=latest(c,j['id'])
    jid=j['id']
    old=j['status']
    check(old!='closed','岗位已结束，仅供查阅')
    check(d.get('rev')==j['rev'])
    ref=st and st['id']
    if action in ('save','submit','change','close','reply') or (action=='confirm' and role=='dept'):
        require_role(u,'dept')
        if j['owner_id']!=u['id']:
            raise forbidden('仅需求提出人可办理')
    elif action in ('assign','send_back'):
        require_role(u,'manager')
    else:
        require_role(u,'specialist')
    if action in ('save','submit','change'):
        changing=action=='change'
        check(old in ('clarifying','pending_dept','pending_spec','recruiting') if changing else old=='draft')
        ref=form(c,j,d,action!='save',not st)
        if st and not changing:
            # 草稿保存不产生新业务批次，提交前始终使用 V1。
            c.execute('DELETE FROM criterion WHERE standard_id=?',(st['id'],))
            update(c,'standard',st['id'],jd=d['jd'].strip() if 'jd' in d else '',status='pending')
            c.execute('UPDATE criterion SET standard_id=? WHERE standard_id=?',(st['id'],ref))
            c.execute('DELETE FROM standard WHERE id=?',(ref,))
            ref=st['id']
        priority=d.get('priority',bool(st['priority']) if st and st['priority'] is not None else True)
        need(type(priority) is bool,'请选择岗位类型','priority')
        update(c,'standard',ref,priority=int(priority),dept_confirmed_by=u['id'] if action!='save' else None,
               dept_confirmed_at=ts() if action!='save' else None)
        status,label={'save':('draft','保存草稿'),'submit':('pending_assign','提交需求'),'change':('pending_assign','提交新版标准')}[action]
    elif action=='send_back':
        check(old=='pending_assign' and d.get('standard_id')==ref)
        note=field(d,'content','退回原因')
        update(c,'standard',ref,return_note=note)
        insert(c,'exchange',job_id=jid,standard_id=ref,actor_id=u['id'],action='return',content=note,created_at=ts())
        status,label='pending_dept','退回修改标准'
    elif action=='assign':
        check(old=='pending_assign' and d.get('standard_id')==ref)
        items=criteria_of(c,ref)
        from .privacy import validate_rules
        validate_rules(c,items)
        need(items and all(x['weight'] is not None for x in items) and sum(x['weight'] for x in items)>0,
             '请退回补齐条件和权重','criteria')
        ids=d.get('ids')
        valid={x['id'] for x in eligible(c,j['org_id'],'specialist')}
        need(isinstance(ids,list) and ids and all(isinstance(i,str) and i in valid for i in ids),'请选择有效的招聘专员','ids')
        c.execute('UPDATE assignment SET active=0 WHERE job_id=? AND active=1',(jid,))
        for i in set(ids):
            insert(c,'assignment',job_id=jid,account_id=i,assigned_by=u['id'],created_at=ts())
        c.execute("UPDATE standard SET status='superseded' WHERE job_id=? AND status='active'",(jid,))
        update(c,'standard',ref,status='active',manager_id=u['id'],approved_at=ts())
        update(c,'job',jid,active_standard_id=ref)
        status,label='recruiting','审核通过并分配 · '+'、'.join(person(c,i) for i in dict.fromkeys(ids))
    elif action=='close':
        check(old=='recruiting')
        check(not active_work(c,jid),'仍有在途事项，处理完成后再结束招聘')
        check(hired_count(c,jid)>=j['headcount'],'尚未招满，不能关岗')
        need(d.get('confirmed') is True,'请明确确认结束招聘')
        update(c,'job',jid,closed_at=ts())
        status,label='closed','结束招聘'
    else:
        # Only pre-upgrade clarifications may finish the old confirmation sequence.
        check(st['priority'] is None and not st['return_note'] and old!='pending_assign')
        check(d.get('standard_id')==ref and st['status']=='pending')
        if action in ('ask','reply','request_confirm','return'):
            before,status,label={
              'ask':('clarifying','pending_dept','专员追问'),
              'reply':('pending_dept','clarifying','部门回复'),
              'request_confirm':('clarifying','pending_dept','请求确认'),
              'return':('pending_spec','clarifying','退回标准')}[action]
            check(old==before)
            if action=='return':
                update(c,'standard',ref,dept_confirmed_at=None,dept_confirmed_by=None)
            content=field(d,'content',label,action!='request_confirm')
        elif action=='confirm':
            check(old==('pending_dept' if role=='dept' else 'pending_spec'),'请按部门、专员顺序确认当前标准')
            items=criteria_of(c,ref)
            from .privacy import validate_rules
            validate_rules(c,items)
            need(any(x['kind']=='required' for x in items) and all(x['weight'] is not None for x in items)
                 and sum(x['weight'] for x in items)>0,'请先修订标准，补齐必备条件及权重','criteria')
            if role=='dept':
                check(old=='pending_dept')
                update(c,'standard',ref,dept_confirmed_by=u['id'],dept_confirmed_at=ts())
                status,label='pending_spec','部门确认'
            else:
                check(old=='pending_spec' and st['dept_confirmed_at'])
                c.execute("UPDATE standard SET status='superseded' WHERE job_id=? AND status='active'",(jid,))
                update(c,'standard',ref,status='active',spec_confirmed_by=u['id'],spec_confirmed_at=ts())
                update(c,'job',jid,active_standard_id=ref)
                status,label='recruiting','专员确认生效'
            content=label
        else:
            raise not_found()
        insert(c,'exchange',job_id=jid,standard_id=ref,actor_id=u['id'],action=action,content=content or label,created_at=ts())
    update(c,'job',jid,rev=j['rev']+1,status=status,entered=ts())
    log(c,u,jid,label,JOB_STATUS[old],JOB_STATUS[status],ref=ref)
    return {'id':jid,'rev':j['rev']+1,'status':status,'standard_id':ref}
