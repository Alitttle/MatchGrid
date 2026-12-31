"""应聘阶段计时。业务时区按日期计算，不使用客户端时钟。"""
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import json

from .config import settings
from .security import now, ts
from .common import ROUND_STATUS
from .domain import rows, one, need, insert, require_role

STAGES={k:v for k,v in ROUND_STATUS.items() if k not in ('finished','stopped')}


def limits(c):
    row=one(c,"SELECT value FROM app_setting WHERE key='stage_days'")
    return dict.fromkeys(STAGES,2) | (json.loads(row[0]) if row else {})


def save(c,u,d):
    require_role(u,'admin')
    need(set(d)==set(STAGES) and all(type(x) is int and x>0 for x in d.values()),'每个阶段须填写正整数天数')
    before=json.dumps(limits(c))
    after=json.dumps(d)
    c.execute("INSERT OR REPLACE INTO app_setting VALUES('stage_days',?,?,?)",(after,u['id'],ts()))
    insert(c,'audit',actor_id=u['id'],actor_name=u['name'],role='管理员',action='更新应聘超时天数',
           target_type='配置',target_ref='stage_days',before_ref=before,after_ref=after,at=ts())
    return d


def calendar_days(stamp,at=None):
    if not stamp:
        return None
    try:
        start=datetime.fromisoformat(stamp)
        zone=timezone(timedelta(hours=8)) if settings.timezone=='Asia/Shanghai' else ZoneInfo(settings.timezone)
        def local(dt):
            return dt.replace(tzinfo=UTC).astimezone(zone).date()
        days=(local(at or now())-local(start)).days
        return days if days>=0 else None
    except (ValueError,OverflowError):
        return None


def timing(r,thresholds,at=None):
    days=calendar_days(r['entered'],at)
    limit=thresholds.get(r['status'])
    return dict(wait_days=days,limit_days=limit,overdue=bool(limit and days is not None and days>=limit))


def backfill(c):
    # 旧版迁移将 created_at 复制给 entered。只接受能证明当前轮次进入状态的日志。
    for r in rows(c,"SELECT * FROM review_round WHERE entered IS NULL OR entered=created_at"):
        events=rows(c,"""SELECT action,at,before_ref,after_ref,target_ref FROM audit
            WHERE round_id=? AND result='ok' ORDER BY at DESC,rowid DESC""",r['id'])
        stamp=None
        for e in events:
            if stamp and e['at']!=stamp:
                break
            if e['after_ref'] in ROUND_STATUS.values() or e['after_ref']=='待安排面试':
                if e['before_ref']==e['after_ref']:
                    continue
                if stamp or (e['after_ref']!=ROUND_STATUS[r['status']] and not
                             (r['status']=='pending_arrange' and e['after_ref']=='待安排面试')):
                    stamp=None
                    break
                stamp=e['at']
                continue
            if r['status']=='pending_specialist' and e['target_ref']==r['resume_id'] and e['action'].startswith('核对后'):
                if stamp:
                    stamp=None
                    break
                stamp=e['at']
        if calendar_days(stamp) is None or stamp<r['created_at']:
            stamp=None
        c.execute('UPDATE review_round SET entered=?,time_source=? WHERE id=?',
                  (stamp,'audit' if stamp else 'unknown',r['id']))


def owners(c,j,role):
    if role not in ('manager','specialist','selector'):
        return []
    scope={'manager':'1=1','specialist':'EXISTS(SELECT 1 FROM assignment x WHERE x.job_id=:job AND x.account_id=a.id AND x.active=1)',
           'selector':'EXISTS(SELECT 1 FROM selector_access x WHERE x.job_id=:job AND x.account_id=a.id)'}[role]
    sql="""SELECT a.name FROM account a JOIN grant_role g ON a.id=g.account_id
           WHERE a.org_id=:org AND g.org_id=a.org_id AND g.role=:role AND a.enabled=1
           AND (g.valid_to IS NULL OR g.valid_to>:now) AND """+scope+" ORDER BY a.name"
    return [x[0] for x in c.execute(sql,dict(job=j['id'],org=j['org_id'],role=role,now=ts()))]
