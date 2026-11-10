"""Central configuration. Everything can be overridden with environment variables."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SECRET_KEY = os.getenv("EMP_SECRET_KEY", "change-me-in-production")
DB_PATH = os.getenv("EMP_DB_PATH", os.path.join(BASE_DIR, "emp.db"))
EXPORT_DIR = os.path.join(BASE_DIR, "exports")
REPORT_DIR = os.path.join(BASE_DIR, "reports")
OUTBOX_DIR = os.path.join(BASE_DIR, "outbox")

# Admin (single, created programmatically)
ADMIN_EMAIL = os.getenv("EMP_ADMIN_EMAIL", "admin@emp.com")
ADMIN_PASSWORD = os.getenv("EMP_ADMIN_PASSWORD", "Admin@123")
ADMIN_NAME = "System Admin"

# Redis (cache + Celery broker/backend)
REDIS_URL = os.getenv("EMP_REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL_EXAMS = 60      # seconds
CACHE_TTL_RUBRICS = 300
CACHE_TTL_SCHEDULE = 30

# Mail (optional). If EMP_SMTP_HOST is empty, mails are written to backend/outbox/ instead.
SMTP_HOST = os.getenv("EMP_SMTP_HOST", "")
SMTP_PORT = int(os.getenv("EMP_SMTP_PORT", "587"))
SMTP_USER = os.getenv("EMP_SMTP_USER", "")
SMTP_PASSWORD = os.getenv("EMP_SMTP_PASSWORD", "")
MAIL_FROM = os.getenv("EMP_MAIL_FROM", "no-reply@emp.local")

# Google Chat webhook (optional). If empty, reminders are logged to the console only.
GCHAT_WEBHOOK_URL = os.getenv("EMP_GCHAT_WEBHOOK", "")

# Celery schedule (Asia/Kolkata)
REMINDER_HOUR = int(os.getenv("EMP_REMINDER_HOUR", "8"))
REMINDER_MINUTE = int(os.getenv("EMP_REMINDER_MINUTE", "0"))
