"""仅由本地管理员显式初始化脱敏联调账号，不在启动时自动开通。"""
from contextlib import closing
import secrets
from .config import settings
from .security import hash_password
from .db import connect, init_db, tx
from .domain import insert, one

USERS={'wang':('王主任',['dept','selector']),'liu':('刘经理',['manager']),
       'chen':('小陈',['specialist']),'zhang':('小张',['specialist']),
       'li':('李工',['selector']),'zhao':('赵会计',['dept','selector']),'wu':('小吴',['specialist']),
       'admin':('评分规则管理员',['admin'])}


def setup(password=None):
    settings.ensure_dirs()
    init_db(settings.db_path)
    with closing(connect(settings.db_path)) as c,tx(c):
        if one(c,'SELECT 1 FROM account LIMIT 1'):
            raise SystemExit('已有账号，不覆盖。')
        for org,name in [('m','制造部'),('f','财务部'),('hq','系统管理')]:
            insert(c,'org',id=org,name=name)
        for user,(name,roles) in USERS.items():
            org='f' if user=='zhao' else 'hq' if user=='admin' else 'm'
            secret=password or secrets.token_urlsafe(12)
            insert(c,'account',id=user,org_id=org,name=name,username=user,password_hash=hash_password(secret))
            for role in roles:
                insert(c,'grant_role',account_id=user,org_id=org,role=role)
            if not password:
                print(name,user,secret)


if __name__=='__main__':
    setup()
