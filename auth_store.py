"""Local authentication storage. Never accesses business records."""
from pathlib import Path
from contextlib import contextmanager
import os,sqlite3,json,time

def auth_dir():
    return Path(os.environ.get('WDI_AUTH_DIR',str(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'WDIAnalytics'/'auth')))
def enabled():
    p=auth_dir()/'activation.json'
    return p.exists() and json.loads(p.read_text(encoding='utf-8')).get('enabled') is True
@contextmanager
def database():
    root=auth_dir();root.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(root/'accounts.sqlite3',timeout=15)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON');con.execute('PRAGMA busy_timeout=15000')
    try:
        with con:
            con.execute("BEGIN IMMEDIATE")
            yield con
    finally:con.close()
def initialize():
    with database() as c:
        c.executescript("""
CREATE TABLE IF NOT EXISTS roles(name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS role_permissions(role TEXT REFERENCES roles(name),permission TEXT,PRIMARY KEY(role,permission));
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE COLLATE NOCASE NOT NULL,password_hash TEXT NOT NULL,role TEXT REFERENCES roles(name),active INTEGER NOT NULL DEFAULT 1,must_change INTEGER NOT NULL DEFAULT 1,version INTEGER NOT NULL DEFAULT 1,created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS overrides(user_id INTEGER REFERENCES users(id),permission TEXT,allowed INTEGER NOT NULL CHECK(allowed IN (0,1)),PRIMARY KEY(user_id,permission));
CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),version INTEGER,created REAL,last_seen REAL,expires REAL);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY,username TEXT,at REAL,success INTEGER);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at REAL,actor TEXT,event TEXT,target TEXT,details TEXT);
""")
def log(c,actor,event,target='',details=None):
    c.execute('INSERT INTO audit(at,actor,event,target,details) VALUES(?,?,?,?,?)',(time.time(),str(actor),event,str(target),json.dumps(details or {},ensure_ascii=False)))
