import os
import sqlite3
from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    """Return a per-request SQLite connection with row dictionary access."""
    if "db" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        parent_dir = os.path.dirname(os.path.abspath(db_path))
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)

        g.db = sqlite3.connect(
            db_path,
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    """Close the per-request database connection if opened."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create tables if they do not exist and seed the default Chief Warden."""
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS wardens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            block TEXT NOT NULL,
            mobile_number TEXT NOT NULL,
            address TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_number TEXT NOT NULL UNIQUE,
            course TEXT NOT NULL,
            branch TEXT NOT NULL,
            student_class TEXT NOT NULL,
            year TEXT NOT NULL DEFAULT '1st Year',
            section TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            address TEXT NOT NULL DEFAULT '',
            parent_phone TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS chief_wardens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            mobile_number TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS outpass_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            outpass_code TEXT UNIQUE,
            student_id INTEGER NOT NULL,
            warden_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            roll_number TEXT NOT NULL,
            student_address TEXT NOT NULL DEFAULT '',
            course TEXT NOT NULL,
            branch TEXT NOT NULL,
            student_class TEXT NOT NULL,
            year TEXT NOT NULL,
            section TEXT NOT NULL,
            reason TEXT NOT NULL,
            from_date TEXT NOT NULL,
            to_date TEXT NOT NULL,
            parent_phone TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Approved', 'Rejected')),
            warden_remarks TEXT NOT NULL DEFAULT '',
            approved_by_warden_name TEXT NOT NULL DEFAULT '',
            applied_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            decision_at TEXT,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (warden_id) REFERENCES wardens(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS email_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            outpass_request_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            recipient_email TEXT NOT NULL,
            subject TEXT NOT NULL,
            body_text TEXT NOT NULL,
            body_html TEXT NOT NULL,
            delivery_status TEXT NOT NULL,
            error_message TEXT NOT NULL DEFAULT '',
            sent_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (outpass_request_id) REFERENCES outpass_requests(id) ON DELETE CASCADE,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS warden_email_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            outpass_request_id INTEGER NOT NULL,
            warden_id INTEGER NOT NULL,
            recipient_email TEXT NOT NULL,
            subject TEXT NOT NULL,
            body_text TEXT NOT NULL,
            body_html TEXT NOT NULL,
            delivery_status TEXT NOT NULL,
            error_message TEXT NOT NULL DEFAULT '',
            sent_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (outpass_request_id) REFERENCES outpass_requests(id) ON DELETE CASCADE,
            FOREIGN KEY (warden_id) REFERENCES wardens(id) ON DELETE CASCADE
        );
        """
    )

    student_columns = {
        row["name"] for row in db.execute("PRAGMA table_info(students)").fetchall()
    }
    if "address" not in student_columns:
        db.execute("ALTER TABLE students ADD COLUMN address TEXT NOT NULL DEFAULT ''")

    request_columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(outpass_requests)").fetchall()
    }
    if "student_address" not in request_columns:
        db.execute(
            "ALTER TABLE outpass_requests ADD COLUMN student_address TEXT NOT NULL DEFAULT ''"
        )

    chief_email = (current_app.config.get("DEFAULT_CHIEF_EMAIL") or "").strip().lower()
    chief_password = current_app.config.get("DEFAULT_CHIEF_PASSWORD") or ""
    chief_name = current_app.config.get("DEFAULT_CHIEF_NAME") or "Chief Warden"

    if chief_email and chief_password:
        existing_chief = db.execute(
            "SELECT id FROM chief_wardens WHERE email = ?",
            (chief_email,),
        ).fetchone()
        if not existing_chief:
            db.execute(
                """
                INSERT INTO chief_wardens (name, email, password_hash, mobile_number)
                VALUES (?, ?, ?, ?)
                """,
                (
                    chief_name,
                    chief_email,
                    generate_password_hash(chief_password),
                    "9000000000",
                ),
            )
    db.commit()
