from .test_flow import flow,BASE,JD,db,rows,get,update,closing,one
from api.app.db import init_db,connect,SCHEMA


def test_site(flow):
    import sys,re
    assert sys.version_info[:2]==(3,11)
    h=flow.client('wang')
    home=h.get('/')
    assert home.status_code==200 and h.get('/jobs/abc').content==home.content
    assets=re.findall(r'"/assets/[^"]+"',home.text)
    assert len(assets)>=2
    for asset in assets:
        assert h.get(asset.strip('"')).status_code==200
    assert h.get(BASE+'/session').json()['id']=='wang'
    for path in ['/assets/no.js','/api/v1/none','/data/xinghe.db','/api/v1/unknown/route']:
        assert h.get(path).status_code==404


def test_transaction(flow,tmp_path):
    old=tmp_path/'legacy.db'
    with closing(connect(old)) as c:
        c.executescript(SCHEMA+'CREATE TABLE schema_version(version INTEGER);INSERT INTO schema_version VALUES(1);')
    init_db(old)
    init_db(old)
    with closing(connect(old)) as c:
        assert one(c,'SELECT version FROM schema_version')[0]==3
        assert one(c,'SELECT count(*) n FROM score_template')['n']==1
    d=dict(**JD,rev=0,submit=True)
    f=flow
    f.job=f.post('wang','/jobs',d,key='same')
    assert f.post('wang','/jobs',d,key='same')['replayed']
    f.post('wang','/jobs',dict(d,title='其他'),409,key='same')
    f.jobdo('liu','assign',409,rev=0,ids=['chen'])
    with db() as c:
        assert len(rows(c,'SELECT * FROM audit'))==len(rows(c,'SELECT * FROM job'))==1
        c.execute("CREATE TRIGGER abort_write BEFORE INSERT ON receipt BEGIN SELECT RAISE(ABORT,'fail'); END")
    f.jobdo('liu','assign',503,ids=['chen'])
    with db() as c:
        assert not rows(c,'SELECT * FROM assignment')
        assert len(rows(c,'SELECT * FROM audit'))==1
        assert get(c,'job',f.job['id'])['status']=='pending_assign'


def test_auth(flow):
    f=flow
    f.begin()
    f.publish(f.upload())
    h=f.client('wang')
    assert h.post(BASE+'/session/active-role',json={'role':'manager'}).status_code==403
    assert h.post(BASE+'/session/active-role',json={'role':'selector'}).json()['role']=='selector'
    f.act('chen','decide',422,role='manager')
    assert h.post(BASE+'/session/active-role',json={'role':'dept'},headers={'origin':'https://invalid'}).status_code==403
    file=BASE+'/resume-versions/'+f.a['resume_id']+'/content'
    assert f.client('zhang').get(file).status_code==200
    with db() as c:
        c.execute("UPDATE assignment SET active=0 WHERE account_id='zhang'")
    for who in ('zhang','wu','zhao','wang','liu','li'):
        for path in (file,BASE+'/applications/'+f.a['id']+'/history'):
            assert f.client(who).get(path).status_code==404
    with db() as c:
        update(c,'account','zhang',enabled=0)
    assert f.client('zhang').get(BASE+'/session').status_code==401
    chen=f.client('chen')
    cookie=chen.cookies.get('xh_session')
    assert chen.delete(BASE+'/session').status_code==200
    chen.cookies.set('xh_session',cookie)
    assert chen.get(file).status_code==401
