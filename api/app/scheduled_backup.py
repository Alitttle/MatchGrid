"""供 systemd timer 或本地任务计划使用。仅创建新快照，不删除旧数据。"""
import os
from pathlib import Path
from datetime import datetime, UTC
from .config import settings
from .recovery import copy_store


def run():
    path = Path(os.environ.get('MATCHGRID_BACKUPS') or settings.backup_dir).resolve()
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    stamp=datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')
    target=path/('matchgrid-'+stamp)
    copy_store(settings.data_dir,target)
    return target


if __name__=='__main__':
    print(run())
