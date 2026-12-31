"""仅供主机维护，正式原件默认不过期。逻辑删除关闭访问，保留归档原件及审计。"""
import argparse
from contextlib import closing
from .config import settings
from .domain import get, update, insert, rows, ts, instant, check
from .db import connect, tx
from .storage import discard_stage, finish_upload


def retire(c,uid,expires_at=None):
    f=get(c,'resume',uid)
    if f['deleted_at']:
        return
    if expires_at:
        check(not f['expires_at'] or f['expires_at']>ts(),'已经到期的版本不能重新启用')
        update(c,'resume',uid,expires_at=instant(expires_at))
    else:
        update(c,'resume',uid,deleted_at=ts(),match_phone=None,match_email=None)
    insert(c,'audit',action='设置原件到期时间' if expires_at else '逻辑删除原件',actor_id='host-maintenance',actor_name='主机维护',
           role='运维',target_type='原件',target_ref=uid,at=ts(),after_ref=expires_at)


def cleanup():
    with closing(connect(settings.db_path)) as c,tx(c):
        cleaned=c.execute("""UPDATE resume SET match_phone=NULL,match_email=NULL
           WHERE (deleted_at IS NOT NULL OR expires_at<=?) AND (match_phone IS NOT NULL OR match_email IS NOT NULL)""",
           (ts(),)).rowcount
        for t in rows(c,"SELECT id FROM upload WHERE status='pending' AND expires_at<=?",ts()):
            finish_upload(c,t,'expired')
        old=rows(c,"SELECT id,storage_key FROM upload WHERE status IN ('expired','cancelled') AND storage_key!=''")
        failed=0
        for t in old:
            if discard_stage(t['storage_key']):
                update(c,'upload',t['id'],storage_key='',matches=None,phone=None,email=None,name=None,source=None,file_name=None,sha256=None)
            else:
                failed+=1
    return dict(indices_cleared=cleaned,stage_failures=failed)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--retire',metavar='RESUME_ID')
    group.add_argument('--expire',nargs=2,metavar=('RESUME_ID','ISO_TIME'))
    args=parser.parse_args()
    if args.retire or args.expire:
        with closing(connect(settings.db_path)) as c,tx(c):
            retire(c,*(args.expire or [args.retire]))
    result=cleanup()
    print(result)
    if result['stage_failures']:
        raise SystemExit(1)
