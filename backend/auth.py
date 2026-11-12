"""JWT authentication + role based access control.

The token is read from `Authorization: Bearer <jwt>` (used by the Vue app) or from the
HttpOnly `emp_token` cookie (lets plain download links such as CSV/scorecard work).
"""
from functools import wraps
from flask import request, g
import config
import jwt_utils
from db import get_db, one
from utils import ApiError

COOKIE = "emp_token"
USER_SQL = """SELECT u.id,u.name,u.email,u.role,u.phone,u.enrollment_no,u.status,p.department,p.designation,p.employee_id
    FROM users u LEFT JOIN examiner_profiles p ON p.examiner_id=u.id WHERE u.id=?"""


def issue_token(user_id, role):
    return jwt_utils.encode({"sub": user_id, "role": role}, config.SECRET_KEY, hours=12)


def _token():
    h = request.headers.get("Authorization", "")
    if h.startswith("Bearer "):
        return h[7:].strip()
    return request.cookies.get(COOKIE)


def current_user(required=False):
    tok = _token()
    if not tok:
        if required:
            raise ApiError("Please log in to continue", 401)
        return None
    try:
        payload = jwt_utils.decode(tok, config.SECRET_KEY)
    except ApiError:
        if required:
            raise
        return None
    return one(get_db(), USER_SQL, (payload["sub"],))


def login_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            user = current_user(required=True)
            if not user:
                raise ApiError("Please log in to continue", 401)
            if user["status"] != "Active":
                raise ApiError("This account is not active", 403)
            if roles and user["role"] not in roles:
                raise ApiError("You do not have access to this resource", 403)
            g.user = user
            return fn(*a, **kw)
        return wrapper
    return deco
