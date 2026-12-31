"""按决定/面试事件冻结标准条目，汇总与明细共享可见范围。"""
import json
from .domain import get, need, field, rows, insert, round_visibility, forbidden
from .common import criteria_of

ACTIONS = {('specialist','reject'):'不选送', ('manager','return'):'退回补充',
           ('dept','reject'):'不选择', ('selector','failed'):'面试未通过'}


def record(c,r,event,stage,action,data):
    if (stage,action) not in ACTIONS:
        return None
    field(data,'note' if action=='failed' else 'opinion','原因说明')
    ids=data.get('reason_ids',[])
    other=data.get('other_reason',False)
    need(type(other) is bool and isinstance(ids,list) and all(isinstance(i,str) for i in ids)
         and len(ids)==len(set(ids)) and (ids or other),'至少选择一条岗位要求或其他原因','reason_ids')
    st=get(c,'standard',r['standard_id'])
    choices={x['id']:x for x in criteria_of(c,st['id'])}
    need(all(i in choices for i in ids),'所选要求与本轮标准不一致','reason_ids')
    items=[{k:choices[i][k] for k in ('id','label','kind')} for i in ids]
    if other:
        items.append(dict(id='other',label='其他原因'))
    return insert(c,'reason_event',event_id=event,round_id=r['id'],standard_id=st['id'],
                  version=st['version'],items=json.dumps(items,ensure_ascii=False))


def labels(c,event):
    value=c.execute('SELECT items FROM reason_event WHERE event_id=?',(event,)).fetchone()
    return [i['label'] for i in json.loads(value[0])] if value else ['未记录']


def report(c,u,j,details,version,action,item,page):
    anonymous=u['role']=='dept'
    if anonymous and (details or j['owner_id']!=u['id']):
        raise forbidden()
    # 仅按应聘轮次关联历史，不能用岗位最新标准替代。
    allowed='1' if anonymous else round_visibility(u)
    data=rows(c,f"""WITH events AS (
      SELECT id,round_id,actor_id,stage,action,opinion,created_at at,rowid seq FROM decision
      WHERE (stage='specialist' AND action='reject') OR (stage='manager' AND action='return')
            OR (stage='dept' AND action='reject')
      UNION ALL SELECT id,round_id,actor_id,'selector','failed',json_extract(detail,'$.note'),recorded_at,NULL
      FROM outcome WHERE kind='failed')
      SELECT e.*,a.id aid,a.name,s.version,v.items,p.name actor,
       (SELECT MAX(rowid) FROM decision WHERE round_id=r.id AND delivered=1) last_delivery
      FROM events e JOIN review_round r ON r.id=e.round_id JOIN application a ON a.id=r.application_id
      JOIN standard s ON s.id=r.standard_id JOIN account p ON p.id=e.actor_id
      LEFT JOIN reason_event v ON v.event_id=e.id WHERE a.job_id=? AND {allowed} ORDER BY e.at DESC,e.id""",j['id'])
    counts={}
    result=[]
    for x in data:
        label=ACTIONS[x['stage'],x['action']]
        if (version and x['version']!=version) or (action and label!=action):
            continue
        if u['role']=='selector' and x['stage']=='manager' and x['seq']>x['last_delivery']:
            continue
        entries=json.loads(x['items']) if x['items'] else [dict(id='unknown',label='未记录')]
        if item and not any(i['id']==item for i in entries):
            continue
        for i in entries:
            group=counts.setdefault((x['version'],i['id']),dict(version=x['version'],**i,count=0))
            group['count']+=1
        result.append(dict(id=x['id'],application_id=x['aid'],candidate=x['name'],actor=x['actor'],
                           action=label,opinion=x['opinion'],at=x['at'],version=x['version']))
    if details:
        return dict(total=len(result),records=result[(page-1)*20:page*20])
    return dict(total=len(result),anonymous=anonymous,groups=sorted(counts.values(),key=lambda x:(-x['version'],-x['count'])))
