from flask import Blueprint, jsonify, g, make_response
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db, one
from auth import login_required, current_user, issue_token, COOKIE, USER_SQL
import utils
from utils import ApiError

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _token_response(user_id, status=200):
    db = get_db()
    row = one(db, "SELECT id,role FROM users WHERE id=?", (user_id,))
    token = issue_token(row["id"], row["role"])
    resp = make_response(jsonify({"token": token, "user": one(db, USER_SQL, (user_id,))}), status)
    resp.set_cookie(COOKIE, token, httponly=True, samesite="Lax", max_age=12 * 3600)
    return resp


@bp.post("/register")
def register():
    d = utils.body()
    name = utils.text(d, "name", max_len=100)
    mail = utils.email(d)
    pw = utils.password(d)
    phone = utils.text(d, "phone", required=False, max_len=20)
    enrollment = utils.text(d, "enrollment_no", required=False, max_len=30)
    db = get_db()
    if one(db, "SELECT id FROM users WHERE email=?", (mail,)):
        raise ApiError("An account with this email already exists", 409)
    cur = db.execute("INSERT INTO users(name,email,password_hash,role,phone,enrollment_no) VALUES(?,?,?,'student',?,?)",
                     (name, mail, generate_password_hash(pw), phone, enrollment))
    return _token_response(cur.lastrowid, 201)


@bp.post("/login")
def login():
    d = utils.body()
    mail = utils.email(d)
    user = one(get_db(), "SELECT * FROM users WHERE email=?", (mail,))
    if not user or not check_password_hash(user["password_hash"], str(d.get("password") or "")):
        raise ApiError("Incorrect email or password", 401)
    if user["status"] == "Pending":
        raise ApiError("This examiner account is awaiting admin approval and credentials.", 403)
    if user["status"] != "Active":
        raise ApiError("This account is inactive. Contact the admin.", 403)
    return _token_response(user["id"])


@bp.post("/logout")
def logout():
    resp = make_response(jsonify({"ok": True}))
    resp.delete_cookie(COOKIE)
    return resp


@bp.get("/me")
def me():
    u = current_user()
    if not u or u["status"] != "Active":
        raise ApiError("Not logged in", 401)
    return jsonify(u)


@bp.put("/profile")
@login_required()
def update_profile():
    d = utils.body()
    db = get_db()
    me_id = g.user["id"]
    db.execute("UPDATE users SET name=?,phone=?,enrollment_no=? WHERE id=?",
               (utils.text(d, "name", max_len=100), utils.text(d, "phone", required=False, max_len=20),
                utils.text(d, "enrollment_no", required=False, max_len=30), me_id))
    if g.user["role"] == "examiner":
        db.execute("UPDATE examiner_profiles SET department=?, designation=?, contact_details=? WHERE examiner_id=?",
                   (utils.text(d, "department", required=False, max_len=100), utils.text(d, "designation", required=False, max_len=100),
                    utils.text(d, "phone", required=False, max_len=20), me_id))
    if d.get("new_password"):
        row = one(db, "SELECT password_hash FROM users WHERE id=?", (me_id,))
        if not check_password_hash(row["password_hash"], str(d.get("current_password") or "")):
            raise ApiError("Current password is incorrect")
        db.execute("UPDATE users SET password_hash=? WHERE id=?",
                   (generate_password_hash(utils.password(d, "new_password")), me_id))
    return jsonify(current_user())
