"""同一轮的摘要必须与详情一致，且查询次数不随单个岗位的简历数线性增长。"""
from api.app import queries
from .test_flow import db, flow, pdf
from .test_jobs import view
from .test_review import prepare


def same_summary(f, who):
    line, = view(f, who)['applications']
    detail = view(f, who, '/applications/'+line['id'])
    assert {k:v for k,v in line.items() if k!='reminded'} == {
        k:detail[k] for k in line if k!='reminded'}
    assert not {'rounds','files','outcomes','history','snapshot','opinion'}.intersection(line)
    return line


def test_board_query_count(flow):
    f = flow
    f.begin()
    user = dict(id='chen', role='specialist', roles=['specialist'], org_id='m', org='制造部')

    def profile(size):
        statements = []
        with db() as c:
            c.set_trace_callback(statements.append)
            board = queries.board(c, user)
            c.set_trace_callback(None)
        assert board['total'] == len(board['applications']) == size
        assert not any('FROM evidence' in sql for sql in statements)
        return len(statements)

    f.publish(f.upload())
    count = profile(1)
    for i in range(12):
        f.publish(f.upload(name=f'测试{i}', data=pdf(f'process {i}')))
    assert profile(13) == count
    for who in ('liu','wang','li','zhao'):
        assert not view(f, who)['applications']


def test_board_hidden_versions_and_scores(flow):
    f = flow
    prepare(f, True)
    assert f.analyze()['raw_score'] == 10
    f.act('chen','correct',score=66,reason='补充相关项目')
    f.decide('chen')
    assert same_summary(f, 'liu')['score'] == 10
    change = view(f, 'liu', '/applications/'+f.a['id'])['rounds'][0]['corrections'][0]
    f.act('liu','resolve',choice='adopted',correction_id=change['id'],opinion='同意')
    assert same_summary(f, 'chen')['score'] == 66
    assert not view(f, 'li')['applications']
    f.decide('liu')
    first = same_summary(f, 'li')
    assert first['score'] == 66
    f.decide('li','return',opinion='请补充项目职责')
    f.act('chen','supplement',opinion='补充项目材料')
    # 当前未再次送达，部门必须仍读上一次已送达的评分。
    with db() as c:
        c.execute("UPDATE correction SET proposed=77 WHERE id=?", (change['id'],))
    assert same_summary(f, 'li')['score'] == 66
    assert same_summary(f, 'liu')['score'] == 77
    f.decide('liu')
    assert same_summary(f, 'li')['score'] == 77
    f.decide('li','reject',opinion='职责不匹配')
    f.publish(f.upload(phone='123',data=pdf('new version')), f.a['id'])
    assert same_summary(f, 'chen')['file_version'] == 2
    for who in ('li','liu'):
        old = same_summary(f, who)
        assert old['file_version'] == 1 and not old['current'] and not old['todo']


def test_board_manual_assistance_and_outcomes(flow):
    f = flow
    prepare(f)
    f.manual()
    assert same_summary(f, 'chen')['analysis_status'] == '人工核验'
    f.decide('chen')
    f.decide('liu')
    assert same_summary(f, 'li')['gaps']
    f.decide('li')
    f.act('li','assist')
    active = same_summary(f, 'chen')
    assert active['assist'] and active['todo']
    assert not same_summary(f, 'liu')['todo']
    assert len(active['handlers']) == len(set(active['handlers']))
