"""同一套代码、每家企业独立数据目录。平台扩展独立于招聘核心的 v3 版本。"""
from .ai import DEFAULT_PROMPT
from .security import ts

SQL = """
CREATE TABLE IF NOT EXISTS tenant(
 id TEXT PRIMARY KEY CHECK(id='default'), name TEXT NOT NULL, logo TEXT NOT NULL,
 color TEXT NOT NULL, blocked TEXT NOT NULL, input_rate REAL, output_rate REAL, rev INTEGER NOT NULL);
INSERT OR IGNORE INTO tenant VALUES('default','MatchGrid','','#2563EB','',NULL,NULL,1);
CREATE TABLE IF NOT EXISTS platform_admin(account_id TEXT PRIMARY KEY REFERENCES account(id));
CREATE TABLE IF NOT EXISTS lead(
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL DEFAULT 'default' REFERENCES tenant(id),
 company TEXT NOT NULL, contact TEXT NOT NULL, channel TEXT NOT NULL, scale TEXT NOT NULL,
 needs TEXT NOT NULL, state TEXT NOT NULL DEFAULT '待联系', note TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, client TEXT NOT NULL, request_key TEXT UNIQUE NOT NULL);
CREATE INDEX IF NOT EXISTS lead_limit ON lead(client,created_at);
CREATE TABLE IF NOT EXISTS prompt_revision(
 version INTEGER PRIMARY KEY, tenant_id TEXT NOT NULL DEFAULT 'default' REFERENCES tenant(id),
 body TEXT NOT NULL, model TEXT NOT NULL, note TEXT NOT NULL, author TEXT NOT NULL, created_at TEXT NOT NULL,
 active INTEGER NOT NULL DEFAULT 0, review TEXT NOT NULL DEFAULT '');
CREATE UNIQUE INDEX IF NOT EXISTS prompt_current ON prompt_revision(tenant_id) WHERE active=1;
CREATE TABLE IF NOT EXISTS ai_call(
 analysis_id TEXT PRIMARY KEY REFERENCES analysis(id), tenant_id TEXT NOT NULL DEFAULT 'default' REFERENCES tenant(id),
 prompt_version INTEGER REFERENCES prompt_revision(version), provider TEXT, model TEXT, started_at TEXT,
 input_tokens INTEGER, output_tokens INTEGER, elapsed_ms INTEGER, cost REAL, input_rate REAL,output_rate REAL);
CREATE TABLE IF NOT EXISTS reason_event(
 id TEXT PRIMARY KEY, event_id TEXT NOT NULL UNIQUE, round_id TEXT NOT NULL REFERENCES review_round(id),
 standard_id TEXT NOT NULL REFERENCES standard(id), version INTEGER NOT NULL, items TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reminder(
 id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES job(id), round_id TEXT, sender TEXT NOT NULL,
 stage TEXT NOT NULL, sent_at TEXT NOT NULL);
"""


def install(c):
    c.executescript("BEGIN IMMEDIATE;"+SQL)
    try:
        c.execute("""INSERT OR IGNORE INTO prompt_revision(version,body,model,note,author,created_at,active)
                     VALUES(1,?,'','初始版本，沿用系统模型','系统',?,1)""",(DEFAULT_PROMPT,ts()))
        for table in ('org','job','score_template'):
            if 'tenant_id' not in {x[1] for x in c.execute('PRAGMA table_info('+table+')')}:
                c.execute(f"ALTER TABLE {table} ADD COLUMN tenant_id TEXT NOT NULL DEFAULT 'default' CHECK(tenant_id='default')")
        if 'redline' not in {x[1] for x in c.execute('PRAGMA table_info(criterion)')}:
            c.execute('ALTER TABLE criterion ADD COLUMN redline INTEGER NOT NULL DEFAULT 0')
        # Existing standards keep mandatory manager review until a new version is approved.
        for table, columns in {
            'standard': ['priority INTEGER', 'manager_id TEXT', 'approved_at TEXT', 'return_note TEXT'],
            'review_round': ["direct INTEGER NOT NULL DEFAULT 0", "slot TEXT DEFAULT ''",
                             "assistance INTEGER NOT NULL DEFAULT 0", "dispute TEXT DEFAULT ''"],
            'decision': ["delivered INTEGER NOT NULL DEFAULT 0"]
        }.items():
            present={x[1] for x in c.execute('PRAGMA table_info('+table+')')}
            for definition in columns:
                if definition.split()[0] not in present:
                    c.execute(f'ALTER TABLE {table} ADD COLUMN {definition}')
                    if table=='decision':
                        c.execute("UPDATE decision SET delivered=1 WHERE stage='manager' AND action='approve'")
        if 'time_source' not in {x[1] for x in c.execute('PRAGMA table_info(review_round)')}:
            c.execute("ALTER TABLE review_round ADD COLUMN time_source TEXT DEFAULT 'state'")
            from .waiting import backfill
            backfill(c)
            counts=dict(c.execute("SELECT time_source,count(*) FROM review_round GROUP BY time_source"))
            print('阶段时间迁移', {k:counts.get(k,0) for k in ('state','audit','unknown')})
        from . import duplicates
        duplicates.install(c)
        c.commit()
    except Exception:
        c.rollback()
        raise
