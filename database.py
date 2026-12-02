import sqlite3
import os
import hashlib
import secrets
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'portal.db')

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at DATETIME,
                FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS projects (
                project_id TEXT PRIMARY KEY,
                project_name TEXT NOT NULL,
                client_name TEXT NOT NULL,
                project_type TEXT NOT NULL,
                status TEXT NOT NULL,
                last_reviewed_at DATETIME,
                comments TEXT
            );

            CREATE TABLE IF NOT EXISTS documents (
                document_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT,
                original_filename TEXT NOT NULL,
                stored_path TEXT UNIQUE NOT NULL,
                category TEXT NOT NULL,
                extracted_text TEXT,
                uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS status_history (
                history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT,
                previous_status TEXT,
                new_status TEXT NOT NULL,
                changed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                actor_id INTEGER,
                FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS review_history (
                review_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT,
                reviewed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                reviewed_status TEXT,
                actor_id INTEGER,
                notes TEXT,
                FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS system_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            -- Append-Only Triggers
            CREATE TRIGGER IF NOT EXISTS status_history_no_update BEFORE UPDATE ON status_history BEGIN SELECT RAISE(ABORT, 'Status history is append-only.'); END;
            CREATE TRIGGER IF NOT EXISTS status_history_no_delete BEFORE DELETE ON status_history BEGIN SELECT RAISE(ABORT, 'Status history is append-only.'); END;
            CREATE TRIGGER IF NOT EXISTS review_history_no_update BEFORE UPDATE ON review_history BEGIN SELECT RAISE(ABORT, 'Review history is append-only.'); END;
            CREATE TRIGGER IF NOT EXISTS review_history_no_delete BEFORE DELETE ON review_history BEGIN SELECT RAISE(ABORT, 'Review history is append-only.'); END;
        """)

        # Migration helpers for existing databases
        try:
            conn.execute("ALTER TABLE documents ADD COLUMN uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP")
        except sqlite3.OperationalError:
            pass

        try:
            conn.execute("ALTER TABLE projects ADD COLUMN comments TEXT")
        except sqlite3.OperationalError:
            pass

        conn.execute("""
            UPDATE projects
            SET status = CASE
                WHEN LOWER(REPLACE(TRIM(status), '-', ' ')) = 'completed' THEN 'Completed'
                WHEN LOWER(REPLACE(TRIM(status), '-', ' ')) IN ('in progress', 'pending approval', 'review') THEN 'In progress'
                WHEN LOWER(REPLACE(TRIM(status), '-', ' ')) IN ('not started', 'planning') THEN 'Not started'
                WHEN LOWER(REPLACE(TRIM(status), '-', ' ')) = 'on hold' THEN 'On hold'
                ELSE 'Not started'
            END
            WHERE status NOT IN ('Completed', 'In progress', 'Not started', 'On hold')
        """)

        # Seed Demo User: admin / password123
        admin = conn.execute("SELECT user_id FROM users WHERE username = 'admin'").fetchone()
        if not admin:
            salt = secrets.token_hex(16)
            hashed = hashlib.pbkdf2_hmac('sha256', b'password123', salt.encode(), 100000).hex()
            conn.execute(
                "INSERT INTO users (full_name, username, password_hash, salt) VALUES (?, ?, ?, ?)",
                ("Administrator", "admin", hashed, salt)
            )

        # Ensure realistic industrial seed projects exist if fewer than 6 projects exist
        proj_count = conn.execute("SELECT COUNT(*) as c FROM projects").fetchone()['c']
        if proj_count < 6:
            sample_projects = [
                ('EP-2026-001', 'LT Panel 800A - Main Plant Block A', 'Alpha Engineering Pvt Ltd', 'LT Panel', 'In progress', "datetime('now', '-3 days')", 'Primary incomer for Main Plant Block A.'),
                ('EP-2026-002', '400A MCC Panel - Press Shop', 'Alpha Engineering Pvt Ltd', 'MCC Panel', 'In progress', "datetime('now', '-27 days')", 'Motor Control Center for mechanical press line.'),
                ('EP-2026-003', 'APFC Panel 300 kVAr - Substation 2', 'Alpha Engineering Pvt Ltd', 'APFC Panel', 'Completed', "datetime('now', '-51 days')", 'Automatic Power Factor Correction capacitor banks.'),
                ('EP-2026-004', '400A MCC Panel - Machining Line 1', 'Bharat Auto Components', 'MCC Panel', 'In progress', "datetime('now', '-10 days')", 'Variable frequency drive automated machining feeds.'),
                ('EP-2026-005', 'Distribution Panel - Paint Shop', 'Bharat Auto Components', 'Distribution Panel', 'On hold', "datetime('now', '-38 days')", 'Hazardous area lighting and distribution board.'),
                ('EP-2026-006', 'PCC Panel 1600A - Main Incomer', 'Bharat Auto Components', 'PCC Panel', 'Not started', None, 'Power Control Center panel layout.')
            ]
            for pid, pname, cname, ptype, pstatus, prev_dt, pcomments in sample_projects:
                existing = conn.execute("SELECT project_id FROM projects WHERE project_id = ?", (pid,)).fetchone()
                if not existing:
                    if prev_dt:
                        conn.execute(f"INSERT INTO projects (project_id, project_name, client_name, project_type, status, last_reviewed_at, comments) VALUES (?, ?, ?, ?, ?, {prev_dt}, ?)",
                                     (pid, pname, cname, ptype, pstatus, pcomments))
                    else:
                        conn.execute("INSERT INTO projects (project_id, project_name, client_name, project_type, status, last_reviewed_at, comments) VALUES (?, ?, ?, ?, ?, NULL, ?)",
                                     (pid, pname, cname, ptype, pstatus, pcomments))

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
