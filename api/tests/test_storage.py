from .test_flow import flow,db,settings,BASE,rows,get,pdf
from api.app.recovery import inspect_store,copy_store
from api.app.config import Settings
from api.app.db import connect
from contextlib import closing
import subprocess,os,stat
from pathlib import Path


def test_safe(flow,monkeypatch,tmp_path):
    f=flow
    f.begin()
    root=settings.staging_dir
    if os.name=='nt':
        sid=subprocess.check_output(['whoami','/user','/fo','csv','/nh']).decode(errors='ignore').strip().split(',')[-1].strip('"')
        subprocess.run(['icacls',str(root),'/deny','*'+sid+':(WD)'],check=True)
    else:
        root.chmod(0o555)
    try:
        f.upload(code=503)
    finally:
        if os.name=='nt':
            subprocess.run(['icacls',str(root),'/remove:d','*'+sid],check=True)
        else:
            root.chmod(0o755)
    t=f.upload()
    with db() as c:
        c.execute("CREATE TRIGGER block BEFORE INSERT ON resume BEGIN SELECT RAISE(ABORT,'fail'); END")
    f.publish(t,code=503)
    with db() as c:
        key=get(c,'upload',t['id'])['storage_key']
        assert (settings.staging_dir/key).is_file() and not (settings.files_dir/key).exists()
        assert not rows(c,'SELECT * FROM application') and not rows(c,'SELECT * FROM audit WHERE application_id IS NOT NULL')
        c.execute('DROP TRIGGER block')
    f.publish(t)
    extra=settings.files_dir/'pdf-orphan'
    extra.write_bytes(b'no reference')
    assert inspect_store()['orphans']==['pdf-orphan'] and extra.exists()
    file=BASE+'/resume-versions/'+f.a['resume_id']+'/content'
    h=f.client('chen')
    assert h.get(file).content.startswith(b'%PDF') and 'no-store' in h.get(file).headers['cache-control']
    path=next(settings.files_dir.iterdir())
    assert h.get('/files/'+path.name).status_code==404
    backup=tmp_path/'copy'
    target=tmp_path/'restored'
    copy_store(settings.data_dir,backup)
    copy_store(backup,target)
    cfg=Settings({'data_dir':target})
    assert inspect_store(cfg)=={'missing':[],'orphans':[],'files':1}
    with closing(connect(cfg.db_path)) as c:
        assert not rows(c,'SELECT * FROM session WHERE revoked=0')
        assert rows(c,'SELECT * FROM audit WHERE application_id=?',f.a['id'])
    path.unlink()
    assert h.get(file).status_code==503 and inspect_store()['missing']==[path.name]
