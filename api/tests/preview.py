"""仅本机预览。使用独立库与随机口令，绝不打开业务数据目录。"""
from pathlib import Path
import os
import secrets
import json


def main():
    folder=Path(__file__).resolve().parents[2]/'.taste-skill'/'matchgrid-local'
    folder.mkdir(parents=True,exist_ok=True)
    config=folder/'config.json'
    config.write_text(json.dumps(dict(data_dir=str(folder),analysis={
        'provider':'local','score_rule':'weighted-v1','allow_remote':False})),encoding='utf-8')
    os.environ['XH_CONFIG']=str(config)
    from api.app.main import app,settings
    from api.app.platform_access import change
    from api.app.seed import setup
    from api.app.security import hash_password
    from .test_flow import Flow,db,BASE,JD
    from .test_jobs import view
    from fastapi.testclient import TestClient
    import uvicorn
    if settings.data_dir.resolve()!=folder.resolve():
        raise SystemExit('未正确隔离数据目录')
    if not settings.db_path.exists():
        temp=secrets.token_urlsafe(24)
        setup(temp)
        change('admin',True)

        class Scenario(Flow):
            def client(self,who):
                if who not in self.clients:
                    client=TestClient(app,headers={'X-XH-Request':'1'})
                    response=client.post(BASE+'/login',json={'username':who,'password':temp})
                    response.raise_for_status()
                    self.clients[who]=client
                return self.clients[who]

        with TestClient(app):
            f=Scenario()
            JD['criteria'][0].update(label='生产工艺改进（process）',weight=60)
            JD['criteria'][1].update(label='主导新品量产导入（lead）',weight=40)
            f.begin()
            for name in ('张伟','李明','陈静'):
                f.publish(f.upload(name=name,phone='0000000000'+str(len(name)+ord(name[0])%10)))
                f.analyze()
                if name=='陈静':
                    break
                f.act('chen','correct',score=75,reason='补充项目经历')
                f.decide('chen')
                if name=='李明':
                    continue
                correction=view(f,'liu','/applications/'+f.a['id'])['rounds'][0]['corrections'][0]
                f.act('liu','resolve',choice='adopted',correction_id=correction['id'],opinion='补充材料已核对')
                f.decide('liu')
            f.post('chen','/leads',dict(company='示例制造企业',contact='测试联系人',
                  channel='demo@example.com',scale='每月按需',needs='模拟线索，体验工艺岗位协作',consent=True))
            lines=['MatchGrid 本机隔离预览 · 仅使用模拟数据 · 请勿上传真实简历或设置真实密钥','']
            with db() as c:
                c.execute('UPDATE session SET revoked=1')
                for name,role in [('admin','平台超管'),('wang','用人部门'),('chen','招聘专员'),('liu','招聘经理'),('li','部门选人')]:
                    secret=secrets.token_urlsafe(14)
                    c.execute('UPDATE account SET password_hash=? WHERE username=?',(hash_password(secret),name))
                    lines.append(f'{role}    {name}    {secret}')
            (folder/'本机预览账号.txt').write_text('\n'.join(lines),encoding='utf-8-sig')
    uvicorn.run(app,host='127.0.0.1',port=8000,proxy_headers=False)


if __name__=='__main__':
    main()
