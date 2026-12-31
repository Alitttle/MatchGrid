"""仅在专员核对上传时生成可见历史，不向评分服务传递匹配结果。"""
import hashlib
import json
import re
import unicodedata
from .common import ROUND_STATUS, OUTCOME_KIND, current_round, job_access
from .domain import get, rows, one, update, ts


def normalize_phone(value):
    value=re.sub(r'[\s().‐‑–—-]', '', unicodedata.normalize('NFKC',value or ''))
    if re.fullmatch(r'(?:\+?86|0086)1[3-9]\d{9}',value):
        value=value[-11:]
    return value if re.fullmatch(r'\+?[0-9]+',value) else ''


def normalize_email(value):
    return (value or '').strip().casefold()


def contacts(text,phone,email):
    phones=set()
    emails=set()
    warning=False
    for line in unicodedata.normalize('NFKC',text).splitlines():
        numbers={normalize_phone(x) for x in re.findall(
            r'(?<!\d)(?:(?:\+?86|0086)[ ()-]*)?1[3-9]\d[ ()-]*\d{4}[ ()-]*\d{4}(?!\d)',line)}
        addresses=set(re.findall(r'[\w.+-]+@[\w.-]+\.[a-z]{2,}',line.casefold(),re.ASCII))
        if re.search('推荐人|证明人|紧急联系人|reference|referee',line,re.I):
            warning |= bool(numbers or addresses)
            continue
        phones.update(numbers)
        emails.update(addresses)
    def choose(manual,values):
        nonlocal warning
        warning |= len(values)>1 or bool(manual and values and manual not in values)
        return manual or (next(iter(values)) if len(values)==1 else '')
    return choose(normalize_phone(phone),phones),choose(normalize_email(email),emails),warning


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest() if value else None


def install(c):
    if 'match_phone' in {x[1] for x in c.execute('PRAGMA table_info(resume)')}:
        return
    for column in ('match_phone','match_email','deleted_at','expires_at'):
        c.execute('ALTER TABLE resume ADD COLUMN '+column+' TEXT')
    c.execute('ALTER TABLE upload ADD COLUMN contact_warning INTEGER DEFAULT 0')
    for column in ('sha256','match_phone','match_email'):
        c.execute(f'CREATE INDEX IF NOT EXISTS resume_{column} ON resume({column})')
    # 旧资料仅在首版能确定联系方式来源，不复制到后续版本。
    for row in rows(c,"""SELECT f.id,a.phone,a.email FROM resume f JOIN application a
                          ON a.id=f.application_id WHERE f.version=1"""):
        update(c,'resume',row['id'],match_phone=fingerprint(normalize_phone(row['phone'])),
               match_email=fingerprint(normalize_email(row['email'])))
    for row in rows(c,"SELECT id,response FROM receipt WHERE action LIKE 'jobs/%/upload'"):
        update(c,'receipt',row['id'],response=json.dumps({'id':json.loads(row['response'])['id']}))
    c.execute("UPDATE upload SET matches=NULL")
    c.execute("UPDATE upload SET phone=NULL,email=NULL,name=NULL,source=NULL,file_name=NULL WHERE status!='pending'")


def available(f):
    return not f['deleted_at'] and (not f['expires_at'] or f['expires_at']>ts())


def conclusion(c,r):
    outcome=one(c,'SELECT kind FROM outcome WHERE round_id=? ORDER BY rowid DESC LIMIT 1',(r['id'],))
    if outcome:
        return OUTCOME_KIND[outcome['kind']]
    d=one(c,'SELECT stage,action FROM decision WHERE round_id=? ORDER BY rowid DESC LIMIT 1',(r['id'],))
    if not d:
        return '未记录'
    if d['stage']=='dept' and d['action']=='approve':
        return '选择面试'
    return {'approve':'推荐','reject':'未推荐' if d['stage']!='dept' else '不选择',
            'return':'退回补充','hold':'信息不足','supplement':'已补充'}.get(d['action'],'未记录')


def preview(c,u,j,t):
    phone=fingerprint(t['phone'])
    email=fingerprint(t['email'])
    hits=rows(c,"""SELECT a.id,a.job_id,a.name,a.rev,max(f.sha256=?) AS identical,
        max(coalesce(f.match_phone=?,0) OR coalesce(f.match_email=?,0)) AS contact
        FROM resume f JOIN application a ON a.id=f.application_id JOIN job j ON j.id=a.job_id
        WHERE j.org_id=? AND j.tenant_id=? AND f.deleted_at IS NULL
        AND (f.expires_at IS NULL OR f.expires_at>?)
        AND (f.sha256=? OR f.match_phone=? OR f.match_email=?)
        GROUP BY a.id ORDER BY a.id""",t['sha256'],phone,email,j['org_id'],j['tenant_id'],ts(),t['sha256'],phone,email)
    history=[]
    targets=[]
    restricted=False
    for a in hits:
        old=get(c,'job',a['job_id'])
        if job_access(c,u,old)!='specialist':
            restricted=True
            continue
        r=current_round(c,a['id'])
        if not r:
            continue
        history.append(dict(kind='同一份文件' if a['identical'] else '疑似同一人',
                            name=a['name'],job=old['title'],stage=ROUND_STATUS[r['status']],result=conclusion(c,r)))
        if old['id']==j['id'] and a['contact']:
            targets.append(dict(id=a['id'],name=a['name'],rev=a['rev']))
    return dict(history=history,matches=targets,restricted=restricted,has_text=t['has_text'],
                contact_warning=bool(t['contact_warning']))


def signature(view):
    return fingerprint(json.dumps(view,sort_keys=True))
