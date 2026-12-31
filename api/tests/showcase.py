"""本机产品走查。使用环回地址、独立数据库、随机口令及本地规则。"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import tempfile
from contextlib import contextmanager
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
PREVIEW = ROOT / '.taste-skill' / 'mg-next' / 'sandbox'


def populate(password):
    from fastapi.testclient import TestClient
    from api.app.main import app
    from api.app import worker, storage
    from api.tests.sample_materials import resume_pdf
    from api.app.seed import setup
    from api.app.platform_access import change
    from api.tests.test_flow import Flow, BASE, db, security, timedelta, ts

    setup(password)
    change('admin', True)

    @contextmanager
    def earlier(days):
        # 仅在填充隔离样例时移动时钟，原件、操作记录与阶段计时对应同一段历史。
        clock = security.now
        def at():
            return clock()-timedelta(days=days)
        with patch.object(security, 'now', at), patch.object(worker, 'now', at), patch.object(storage, 'now', at):
            yield

    class Showcase(Flow):
        def client(self, who):
            if who not in self.clients:
                client = TestClient(app, headers={'X-XH-Request': '1'})
                client.post(BASE + '/login', json={'username': who, 'password': password}).raise_for_status()
                self.clients[who] = client
            return self.clients[who]

        def position(self, name, count, jd, skill, priority=False, stage='open'):
            with earlier(14 if stage=='open' else 1):
                self.open_position(name, count, jd, skill, priority, stage)

        def open_position(self, name, count, jd, skill, priority, stage):
            self.title = name
            rules = [dict(label=label, weight=w, kind=kind, logic='and', group_no=i)
                     for i, (label, w, kind) in enumerate([
                         (skill, 55, 'required'),
                         ('主导跨部门改善项目', 30, 'bonus'),
                         ('有量产导入经验', 15, 'bonus')], 1)]
            self.job = self.post('wang', '/jobs', dict(title=name, headcount=count, jd=jd, criteria=rules,
                                                       priority=priority, submit=stage!='draft', rev=0))
            if stage == 'open':
                self.jobdo('liu', 'assign', ids=['chen', 'zhang'] if priority else ['chen'])
            elif stage == 'return':
                self.jobdo('liu', 'send_back', content='请说明产品线和设备维护范围，方便专员核对经历。')

        def person_at(self, name, stage, days, *, priority=True):
            with earlier(days):
                self.add_person(name, stage, days, priority)

        def add_person(self, name, stage, days, priority):
            resume = resume_pdf(name, self.title)
            files = [('files', (name+'_'+self.title+'.pdf', resume, 'application/pdf'))]
            self.publish(self.upload(name=name, source='内部推荐' if days%2 else '校园招聘', files=files))
            if stage == 'hold':
                self.act('chen', 'hold', opinion='需要候选人补充试产阶段的项目分工。')
            elif stage != 'new':
                self.analyze()
                if stage == 'correct':
                    self.act('chen', 'correct', score=85, reason='项目分工表补充确认候选人负责协调三个部门的联合改善项目。')
                if stage != 'review':
                    self.decide('chen', opinion='已核对简历中的项目经历。', reason='具备'+self.title+'岗位所需的现场经验。',
                                gaps='请进一步了解项目分工和交付结果。')
                    if priority and stage not in ('manager', 'correct'):
                        self.decide('liu', opinion='项目经验符合要求，建议部门进一步了解。')
                    if stage in ('assist', 'feedback', 'offer', 'joined', 'arrange'):
                        self.decide('li', opinion='面试时了解工艺优化案例。', slot='周三下午 14:00 至 17:00')
                        if stage == 'joined':
                            for i,kind in enumerate(('passed','offered','accepted','expected','onboarded')):
                                when=security.now()-timedelta(days=5-i)
                                self.act('li' if i==0 else 'chen','outcome',kind=kind,at=ts(when)+'Z',
                                         date=(when.date()+timedelta(days=1)).isoformat(),proof='人事已核对到岗名单')
                        elif stage == 'assist':
                            self.act('li', 'assist')
                        elif stage == 'feedback':
                            self.act('li', 'assist')
                            self.act('chen', 'arrange', at=ts(security.now()-timedelta(hours=1))+'Z', note='制造中心三楼会议室')
                        elif stage == 'offer':
                            self.act('li', 'outcome', kind='passed', at=ts(security.now()-timedelta(hours=1))+'Z',
                                     note='面试通过，请专员联系候选人。')

    with TestClient(app):
        f = Showcase()
        try:
            for who in ('wang','liu','chen','li'):
                f.client(who)
            f.position('生产工艺工程师', 3, '跟进新品试产与量产导入，优化组装工艺，编制工艺文件并跟踪现场改善。', '熟悉生产工艺改进', True)
            for person in [('陈静','review',4),('徐文博','manager',3),('李明','dept',1),('张伟','joined',0),
                           ('周雨晴','feedback',1),('郑凯','correct',2),('方欣','new',0)]:
                f.person_at(*person)
            f.position('质量工程师', 2, '负责供应商质量管理，跟踪不合格品整改，组织质量体系内审。', '掌握质量控制流程')
            for person in [('程佳','assist',2),('沈嘉禾','offer',1),('唐珂','hold',1),('高晨','review',0),
                           ('田雨','dept',4),('黄子瑜','arrange',0)]:
                f.person_at(*person, priority=False)
            f.position('设备维护工程师', 2, '制定设备保养计划，排查故障并分析停机原因。', '熟悉设备维护流程', True)
            for person in [('苏远','new',3),('秦越','manager',1),('林晓','dept',0)]:
                f.person_at(*person)
            f.position('电气工程师', 1, '完成电气设计、编程与现场调试。', '熟悉电气设计流程', stage='pending')
            f.position('自动化技术员', 2, '负责产线设备调试与维护。', '熟悉设备调试流程', stage='return')
            f.position('生产计划员', 1, '编制生产计划、跟踪订单交付。', '熟悉生产管理流程', stage='draft')
            f.post('chen','/leads',dict(company='示例制造企业',contact='测试联系人',channel='demo@example.com',
                                        scale='每月按需',needs='了解制造企业招聘协作流程',consent=True))
        finally:
            for client in f.clients.values():
                client.close()
            with db() as c:
                c.execute('UPDATE session SET revoked=1')


def protect_preview(app, port='experience'):
    """演示实例不能写入模型密钥或启动远程调用。业务服务器不加载此入口。"""
    from api.app.main import failure
    from api.app.errors import forbidden
    from api.app import security, platform_api
    from fastapi.responses import HTMLResponse

    # 不与同主机其他端口的工作服务共用登录 Cookie。仅在独立体验进程中更改。
    security.COOKIE = platform_api.COOKIE = f'mg_showcase_{port}'
    preview = Path(__file__).with_name('quick_start.html').read_text(encoding='utf-8-sig')
    mark = (ROOT/'web/src/site/mark.svg').read_text(encoding='utf-8-sig')
    preview = preview.replace('<!--mark-->',mark)

    @app.middleware('http')
    async def local_only(request, call_next):
        if request.method=='GET' and request.url.path=='/_demo':
            return HTMLResponse(preview,headers={'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer',
                'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff'})
        if request.url.path.rstrip('/') in ('/api/v1/admin/config','/api/v1/admin/ai/test') and request.method=='POST':
            return failure(forbidden('本机演示不保存模型配置或密钥，也不连接外部模型。'))
        return await call_next(request)


def main():
    import uvicorn
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default=8791, type=int)
    entry = parser.add_mutually_exclusive_group()
    entry.add_argument('--open', action='store_true', help='显示演示账号并打开角色选择页')
    entry.add_argument('--open-site', action='store_true', help='直接打开本机官网，预约数据仅保存在本次预览中')
    args = parser.parse_args()
    launch = args.open or args.open_site
    if not (ROOT/'web/dist/index.html').is_file():
        raise SystemExit('未找到前端构建。请先执行 npm.cmd --prefix web run build')
    sock = socket.socket()
    try:
        sock.bind(('127.0.0.1', args.port))
    except OSError:
        if not launch:
            raise
        # 不终止已运行的服务，不覆盖原来的预览数据。
        sock.bind(('127.0.0.1', 0))
    args.port = sock.getsockname()[1]
    PREVIEW.mkdir(parents=True, exist_ok=True)
    if ROOT.resolve() not in PREVIEW.resolve().parents or (ROOT/'data').resolve() in PREVIEW.resolve().parents:
        raise SystemExit('预览目录异常，请检查路径。')
    folder = Path(tempfile.mkdtemp(prefix='demo-', dir=PREVIEW))
    config = folder/'settings.json'
    config.write_text(json.dumps(dict(data_dir=str(folder), analysis={
        'provider':'local','allow_remote':False,'score_rule':'weighted-v1'})), encoding='utf-8')
    os.environ['XH_CONFIG'] = str(config)
    from api.app.main import app, settings
    if settings.data_dir.resolve() != folder.resolve() or settings.allow_remote:
        raise SystemExit('本机隔离配置未生效')
    protect_preview(app,args.port)
    password = secrets.token_urlsafe(12)
    populate(password)
    details = (f'选择体验角色 · http://127.0.0.1:{args.port}/_demo\n'
               f'仅本机模拟数据 · http://127.0.0.1:{args.port}/workbench\n'
               '招聘专员 chen    招聘经理 liu    需求提出人 wang    部门选人者 li\n'
               '平台超管 admin（在 /admin 登录）\n请勿上传真实资料或填入真实密钥。\n'
               f'本次预览密码 {password}\n')
    (PREVIEW/f'账号-{args.port}.txt').write_text(details, encoding='utf-8-sig')
    if launch:
        import webbrowser
        if args.open_site:
            print(f'本机官网 · http://127.0.0.1:{args.port}/\n预约仅写入独立体验库，不会对外发送。')
        print(details+'\n关闭此窗口即可停止预览。',flush=True)
        sock.listen()
        # 公共官网地址不携带凭据。原体验入口仍使用一次启动生成的随机演示口令。
        destination = '' if args.open_site else f'_demo#{password}'
        webbrowser.open(f'http://127.0.0.1:{args.port}/{destination}')
    else:
        print(f'http://127.0.0.1:{args.port}/workbench', flush=True)
    uvicorn.Server(uvicorn.Config(app, proxy_headers=False, log_level='warning')).run(sockets=[sock])


if __name__ == '__main__':
    main()
