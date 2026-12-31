"""停机恢复检查及备份。仅恢复到全新目录，不覆盖在用数据。"""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import shutil
import sqlite3
import sys
from .db import connect,tx
from .config import settings
from .domain import rows,ts


def inspect_store(cfg=settings):
    with closing(connect(cfg.db_path)) as c,tx(c):
        if c.execute('PRAGMA quick_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchone():
            raise RuntimeError('数据库一致性校验失败')
        refs={x['storage_key']:x['sha256'] for x in rows(c,'SELECT storage_key,sha256 FROM resume')}
        missing=[key for key,h in refs.items() if not (cfg.files_dir/key).is_file() or sha256((cfg.files_dir/key).read_bytes()).hexdigest()!=h]
        pending={x['storage_key'] for x in rows(c,"SELECT storage_key FROM upload WHERE status='pending' AND expires_at>?",ts())}
        orphan=[]
        for folder in [cfg.files_dir,cfg.staging_dir]:
            for path in folder.glob('pdf-*'):
                if path.name in refs or path.name in pending:
                    continue
                orphan.append(path.name)
        return {'missing':missing,'orphans':orphan,'files':len(refs)}


def copy_store(source,target):
    if not (source/'xinghe.db').is_file():
        raise ValueError('缺少数据库')
    target.mkdir(exist_ok=False)
    dest=target/'files'
    dest.mkdir()
    with closing(connect(source/'xinghe.db')) as lock,tx(lock),closing(connect(source/'xinghe.db')) as src,closing(connect(target/'xinghe.db')) as dst:
        src.backup(dst)
        dst.execute('UPDATE session SET revoked=1')
        dst.execute("UPDATE upload SET status='expired' WHERE status='pending'")
        for row in rows(dst,'SELECT storage_key,sha256 FROM resume'):
            key=row['storage_key']
            shutil.copyfile(source/'files'/key,dest/key)
            if sha256((dest/key).read_bytes()).hexdigest()!=row['sha256']:
                raise RuntimeError('原件校验失败，本次复制不可用')
        if dst.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or dst.execute('PRAGMA foreign_key_check').fetchone():
            raise RuntimeError('数据库校验失败，本次复制不可用')
    (target/'verified').write_text(ts())


if __name__=='__main__':
    if len(sys.argv)==1:
        print(inspect_store())
    elif sys.argv[1]=='backup':
        copy_store(settings.data_dir,Path(sys.argv[2]))
    elif sys.argv[1]=='restore' and (Path(sys.argv[2])/'verified').exists():
        copy_store(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        raise SystemExit('请指定有效备份及全新目标目录')
