"""直接读取原始教学压缩包，使用隔离库，禁止访问外部模型。"""
import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from .test_flow import flow,BASE,db,insert,settings
from .test_jobs import view

ARCHIVE=Path(__file__).resolve().parents[2]/'测试数据-岗位和简历.zip'


def read_job(z,name):
    with zipfile.ZipFile(io.BytesIO(z.read(name))) as doc:
        xml=ET.fromstring(doc.read('word/document.xml'))
    lines=[''.join(t.text or '' for t in p.findall('.//{*}t')) for p in xml.findall('.//{*}p')]
    def between(start,end):
        return lines[lines.index(start)+1:lines.index(end)]
    req=between('任职要求','加分项')
    bonus=between('加分项','其他说明')
    # 仅为接口测试填充权重，关闭评分和外发。
    return lines[7],dict(title=lines[5],headcount=int(re.search(r'\d+',lines[9])[0]),
       jd='\n'.join(between('岗位职责','任职要求')),criteria=[
       dict(label=t,kind='required' if i<len(req) else 'bonus',group_no=i+1,logic='and',weight=1)
       for i,t in enumerate(req+bonus)])


def test_zip(flow):
    f=flow
    assert settings.ai_provider=='none' and not settings.allow_remote
    all_ids=[]
    with zipfile.ZipFile(ARCHIVE) as z:
        jobs=[n for n in z.namelist() if '招聘需求_' in n and n.endswith('.docx')]
        assert len(jobs)==3
        for i,name in enumerate(jobs):
            org,job=read_job(z,name)
            ids={role:str(i)+role for role in ('dept','manager','specialist')}
            with db() as c:
                if org=='制造部':
                    oid='m'
                else:
                    oid=insert(c,'org',name=org)
                for role,uid in ids.items():
                    pwd=c.execute("SELECT password_hash FROM account WHERE id='chen'").fetchone()[0]
                    insert(c,'account',id=uid,username=uid,name='测试'+role,password_hash=pwd,org_id=oid)
                    insert(c,'grant_role',account_id=uid,org_id=oid,role=role)
            owner,manager,spec=ids.values()
            f.job=f.post(owner,'/jobs',dict(**job,rev=0,submit=True))
            f.jobdo(manager,'assign',ids=[spec])
            samples=[n for n in z.namelist() if n.startswith(name.rsplit('/',1)[0]+'/') and n.endswith('.pdf')]
            assert len(samples)==10
            for n in samples:
                raw=z.read(n)
                data=dict(name=Path(n).stem.split('_')[-1],source='教学资料',rev=f.job['rev'],standard_id=f.job['standard_id'])
                t=f.post(spec,'/jobs/'+f.job['id']+'/resume-intakes',data,files=[('files',(Path(n).name,raw,'application/pdf'))])
                assert not t['matches'] and t['has_text']
                a=f.post(spec,'/resume-intakes/'+t['id']+'/confirm',dict(target='new',rev=f.job['rev']))
                file=BASE+'/resume-versions/'+a['resume_id']+'/content'
                assert f.client(spec).get(file).content==raw
                assert f.client(manager).get(file).status_code==404
                for other,_ in all_ids:
                    assert f.client(other).get(file).status_code==404
            assert view(f,spec)['total']==10 and not view(f,manager)['applications']
            all_ids.append((spec,file))
            print(org,job['title'],len(samples),'份原件逐字节一致')
    for spec,file in all_ids:
        for other,otherfile in all_ids:
            if spec!=other:
                assert f.client(spec).get(otherfile).status_code==404
