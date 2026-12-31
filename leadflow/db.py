import json, re, sqlite3
from datetime import datetime, timezone

TRANSITIONS = {
    "New": {"Qualifying", "Handed Over", "Opted-out"},
    "Qualifying": {"Scored", "Handed Over", "Opted-out", "Closed"},
    "Scored": {"Qualifying", "Follow-up Sent", "Meeting Proposed", "Nurture", "Handed Over", "Opted-out", "Closed"},
    "Follow-up Sent": {"Qualifying", "Meeting Proposed", "Nurture", "Handed Over", "Opted-out", "Closed"},
    "Meeting Proposed": {"Qualifying", "Meeting Booked", "Handed Over", "Opted-out", "Closed"},
    "Meeting Booked": {"Handed Over", "Opted-out", "Closed"},
    "Nurture": {"Qualifying", "Handed Over", "Opted-out", "Closed"},
    "Handed Over": {"Opted-out", "Closed"},
    "Closed": set(),
    "Opted-out": set(),
}

DDL = """
CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY, source TEXT, email TEXT, phone TEXT, instagram TEXT, name TEXT,
  messages TEXT DEFAULT '[]', fields TEXT DEFAULT '{}', score TEXT, reason TEXT, confidence REAL, status TEXT DEFAULT 'New',
  owner TEXT DEFAULT 'bot', sent_count INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS events(key TEXT PRIMARY KEY, lead_id INTEGER, at TEXT);
CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY, lead_id INTEGER, at TEXT, action TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, lead_id INTEGER, at TEXT, input TEXT, output TEXT,
  decision TEXT, action TEXT, model TEXT, prompt_version TEXT);
CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, lead_id INTEGER, at TEXT, stage TEXT, error TEXT, resolved INTEGER DEFAULT 0);
"""

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def mask(text):
    text = re.sub(r"([\w.+-])[\w.+-]*@", r"\1***@", str(text))
    return re.sub(r"(?<!\d)(\+?\d[\d\s-]{5,}?)(\d{3})(?!\d)", r"******\2", text)

def connect(path="leads.db"):
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.executescript(DDL)
    return con

def log(con, lead_id, action, detail=""):
    con.execute("INSERT INTO activity(lead_id,at,action,detail) VALUES(?,?,?,?)", (lead_id, now(), action, mask(detail)))

def error(con, lead_id, stage, err):
    con.execute("INSERT INTO errors(lead_id,at,stage,error) VALUES(?,?,?,?)", (lead_id, now(), stage, mask(err)[:500]))

def get(con, lead_id):
    return con.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()

def update(con, lead_id, **cols):
    cols["updated_at"] = now()
    cols = {k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in cols.items()}
    con.execute(f"UPDATE leads SET {','.join(k + '=?' for k in cols)} WHERE id=?", (*cols.values(), lead_id))

def set_status(con, lead_id, new):
    old = get(con, lead_id)["status"]
    if old == new:
        return
    if new not in TRANSITIONS[old]:
        raise ValueError(f"illegal status change {old} -> {new}")
    update(con, lead_id, status=new)
    log(con, lead_id, "status", f"{old} -> {new}")

def find_duplicate(con, lead):
    for key in ("email", "phone", "instagram"):
        if lead.get(key):
            row = con.execute(f"SELECT * FROM leads WHERE {key}=?", (lead[key],)).fetchone()
            if row:
                return row
    return None
