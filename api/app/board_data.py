"""工作台列表只读摘要。岗位鉴权后才读取轮次，部门只使用最后送达的快照。"""
import json

from .domain import round_visibility, rows


def visible_rounds(c, u, job_id):
    """每份应聘取最新可见轮次。若有尚未送达的新轮，旧轮不能继续操作。"""
    return rows(c, f"""
        WITH allowed AS (
            SELECT r.*, ROW_NUMBER() OVER (PARTITION BY r.application_id ORDER BY r.round_no DESC) AS place
            FROM review_round r JOIN application a ON a.id=r.application_id
            WHERE a.job_id=? AND {round_visibility(u)}
        )
        SELECT r.*, s.priority, s.version, f.version AS file_version,
               NOT EXISTS (SELECT 1 FROM review_round other WHERE other.application_id=r.application_id
                           AND other.round_no>r.round_no) AS is_current
        FROM allowed r JOIN standard s ON s.id=r.standard_id JOIN resume f ON f.id=r.resume_id
        WHERE r.place=1""", job_id)


def _first_by_round(c, sql, ids):
    """调用方按业务优先级排序，后续行不覆盖第一行。"""
    found = {}
    for row in c.execute(sql, ids):
        found.setdefault(row['round_id'], dict(row))
    return found


def _materials(c, role, ids, marks):
    if role == 'selector':
        delivered = c.execute(f"""
            SELECT round_id, snapshot FROM decision
            WHERE round_id IN ({marks}) AND delivered=1 ORDER BY rowid DESC""", ids)
        snapshots = {}
        for row in delivered:
            if row['round_id'] not in snapshots:
                snapshots[row['round_id']] = json.loads(row['snapshot'])
        return snapshots

    analyses = _first_by_round(c, f"""
        SELECT round_id, id, status, raw_score AS adopted_score, gaps FROM analysis
        WHERE round_id IN ({marks}) ORDER BY attempt DESC, rowid""", ids)
    # 每批只查一次修正表。经理仅取待复核标记，列表不读取待定分数、理由或意见。
    statuses = "('adopted','pending')" if role == 'manager' else "('adopted')"
    changes = c.execute(f"""
        SELECT a.round_id, a.id, k.status, CASE WHEN k.status='adopted' THEN k.proposed END AS adopted
        FROM correction k JOIN analysis a ON a.id=k.analysis_id
        WHERE a.round_id IN ({marks}) AND k.status IN {statuses}
        ORDER BY k.reviewed_at DESC, k.rowid""", ids)
    applied = set()
    for change in changes:
        rid = change['round_id']
        analysis = analyses[rid]
        if analysis['id'] != change['id']:
            continue
        if change['status'] == 'pending':
            analysis['pending_review'] = True
        elif rid not in applied:
            analysis['adopted_score'] = change['adopted']
            applied.add(rid)
    manuals = _first_by_round(c, f"""
        SELECT round_id, unknowns FROM manual WHERE round_id IN ({marks})
        ORDER BY created_at DESC, rowid""", ids)
    return {rid: dict(analysis=analyses.get(rid), manual=manuals.get(rid)) for rid in ids}


def summaries(c, u, job_id):
    rounds = visible_rounds(c, u, job_id)
    if not rounds:
        return
    # 限制绑定参数个数，也限制一次从 SQLite 取回的快照数量。
    for start in range(0, len(rounds), 400):
        batch = rounds[start:start+400]
        marks = ','.join('?' for _ in batch)
        aids = [r['application_id'] for r in batch]
        apps = {a['id']: a for a in rows(c, f"SELECT * FROM application WHERE id IN ({marks})", *aids)}
        ids = [r['id'] for r in batch]
        updated = dict(c.execute(f"""
            SELECT round_id, MAX(at) FROM audit WHERE round_id IN ({marks}) GROUP BY round_id""", ids))
        outcomes = _first_by_round(c, f"""
            SELECT o.round_id, o.kind, o.occurred_at FROM outcome o JOIN review_round r ON r.id=o.round_id
            WHERE o.round_id IN ({marks}) AND o.application_id=r.application_id
            ORDER BY (o.kind='arranged'), o.occurred_at DESC, o.recorded_at DESC, o.rowid DESC""", ids)
        materials = _materials(c, u['role'], ids, marks)
        for r in batch:
            rid = r['id']
            yield (apps[r['application_id']], r, materials[rid], updated.get(rid),
                   outcomes.get(rid))


def attach_reminders(c, job_id, items, *, manager=False):
    # 经理刷新后只需知道可催办事项的发送时间。办理人只接收本人待办提醒。
    def relevant(item):
        if item['todo']:
            return True
        if not manager:
            return False
        if item.get('round_id'):
            return item['overdue'] and item['status'] in ('need_supplement','pending_dept','pending_arrange','tracking')
        return item['status'] in ('clarifying','pending_dept','pending_spec')

    todo = [x for x in items if relevant(x)]
    if not todo:
        return
    stamps = {(x[0], x[1]): x[2] for x in c.execute("""
        SELECT round_id, stage, MAX(sent_at) FROM reminder WHERE job_id=? GROUP BY round_id, stage""", (job_id,))}
    for item in todo:
        stamp = stamps.get((item.get('round_id'), item['status']))
        item['reminded'] = stamp if stamp and item['entered'] and stamp >= item['entered'] else None
