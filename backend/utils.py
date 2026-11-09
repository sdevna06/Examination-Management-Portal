import re
from datetime import datetime, date


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def body():
    from flask import request
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Request body must be JSON")
    return data


def _label(key):
    return key.replace("_", " ").capitalize()


def text(data, key, required=True, max_len=255, default=""):
    v = data.get(key)
    v = ("" if v is None else str(v)).strip()
    if required and not v:
        raise ApiError(f"{_label(key)} is required")
    if len(v) > max_len:
        raise ApiError(f"{_label(key)} is too long")
    return v or default


def number(data, key, minimum=None, maximum=None, integer=False, required=True):
    v = data.get(key)
    if v in (None, ""):
        if required:
            raise ApiError(f"{_label(key)} is required")
        return None
    try:
        v = int(v) if integer else float(v)
    except (TypeError, ValueError):
        raise ApiError(f"{_label(key)} must be a number")
    if minimum is not None and v < minimum:
        raise ApiError(f"{_label(key)} must be at least {minimum}")
    if maximum is not None and v > maximum:
        raise ApiError(f"{_label(key)} must be at most {maximum}")
    return v


def date_str(data, key, required=True):
    v = text(data, key, required)
    if not v:
        return None
    try:
        datetime.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise ApiError(f"{_label(key)} must be a date (YYYY-MM-DD)")
    return v


def time_str(data, key):
    v = text(data, key)
    try:
        datetime.strptime(v, "%H:%M")
    except ValueError:
        raise ApiError(f"{_label(key)} must be a time (HH:MM)")
    return v


def email(data, key="email"):
    v = text(data, key).lower()
    if not EMAIL_RE.match(v):
        raise ApiError("Enter a valid email address")
    return v


def password(data, key="password"):
    v = str(data.get(key) or "")
    if len(v) < 6:
        raise ApiError("Password must be at least 6 characters")
    return v


def today():
    return date.today().isoformat()