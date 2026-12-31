"""事务内共用检查和记录。表名和字段名仅由服务端指定。"""
import json
from datetime import datetime, UTC
from .common import new_id, ROLE, require_role, require_job_access, get_job, current_round
from .db import all_, one
from .errors import bad_request, conflict, forbidden, not_found
from .security import ts


def insert(c, table, **values):
    values.setdefault('id', new_id(table))
    c.execute(f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",tuple(values.values()))
    return values['id']


def rows(c, q, *args):
    return [dict(x) for x in all_(c,q,args)]


def get(c, table, uid):
    x=one(c,f"SELECT * FROM {table} WHERE id=?",(uid,))
    if not x:
        raise not_found()
    return dict(x)


def update(c, table, uid, **values):
    c.execute(f"UPDATE {table} SET "+','.join(k+'=?' for k in values)+' WHERE id=?',(*values.values(), uid))


def check(ok, msg='内容或当前环节已变化，请刷新后核对'):
    if not ok:
        raise conflict(msg)


def need(ok, msg, key=''):
    if not ok:
        raise bad_request(msg,{key:msg} if key else {})


def field(d,k,label,required=True):
    v=d.get(k,'')
    need(isinstance(v,str) and (not required or v.strip()),'请填写'+label,k)
    return v.strip()


def instant(v):
    try:
        dt=datetime.fromisoformat(v)
        if dt.tzinfo:
            return ts(dt.astimezone(UTC).replace(tzinfo=None))
    except (ValueError,TypeError):
        pass
    raise bad_request('请填写带时区的有效时间')


def log(c,u,j,action,before,after,r=None,ref=None):
    insert(c,'audit',job_id=j,application_id=r and r['application_id'],actor_id=u['id'],
           actor_name=u['name'],role=ROLE.get(u['role'],u['role']),target_type='评审' if r else '岗位',
           target_ref=ref or (r['id'] if r else j),round_id=r and r['id'],action=action,
           before_ref=before,after_ref=after,at=ts())


def access(c,u,jid):
    j=dict(get_job(c,jid))
    require_job_access(c,u,j,('dept','specialist','manager','selector'))
    return j


def round_visibility(u):
    """列表和详情共用的可见轮次条件。仅返回固定 SQL，r 为 review_round 别名。"""
    if u['role']=='specialist':
        return '1'
    if u['role']=='selector':
        return 'EXISTS (SELECT 1 FROM decision d WHERE d.round_id=r.id AND d.delivered=1)'
    if u['role']=='manager':
        return """EXISTS (SELECT 1 FROM decision d WHERE d.round_id=r.id
                  AND d.stage='specialist' AND d.action='approve')"""
    return '0'


def visible(c,u,r):
    return bool(one(c,f"SELECT 1 FROM review_round r WHERE r.id=? AND {round_visibility(u)}",(r['id'],)))


def candidate(c,u,aid):
    a=get(c,'application',aid)
    j=access(c,u,a['job_id'])
    rr=rows(c,f"""SELECT r.* FROM review_round r WHERE r.application_id=? AND {round_visibility(u)}
                  ORDER BY r.round_no DESC""",aid)
    if not rr:
        raise not_found()
    return j,a,rr


def person(c,uid):
    return get(c,'account',uid)['name'] if uid else None


def bump(c,a):
    update(c,'application',a['id'],rev=a['rev']+1)
    return {'id':a['id'],'rev':a['rev']+1}
