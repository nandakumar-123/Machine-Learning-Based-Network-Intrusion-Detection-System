import sqlite3
import os

DB_PATH = "backend/models/intrusion_logs.db"

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Drop old table to force schema update for the new feature
    c.execute("DROP TABLE IF EXISTS logs")
    c.execute('''CREATE TABLE logs
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  timestamp TEXT,
                  ip TEXT,
                  country TEXT,
                  traffic_level INTEGER,
                  request_rate REAL,
                  port_scan INTEGER,
                  decision TEXT,
                  raw_state TEXT)''')
    conn.commit()
    conn.close()

def log_decision(data):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO logs (timestamp, ip, country, traffic_level, request_rate, port_scan, decision, raw_state) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
              (data['timestamp'], data['ip'], data.get('country', 'Unknown'), data['traffic_level'], data['request_rate'], data['port_scan'], data['decision'], data.get('raw_state', '')))
    log_id = c.lastrowid
    conn.commit()
    conn.close()
    return log_id

def get_logs(limit=100):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]
