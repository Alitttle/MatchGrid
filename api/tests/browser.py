"""以隔离的临时库启动单程序，Chrome 通过本地 HTTPS 代理走查。"""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import uvicorn


def main():
    with tempfile.TemporaryDirectory(prefix='xh-check-') as temp:
        path=Path(temp)
        cfg=path/'settings.json'
        cfg.write_text(json.dumps({'data_dir':temp,'secure_cookie':True,
            'analysis':{'provider':'local','score_rule':'weighted-v1','total_timeout_seconds':1.5}}))
        os.environ['XH_CONFIG']=str(cfg)
        from api.app.main import app
        from api.app.seed import setup
        from api.app import ai
        from api.tests.test_flow import pdf
        secret=secrets.token_urlsafe(16)
        setup(secret)
        from api.app.platform_access import change
        change('admin',True)
        # 为另一位专员建立独立岗位，验证超时排序、缺失时间与跨岗受限提示。
        from fastapi.testclient import TestClient
        from api.tests.test_flow import Flow,BASE,JD,db,update,ts,security,timedelta
        case=Flow()
        for user in ('wang','liu','chen'):
            client=TestClient(app,base_url='https://testserver',headers={'X-XH-Request':'1'})
            client.post(BASE+'/login',json=dict(username=user,password=secret)).raise_for_status()
            case.clients[user]=client
        case.job=case.post('wang','/jobs',dict(JD,title='独立测试岗',submit=True,rev=0,priority=False))
        case.jobdo('liu','assign',ids=['chen','wu'])
        for name,days in [('计时未知',None),('当日核验',0),('等待四天',4)]:
            case.publish(case.upload(name=name,data=pdf(name.encode().hex())))
            with db() as c:
                update(c,'review_round',case.a['round_id'],entered=ts(security.now()-timedelta(days=days))
                       if days is not None else None,time_source='state' if days is not None else 'unknown')
        with db() as c:
            c.execute("UPDATE assignment SET active=0 WHERE job_id=? AND account_id='chen'",(case.job['id'],))
        for client in case.clients.values():
            client.close()
        (path/'a.pdf').write_bytes(pdf('process engineering'))
        (path/'b.pdf').write_bytes(pdf('slow response'))
        original=ai.run_analysis
        def provider(cfg,criteria,text):
            if 'slow response' in text:
                time.sleep(2.5)
            return original(cfg,criteria,text)
        ai.run_analysis=provider
        openssl=shutil.which('openssl') or r'C:\Program Files\Git\usr\bin\openssl.exe'
        subprocess.run([openssl,'req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost',
             '-keyout',str(path/'key.pem'),'-out',str(path/'cert.pem')],check=True,stderr=subprocess.PIPE)
        sock=socket.socket()
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level='warning',forwarded_allow_ips='127.0.0.1'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for i in range(100):
                if server.started:
                    break
                time.sleep(.1)
            assert server.started
            subprocess.run(['node','web/check.mjs'],env={**os.environ,'TEST_ROOT':temp,'TEST_WU_JOB':case.job['id'],'TEST_PWD':secret,'TEST_PORT':str(port)},check=True)
        finally:
            server.should_exit=True
            thread.join(8)


if __name__=='__main__':
    main()
