"""Celery application + beat schedule.

Worker : celery -A celery_app.celery worker --loglevel=info -P solo
Beat   : celery -A celery_app.celery beat --loglevel=info
"""
from celery import Celery
from celery.schedules import crontab
import config

celery = Celery("emp", broker=config.REDIS_URL, backend=config.REDIS_URL, include=["tasks"])
celery.conf.update(
    timezone="Asia/Kolkata",
    enable_utc=False,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "daily-exam-reminder": {
            "task": "tasks.daily_reminders",
            "schedule": crontab(hour=config.REMINDER_HOUR, minute=config.REMINDER_MINUTE),
        },
        "monthly-exam-report": {
            "task": "tasks.monthly_report",
            "schedule": crontab(day_of_month=1, hour=7, minute=0),
        },
    },
)
