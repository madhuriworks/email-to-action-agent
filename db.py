import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "audit_trail.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            email_id TEXT PRIMARY KEY,
            sender TEXT,
            subject TEXT,
            intent TEXT,
            confidence REAL,
            reasoning TEXT,
            action TEXT,
            action_summary TEXT,
            action_details TEXT,
            timestamp TEXT
        )
    """)
    conn.commit()
    conn.close()


def reset_db():
    conn = get_conn()
    conn.execute("DELETE FROM audit_log")
    conn.commit()
    conn.close()


def insert_record(email, classification, action_result):
    conn = get_conn()
    conn.execute(
        """INSERT OR REPLACE INTO audit_log
           (email_id, sender, subject, intent, confidence, reasoning, action, action_summary, action_details, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            email["id"], email["sender"], email["subject"],
            classification["intent"], classification["confidence"], classification["reasoning"],
            action_result["action"], action_result["summary"], json.dumps(action_result["details"]),
            email["timestamp"],
        ),
    )
    conn.commit()
    conn.close()


def all_records():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM audit_log ORDER BY timestamp ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]
