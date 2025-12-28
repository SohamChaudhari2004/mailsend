import sqlite3
import os
from typing import List, Dict, Any
from dotenv import load_dotenv
load_dotenv() 
DB_FILE = os.path.join(os.path.dirname(__file__), 'mail_sender.db')

def get_conn():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS lists (
      id TEXT PRIMARY KEY,
      created_at INTEGER,
      count INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS recipients (
      list_id TEXT,
      email TEXT,
      name TEXT
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
      id TEXT PRIMARY KEY,
      list_id TEXT,
      subject TEXT,
      html TEXT,
      status TEXT,
      created_at INTEGER,
      finished_at INTEGER,
      total INTEGER,
      sent INTEGER,
      error TEXT
    )
    """)
    conn.commit()
    conn.close()

def save_list(list_id: str, recipients: List[Dict[str, str]], created_at: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO lists(id, created_at, count) VALUES (?, ?, ?)",
                (list_id, created_at, len(recipients)))
    cur.executemany("INSERT INTO recipients(list_id, email, name) VALUES (?, ?, ?)",
                    [(list_id, r['email'], r.get('name','')) for r in recipients])
    conn.commit()
    conn.close()

def get_list_recipients(list_id: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT email, name FROM recipients WHERE list_id = ?", (list_id,))
    rows = cur.fetchall()
    conn.close()
    return [{'email': r['email'], 'name': r['name']} for r in rows]

def create_job(job: Dict[str, Any]):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
      INSERT INTO jobs(id, list_id, subject, html, status, created_at, total, sent)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (job['id'], job['list_id'], job['subject'], job['html'], job['status'],
          job['created_at'], job['total'], job.get('sent', 0)))
    conn.commit()
    conn.close()

def update_job(id: str, **fields):
    conn = get_conn()
    cur = conn.cursor()
    set_clause = ", ".join([f"{k} = ?" for k in fields.keys()])
    params = list(fields.values()) + [id]
    cur.execute(f"UPDATE jobs SET {set_clause} WHERE id = ?", params)
    conn.commit()
    conn.close()

def get_job(id: str):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM jobs WHERE id = ?", (id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def list_jobs():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM jobs ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]