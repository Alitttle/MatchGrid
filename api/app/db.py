"""SQLite 持久化：版本迁移、外键、短事务。

- 首次启动初始化空库并写入 schema_version。
- 写请求在短事务内完成：重查授权与 rev → 写业务 → 写审计/幂等回执 → 提交。
- 失败整体回滚，不出现半条业务记录。
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator

SCHEMA_VERSION = 3
V2 = """
ALTER TABLE session ADD COLUMN active_role TEXT;
ALTER TABLE job ADD COLUMN entered TEXT;
UPDATE job SET entered=created_at;
ALTER TABLE review_round ADD COLUMN entered TEXT;
UPDATE review_round SET entered=created_at;
ALTER TABLE audit ADD COLUMN role TEXT;
ALTER TABLE audit ADD COLUMN round_id TEXT;
ALTER TABLE upload ADD COLUMN standard_id TEXT;
ALTER TABLE upload ADD COLUMN job_rev INTEGER;
ALTER TABLE analysis ADD COLUMN rule TEXT;
CREATE TABLE selector_access(job_id TEXT REFERENCES job, account_id TEXT REFERENCES account,
 PRIMARY KEY(job_id,account_id));
CREATE INDEX phone_match ON application(job_id,phone) WHERE phone!='';
CREATE INDEX email_match ON application(job_id,email) WHERE email!='';
CREATE INDEX audit_job ON audit(job_id,application_id,at);
CREATE INDEX applications_by_job ON application(job_id);
CREATE INDEX decisions_by_round ON decision(round_id,stage);
UPDATE session SET revoked=1;
UPDATE schema_version SET version=2;
"""
V3 = """
CREATE TABLE score_template (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  score_rule TEXT NOT NULL DEFAULT 'weighted-v1',
  status TEXT NOT NULL CHECK (status IN ('active','archived')),
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE score_template_criterion (
  id TEXT PRIMARY KEY,
  template_id TEXT NOT NULL REFERENCES score_template(id),
  seq INTEGER NOT NULL,
  label TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('required','bonus')),
  group_no INTEGER NOT NULL,
  logic TEXT NOT NULL CHECK (logic IN ('and','or')),
  weight REAL
);
CREATE TABLE app_setting (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_by TEXT,
  updated_at TEXT
);
INSERT INTO score_template (id,name,description,score_rule,status,created_by,created_at,updated_at)
VALUES ('tpl-process-engineer','生产工艺工程师 · 参考模板',
  '演示用参考模板；应用到岗位标准后须经理审核，不直接修改已生效标准。',
  'weighted-v1','active','system',
  strftime('%Y-%m-%dT%H:%M:%f','now'), strftime('%Y-%m-%dT%H:%M:%f','now'));
INSERT INTO score_template_criterion (id,template_id,seq,label,kind,group_no,logic,weight) VALUES
 ('tpl-process-c1','tpl-process-engineer',1,'3 年及以上制造业或生产技术经验','required',1,'or',40),
 ('tpl-process-c2','tpl-process-engineer',2,'主导过产线新产品导入或接入工艺','required',1,'or',60);
