"""在全新临时目录启动本机演示，走查交互或导出内部回归用的虚构数据插图。"""
import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import threading
import time

import uvicorn

from .showcase import ROOT, populate, protect_preview


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site-shots', action='store_true', help='导出工作台样图至 verification/internal-ui，仅供内部回归检查')
    parser.add_argument('--screens', action='store_true', help='额外记录桌面和手机视口截图')
    parser.add_argument('--browser', choices=['chrome', 'msedge'], default='chrome', help='使用已安装的本机浏览器')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='matchgrid-experience-') as temp:
        root = Path(temp)
        cfg = root/'settings.json'
        cfg.write_text(json.dumps({'data_dir':temp, 'analysis':{
            'provider':'local', 'allow_remote':False, 'score_rule':'weighted-v1'}}), encoding='utf-8')
        os.environ['XH_CONFIG'] = str(cfg)
        from api.app.main import app, settings
        if settings.data_dir.resolve()!=root.resolve() or settings.allow_remote:
            raise RuntimeError('体验测试仅可在独立的临时数据库中运行。')
        from .sample_materials import resume_pdf
        protect_preview(app)
        password = secrets.token_urlsafe(16)
        populate(password)
        (root/'许岚_质量工程师.pdf').write_bytes(resume_pdf('许岚', '质量工程师', (
            '试产巡检', '掌握质量控制流程，协助制定抽检计划。', '主导跨部门改善项目，跟踪检验记录。')))
        for name in ('温晓','吴楠'):
            (root/f'{name}_质量工程师.pdf').write_bytes(resume_pdf(name,'质量工程师',(
                '检验工作', '掌握质量控制流程，配合质量体系内审。', '完成检验记录归档。')))
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level='warning', proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={'sockets':[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(120):
                if server.started:
                    break
                time.sleep(.1)
            assert server.started
            script = 'web/site-shots.mjs' if args.site_shots else 'web/experience.mjs'
            env = {**os.environ, 'TEST_ROOT':temp, 'TEST_PWD':password, 'MG_BROWSER':args.browser,
                   'TEST_PORT':str(sock.getsockname()[1]), 'EXPERIENCE_SCREENSHOTS':str(int(args.screens))}
            subprocess.run(['node',script], cwd=ROOT, env=env, check=True)
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__=='__main__':
    main()
