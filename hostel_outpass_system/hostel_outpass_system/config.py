import os


class Config:
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SECRET_KEY = os.environ.get("SECRET_KEY", "hostel-outpass-dev-secret-key-change-me")
    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", os.path.join(BASE_DIR, "hostel_outpass.db")
    )

    # Chief Warden registration access code (for adding additional chief wardens)
    CHIEF_WARDEN_ACCESS_CODE = os.environ.get("CHIEF_WARDEN_ACCESS_CODE", "CHIEF2026")

    # Default seeded Chief Warden account
    DEFAULT_CHIEF_NAME = os.environ.get("DEFAULT_CHIEF_NAME", "Dr. Chief Warden")
    DEFAULT_CHIEF_EMAIL = os.environ.get("DEFAULT_CHIEF_EMAIL", "chiefwarden@hostel.edu")
    DEFAULT_CHIEF_PASSWORD = os.environ.get("DEFAULT_CHIEF_PASSWORD", "ChiefWarden@123")

    # Optional SMTP email settings (leave SMTP_HOST empty to log emails in DB & console)
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
    MAIL_FROM = os.environ.get("MAIL_FROM", "hostel-outpass@hostel.edu")