import os, sqlite3, tempfile
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parent.parent
DATA_DIR=Path(os.environ.get("MECHWORKS_DATA_DIR", ROOT/"data"))
DB_PATH=DATA_DIR/"mechworks.sqlite3"

SCHEMA = [
"""CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('admin','technician','viewer')), created_at TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS equipment(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, asset_tag TEXT UNIQUE, category TEXT,
 location TEXT, purchase_date TEXT, status TEXT NOT NULL CHECK(status IN ('Operational','Under maintenance','Out of service')),
 notes TEXT, created_at TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS technicians(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, specialty TEXT, phone TEXT, email TEXT)""",
"""CREATE TABLE IF NOT EXISTS maintenance(
 id INTEGER PRIMARY KEY, equipment_id INTEGER NOT NULL REFERENCES equipment(id),
 task TEXT NOT NULL, due_date TEXT NOT NULL, interval_days INTEGER NOT NULL DEFAULT 0 CHECK(interval_days>=0),
 status TEXT NOT NULL CHECK(status IN ('Scheduled','In progress','Completed')))""",
"""CREATE TABLE IF NOT EXISTS work_orders(
 id INTEGER PRIMARY KEY, equipment_id INTEGER REFERENCES equipment(id), title TEXT NOT NULL,
 description TEXT, technician_id INTEGER REFERENCES technicians(id), priority TEXT NOT NULL,
 status TEXT NOT NULL, cost REAL NOT NULL DEFAULT 0 CHECK(cost>=0), created_at TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS parts(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, sku TEXT UNIQUE, quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity>=0),
 reorder_level INTEGER NOT NULL DEFAULT 0 CHECK(reorder_level>=0), unit_cost REAL NOT NULL DEFAULT 0 CHECK(unit_cost>=0))""",
"""CREATE TABLE IF NOT EXISTS stock_movements(
 id INTEGER PRIMARY KEY, part_id INTEGER NOT NULL REFERENCES parts(id), delta INTEGER NOT NULL,
 note TEXT, movement_date TEXT NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS audit_log(
 id INTEGER PRIMARY KEY, username TEXT NOT NULL, action TEXT NOT NULL, entity TEXT NOT NULL,
 entity_id INTEGER, created_at TEXT NOT NULL)"""
]

def connect():
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(DB_PATH,timeout=15)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn

def init_db():
    with connect() as c:
        for sql in SCHEMA: c.execute(sql)
        c.execute("CREATE INDEX IF NOT EXISTS idx_maintenance_due ON maintenance(due_date,status)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_work_status ON work_orders(status)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_movements_part ON stock_movements(part_id)")

def query(sql,params=()):
    c=connect()
    try: return [dict(r) for r in c.execute(sql,params).fetchall()]
    finally: c.close()

def execute(sql,params=()):
    c=connect()
    try:
        cur=c.execute(sql,params)
        c.commit()
        return cur.lastrowid
    finally: c.close()

def audit(username,action,entity,entity_id=None):
    execute("INSERT INTO audit_log(username,action,entity,entity_id,created_at) VALUES(?,?,?,?,?)",
            (username,action,entity,entity_id,datetime.now(timezone.utc).isoformat()))

def backup_bytes():
    init_db()
    import io
    target=sqlite3.connect(":memory:")
    source=connect()
    try: source.backup(target)
    finally: source.close()
    raw=target.serialize()
    target.close()
    return io.BytesIO(raw)

def restore_db(raw):
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(suffix=".sqlite3",dir=DATA_DIR)
    os.close(fd)
    try:
        with open(tmp,"wb") as f: f.write(raw)
        check=sqlite3.connect(tmp)
        result=check.execute("PRAGMA integrity_check").fetchone()[0]
        fk=check.execute("PRAGMA foreign_key_check").fetchall()
        if result!="ok" or fk:
            check.close()
            raise ValueError("Backup failed SQLite integrity checks.")
        dest=connect()
        try:
            check.backup(dest)
            dest.commit()
        finally:
            dest.close()
            check.close()
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
