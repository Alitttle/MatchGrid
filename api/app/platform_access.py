"""部署人员显式授予或撤销超管权限。不创建账号，不设置默认口令。"""
import argparse
from contextlib import closing
from .config import settings
from .db import connect,tx,one,init_db
from .platform_api import audit


def change(username,grant):
    if not settings.db_path.is_file():
        raise SystemExit('数据库不存在，请核对 XH_DATA_DIR 或 XH_CONFIG')
    init_db(settings.db_path)
    with closing(connect(settings.db_path)) as c,tx(c):
        account=one(c,'SELECT * FROM account WHERE username=?',(username,))
        if not account:
            raise SystemExit('账号不存在')
        uid=account['id']
        if grant:
            if not one(c,"SELECT 1 FROM grant_role WHERE account_id=? AND role='admin'",(uid,)):
                raise SystemExit('请指定已获得管理角色的账号')
            c.execute('INSERT OR IGNORE INTO platform_admin VALUES(?)',(uid,))
        else:
            c.execute('DELETE FROM platform_admin WHERE account_id=?',(uid,))
        c.execute('UPDATE session SET revoked=1 WHERE account_id=?',(uid,))
        audit(c,{'id':'local','name':'部署操作'},'授予超管' if grant else '撤销超管',uid)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['grant','revoke'])
    parser.add_argument('username')
    args=parser.parse_args()
    change(args.username,args.action=='grant')
