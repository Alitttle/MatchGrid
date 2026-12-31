from .test_flow import flow,JD,BASE,db
from .test_jobs import view


def test_reasons(flow):
    f=flow
    f.begin()
    f.publish(f.upload())
    root='/jobs/'+f.job['id']
    ids=[x['id'] for x in view(f,'chen',root)['standards'][0]['criteria']]
    for bad in [[],['another'],ids*2]:
        f.decide('chen','reject',422,reason_ids=bad,other_reason=False)
    f.decide('chen','reject',422,opinion='  ',reason_ids=ids)
    f.decide('chen','reject',reason_ids=ids,other_reason=False)
    summary=root+'/reason-summary'
    records=root+'/reason-records'
    assert view(f,'liu',summary)['total']==0
    assert f.client('wu').get(BASE+summary).status_code==404
    assert f.client('wang').get(BASE+records).status_code==403
    result=view(f,'wang',summary)
    assert result['total']==1 and len(result['groups'])==2 and '李明' not in str(result)
    f.jobdo('wang','change',**dict(JD,criteria=[dict(JD['criteria'][0],label='新版要求')]))
    f.jobdo('liu','assign',ids=['chen'])
    assert view(f,'chen',summary)==dict(result,anonymous=False)
    assert view(f,'chen',records+'?item='+ids[0])['records'][0]['version']==1
    with db() as c:
        assert c.execute("SELECT COUNT(*) FROM audit a JOIN reason_event e ON a.target_ref=e.id").fetchone()[0]==1
        c.execute('DELETE FROM reason_event')
    assert view(f,'chen',summary)['groups'][0]['label']=='未记录'


def test_invalid_and_idempotent_returns(flow):
    from .test_outcomes import timepoint
    f=flow
    f.begin()
    f.publish(f.upload())
    f.manual()
    f.decide('chen')
    summary='/jobs/'+f.job['id']+'/reason-summary'
    f.decide('liu','return',422,other_reason=False)
    f.decide('liu')
    f.decide('li','reject',422,other_reason=False)
    f.decide('li')
    action=dict(kind='failed',at=timepoint(),note='测试原因')
    f.act('li','outcome',422,**action)
    f.act('li','outcome',422,**dict(action,note=' ',other_reason=True))
    assert view(f,'chen',summary)['total']==0
    old=f.a.copy()
    f.act('li','outcome',**action,other_reason=True,key='failed')
    replay=f.post('li','/applications/'+old['id']+'/outcome',
        dict(action,other_reason=True,rev=old['rev'],round_id=old['round_id']),key='failed')
    assert replay['replayed']
    assert view(f,'chen',summary)['total']==1
