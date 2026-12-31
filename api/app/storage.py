"""PDF 校验、跨岗人工核重和不可变原件。"""
import hashlib
from . import duplicates
from datetime import timedelta
from pathlib import Path

from pypdf import PdfReader
from .domain import *
from .config import settings
from .security import now
from .errors import too_large, unsupported, unavailable


def pages(path):
    try:
        reader=PdfReader(str(path),strict=True)
        if reader.is_encrypted or not len(reader.pages):
            raise ValueError()
        return [(p.extract_text() or '').strip() for p in reader.pages]
    except OSError:
        raise unavailable('原件读取失败，请联系管理员检查存储')
    except Exception:
        raise bad_request('无法读取 PDF，请检查文件是否损坏或加密')


def stage(file):
    name=Path(file.filename or '').name
    if not name.lower().endswith('.pdf'):
        raise unsupported()
    key=new_id('pdf')
    tmp=settings.staging_dir/key
    h=hashlib.sha256()
    try:
        with tmp.open('xb') as f:
            while chunk:=file.file.read(65536):
                if f.tell()+len(chunk)>settings.upload_max_bytes:
                    raise too_large()
                if not f.tell() and not chunk.startswith(b'%PDF-'):
                    raise unsupported('文件内容不是 PDF')
                h.update(chunk)
                f.write(chunk)
        text=pages(tmp)
        return dict(file_name=name,storage_key=key,size=tmp.stat().st_size,sha256=h.hexdigest(),has_text=int(any(text)),text='\n'.join(text))
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def intake(c,u,j,d,file):
    require_role(u,'specialist')
    check(j['status']=='recruiting' and j['rev']==d['rev'] and j['active_standard_id']==d['standard_id'])
    info=file.copy()
    phone,email,warning=duplicates.contacts(info.pop('text'),field(d,'phone','手机',False),field(d,'email','邮箱',False))
    uid=insert(c,'upload',job_id=j['id'],uploader_id=u['id'],job_rev=j['rev'],standard_id=j['active_standard_id'],
               name=field(d,'name','姓名'),phone=phone,email=email,source=field(d,'source','简历来源'),
               contact_warning=int(warning),status='pending',created_at=ts(),expires_at=ts(now()+timedelta(hours=settings.upload_expiry_hours)),**info)
    return dict(id=uid)


def check_upload(c,u,j,uid):
    require_role(u,'specialist')
    t=get(c,'upload',uid)
    check(t['uploader_id']==u['id'] and t['job_id']==j['id'] and t['status']=='pending' and ts()<t['expires_at'],
          '暂存已失效，请重新上传')
    view=duplicates.preview(c,u,j,t)
    update(c,'upload',uid,matches=duplicates.signature(view))
    return view


def finish_upload(c,t,status):
    update(c,'upload',t['id'],status=status,matches=None,phone=None,email=None,name=None,source=None,
           file_name=None,sha256=None)


def cancel(c,u,j,t):
    require_role(u,'specialist')
    if t['status'] in ('expired','cancelled'):
        return dict(id=t['id'],cancelled=t['status']=='cancelled')
    check(t['status']=='pending','暂存已处理')
    finish_upload(c,t,'cancelled')
    log(c,u,j['id'],'取消上传简历',None,None,ref=t['id'])
    return dict(id=t['id'],cancelled=True)


def start_round(c,a,standard,resume):
    old=current_round(c,a['id'])
    if old:
        c.execute("""UPDATE correction SET status='expired' WHERE status='pending' AND analysis_id IN
            (SELECT id FROM analysis WHERE round_id=?)""",(old['id'],))
        c.execute("UPDATE analysis SET status='expired',finished_at=? WHERE round_id=? AND status='running'",(ts(),old['id']))
    rid=insert(c,'review_round',application_id=a['id'],round_no=old['round_no']+1 if old else 1,standard_id=standard,
               resume_id=resume,status='pending_specialist',created_at=ts(),entered=ts())
    return get(c,'review_round',rid)


def publish(c,u,j,t,d):
    require_role(u,'specialist')
    check(t['status']=='pending' and ts()<t['expires_at'],'暂存已失效，请重新上传')
    check(j['status']=='recruiting' and j['rev']==t['job_rev']==d.get('rev') and t['standard_id']==j['active_standard_id'])
    view=duplicates.preview(c,u,j,t)
    check(duplicates.signature(view)==t['matches'],'核重记录已变化，请重新检查文件与重复记录')
    opts=view['matches']
    target=d.get('target')
    need(target=='new' or target in [x['id'] for x in opts],'请明确选择独立应聘或追加版本','target')
    if target=='new':
        aid=insert(c,'application',job_id=j['id'],created_by=u['id'],created_at=ts(),
                   **{k:t[k] for k in ('name','phone','email','source')})
    else:
        aid=target
    a=get(c,'application',aid)
    v=one(c,'SELECT count(*) AS n FROM resume WHERE application_id=?',(aid,))['n']+1
    dest=settings.files_dir/t['storage_key']
    src=settings.staging_dir/t['storage_key']
    path=dest if dest.exists() else src
    check(path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==t['sha256'],
          '暂存文件已变化，请重新上传')
    fid=insert(c,'resume',application_id=aid,version=v,uploaded_by=u['id'],uploaded_at=ts(),
        match_phone=duplicates.fingerprint(t['phone']),match_email=duplicates.fingerprint(t['email']),
        **{k:t[k] for k in ('file_name','storage_key','source','sha256','size','has_text')})
    old=current_round(c,aid)
    r=start_round(c,a,t['standard_id'],fid) if not old or old['status'] in ('pending_specialist','stopped') else dict(old)
    finish_upload(c,t,'confirmed')
    log(c,u,j['id'],'核对后追加版本' if old else '核对后独立保存',None,'原件 V'+str(v),r,fid)
    result=dict(**bump(c,a),round_id=r['id'],resume_id=fid,version=v)
    if path==src:
        src.replace(dest)
    return result


def original(c,u,fid):
    f=get(c,'resume',fid)
    j,a,rr=candidate(c,u,f['application_id'])
    if not duplicates.available(f):
        raise not_found()
    if u['role']!='specialist' and not any(x['resume_id']==fid for x in rr):
        raise not_found()
    path=settings.files_dir/f['storage_key']
    if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=f['sha256']:
        raise unavailable('原件缺失或校验失败，请联系管理员恢复')
    return path


def discard_stage(key):
    if not key.startswith('pdf-') or Path(key).name!=key:
        return False
    try:
        (settings.staging_dir/key).unlink(missing_ok=True)
        return True
    except OSError:
        return False
