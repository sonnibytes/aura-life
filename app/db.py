import sqlite3, json
from pathlib import Path
DB = Path("aura.sqlite")

def conn():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS feedback(
        id INTEGER PRIMARY KEY,
        date TEXT, task_id TEXT, block_start TEXT, block_type TEXT,
        outcome INTEGER, notes TEXT
    )""")
    return c


def insert_feedback(rec: dict):
    c = conn()
    c.execute("INSERT INTO feedback(date,task_id,block_start,block_type,outcome,notes) VALUES (?,?,?,?,?,?)",
              (rec["date"], rec["task_id"], rec["block_start"], rec["block_type"], rec["outcome"], rec.get("notes","")))
    c.commit()
    c.close()