UPDATE schema_version SET version=3;
"""

SCHEMA = """
CREATE TABLE org (
  id TEXT PRIMARY KEY,
  parent_id TEXT,
  name TEXT NOT NULL
);
CREATE TABLE account (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES org(id),
  name TEXT NOT NULL,
  username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE grant_role (
  id TEXT PRIMARY KEY,
  account_id TEXT NOT NULL REFERENCES account(id),
  org_id TEXT NOT NULL REFERENCES org(id),
  role TEXT NOT NULL CHECK (role IN ('dept','selector','specialist','manager','admin')),
  valid_to TEXT,
  UNIQUE (account_id, org_id, role)
);
CREATE TABLE session (
  id TEXT PRIMARY KEY,
  account_id TEXT NOT NULL REFERENCES account(id),
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  revoked INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE job (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL REFERENCES org(id),
  owner_id TEXT NOT NULL REFERENCES account(id),
  title TEXT NOT NULL,
  headcount INTEGER,
  jd TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('draft','pending_assign','clarifying','pending_dept','pending_spec','recruiting','closed')),
  active_standard_id TEXT,
  rev INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  closed_at TEXT
);
CREATE TABLE assignment (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES job(id),
  account_id TEXT NOT NULL REFERENCES account(id),
  assigned_by TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX one_active_assignment ON assignment(job_id, account_id) WHERE active = 1;
CREATE TABLE standard (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES job(id),
  version INTEGER NOT NULL,
  jd TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','active','superseded')),
  dept_confirmed_by TEXT,
  dept_confirmed_at TEXT,
  spec_confirmed_by TEXT,
  spec_confirmed_at TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (job_id, version)
);
CREATE TABLE criterion (
  id TEXT PRIMARY KEY,
  standard_id TEXT NOT NULL REFERENCES standard(id),
  seq INTEGER NOT NULL,
  label TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('required','bonus')),
  group_no INTEGER NOT NULL,
  logic TEXT NOT NULL CHECK (logic IN ('and','or')),
  weight REAL
);
CREATE TABLE exchange (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES job(id),
  standard_id TEXT NOT NULL REFERENCES standard(id),
  actor_id TEXT NOT NULL REFERENCES account(id),
  action TEXT NOT NULL CHECK (action IN ('ask','reply','request_confirm','confirm','return')),
  content TEXT NOT NULL,
  ref_id TEXT,
  resolved INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE application (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES job(id),
  name TEXT NOT NULL,
  phone TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT '',
  rev INTEGER NOT NULL DEFAULT 0,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE resume (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES application(id),
  version INTEGER NOT NULL,
  file_name TEXT NOT NULL,
  storage_key TEXT UNIQUE NOT NULL,
  size INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  has_text INTEGER NOT NULL,
  source TEXT NOT NULL DEFAULT '',
  uploaded_by TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  UNIQUE (application_id, version)
);
CREATE TABLE upload (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES job(id),
  uploader_id TEXT NOT NULL,
  storage_key TEXT NOT NULL,
  file_name TEXT,
  size INTEGER,
  sha256 TEXT,
  has_text INTEGER,
  name TEXT, phone TEXT, email TEXT, source TEXT,
  status TEXT NOT NULL CHECK (status IN ('pending','confirmed','cancelled','expired')),
  matches TEXT,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE TABLE review_round (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES application(id),
  round_no INTEGER NOT NULL,
  standard_id TEXT NOT NULL REFERENCES standard(id),
  resume_id TEXT NOT NULL REFERENCES resume(id),
  status TEXT NOT NULL CHECK (status IN ('pending_specialist','pending_manager','need_supplement','pending_dept','pending_arrange','tracking','stopped','finished')),
  supplement_question TEXT,
  first_delivered_at TEXT,
  delivered_at TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (application_id, round_no)
);
CREATE TABLE analysis (
  id TEXT PRIMARY KEY,
  round_id TEXT NOT NULL REFERENCES review_round(id),
  attempt INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('running','success','failed','expired')),
  raw_score REAL,
  reason TEXT, gaps TEXT,
  model_ref TEXT, failure_kind TEXT,
  started_at TEXT, finished_at TEXT, deadline_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE evidence (
  id TEXT PRIMARY KEY,
  analysis_id TEXT NOT NULL REFERENCES analysis(id),
  criterion_id TEXT NOT NULL REFERENCES criterion(id),
  finding TEXT NOT NULL CHECK (finding IN ('met','unmet','unknown')),
  quote TEXT, location TEXT, gap TEXT
);
CREATE TABLE manual (
  id TEXT PRIMARY KEY,
  round_id TEXT NOT NULL REFERENCES review_round(id),
  analysis_id TEXT,
  facts TEXT NOT NULL,
  items TEXT NOT NULL,
  unknowns TEXT, gaps TEXT, opinion TEXT,
  author_id TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE correction (
  id TEXT PRIMARY KEY,
  analysis_id TEXT NOT NULL REFERENCES analysis(id),
  author_id TEXT NOT NULL,
  proposed REAL NOT NULL,
  reason TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending','adopted','rejected','expired')),
  reviewer_id TEXT, review_opinion TEXT, reviewed_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE decision (
  id TEXT PRIMARY KEY,
  round_id TEXT NOT NULL REFERENCES review_round(id),
  actor_id TEXT NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('specialist','manager','dept')),
  action TEXT NOT NULL,
  opinion TEXT,
  snapshot TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE outcome (
  id TEXT PRIMARY KEY,
  application_id TEXT NOT NULL REFERENCES application(id),
  round_id TEXT,
  actor_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('arranged','passed','failed','withdrew','offered','accepted','declined','expected','onboarded','no_show')),
  occurred_at TEXT NOT NULL,
  recorded_at TEXT NOT NULL,
  detail TEXT,
  previous_id TEXT
);
CREATE TABLE audit (
  id TEXT PRIMARY KEY,
  job_id TEXT,
  application_id TEXT,
  actor_id TEXT NOT NULL,
  actor_name TEXT,
  target_type TEXT NOT NULL,
  target_ref TEXT NOT NULL,
  action TEXT NOT NULL,
  before_ref TEXT, after_ref TEXT,
  result TEXT NOT NULL DEFAULT 'ok',
  at TEXT NOT NULL
);
CREATE TABLE receipt (
  id TEXT PRIMARY KEY,
  actor_id TEXT NOT NULL,
  action TEXT NOT NULL,
  request_key TEXT NOT NULL,
  params_hash TEXT NOT NULL,
  response TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (actor_id, action, request_key)
);
"""

_local = threading.local()


def connect(db_path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path) -> None:
    conn = connect(db_path)
    try:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
        ).fetchone()
        if row is None:
            conn.executescript("BEGIN IMMEDIATE;"+SCHEMA+
                "CREATE TABLE schema_version (version INTEGER NOT NULL); INSERT INTO schema_version VALUES(1);"+V2+V3+"COMMIT;")
        else:
            version = conn.execute("SELECT MAX(version) v FROM schema_version").fetchone()["v"]
            if version == 1:
                conn.executescript("BEGIN IMMEDIATE;"+V2+V3+"COMMIT;")
            elif version == 2:
                conn.executescript("BEGIN IMMEDIATE;"+V3+"COMMIT;")
            elif version != SCHEMA_VERSION:
                raise RuntimeError(f"不支持的数据库版本: {version}")
        from .platform_schema import install
        install(conn)
    finally:
        conn.close()


@contextmanager
def tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """短事务：提交或整体回滚。"""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def one(conn: sqlite3.Connection, sql: str, args=()) -> sqlite3.Row | None:
    return conn.execute(sql, args).fetchone()


def all_(conn: sqlite3.Connection, sql: str, args=()) -> list[sqlite3.Row]:
    return conn.execute(sql, args).fetchall()
