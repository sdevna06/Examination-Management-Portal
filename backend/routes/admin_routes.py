from flask import Blueprint, jsonify, request, g
import secrets
from werkzeug.security import generate_password_hash
from db import get_db, rows, one, transaction
from auth import login_required
from notify import add_notification, send_email
import cache
import stats
import utils
from utils import ApiError

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
admin_only = login_required("admin")

EXAM_TYPES = ("Viva", "Practical", "Project Demo", "Assessment")
STATUSES = ("Draft", "Slot Creation", "Booking Open", "Closed", "Completed")
# allowed admin transitions (open/close windows)
TRANSITIONS = {
    "Draft": ("Slot Creation",),
    "Slot Creation": ("Draft", "Booking Open", "Closed"),
    "Booking Open": ("Slot Creation", "Closed"),
    "Closed": ("Booking Open", "Slot Creation"),
    "Completed": (),
}


@bp.get("/stats")
@admin_only
def get_stats():
    db = get_db()
    return jsonify({"totals": stats.totals(db), "charts": stats.charts(db)})


# ---------------------------------------------------------------- courses
@bp.get("/courses")
@admin_only
def courses():
    q, qid = _idq()
    return jsonify(rows(get_db(), """SELECT c.*, (SELECT COUNT(*) FROM exams e WHERE e.course_id=c.id) exam_count
        FROM courses c WHERE c.code LIKE ? OR c.name LIKE ? OR c.id=? ORDER BY c.id DESC""", (q, q, qid)))


def _course_fields(d):
    status = utils.text(d, "status", required=False, default="Active")
    if status not in ("Active", "Inactive"):
        raise ApiError("Status must be Active or Inactive")
    return (utils.text(d, "code", max_len=20).upper(), utils.text(d, "name", max_len=120),
            utils.text(d, "description", required=False, max_len=1000),
            utils.number(d, "credits", 0, 30, integer=True, required=False) or 0, status)


@bp.post("/courses")
@admin_only
def create_course():
    f = _course_fields(utils.body())
    db = get_db()
    if one(db, "SELECT id FROM courses WHERE code=?", (f[0],)):
        raise ApiError("A course with this code already exists", 409)
    cur = db.execute("INSERT INTO courses(code,name,description,credits,status) VALUES(?,?,?,?,?)", f)
    cache.invalidate_exam()
    return jsonify(one(db, "SELECT * FROM courses WHERE id=?", (cur.lastrowid,))), 201


@bp.put("/courses/<int:cid>")
@admin_only
def update_course(cid):
    f = _course_fields(utils.body())
    db = get_db()
    if not one(db, "SELECT id FROM courses WHERE id=?", (cid,)):
        raise ApiError("Course not found", 404)
    if one(db, "SELECT id FROM courses WHERE code=? AND id!=?", (f[0], cid)):
        raise ApiError("A course with this code already exists", 409)
    db.execute("UPDATE courses SET code=?,name=?,description=?,credits=?,status=? WHERE id=?", (*f, cid))
    cache.invalidate_exam()
    return jsonify({"ok": True})


@bp.delete("/courses/<int:cid>")
@admin_only
def delete_course(cid):
    db = get_db()
    if one(db, "SELECT id FROM exams WHERE course_id=?", (cid,)):
        raise ApiError("This course has examinations. Set it to Inactive instead of deleting it.")
    db.execute("DELETE FROM courses WHERE id=?", (cid,))
    return jsonify({"ok": True})


# ---------------------------------------------------------------- exams
EXAM_SELECT = """SELECT e.*, c.code course_code, c.name course_name,
  (SELECT COUNT(*) FROM slots s WHERE s.exam_id=e.id) slot_count,
  (SELECT COUNT(*) FROM bookings b WHERE b.exam_id=e.id AND b.status!='Cancelled') booking_count
  FROM exams e JOIN courses c ON c.id=e.course_id"""


@bp.get("/exams")
@admin_only
def exams():
    q, qid = _idq()
    sql, args = EXAM_SELECT + " WHERE (e.name LIKE ? OR c.name LIKE ? OR c.code LIKE ? OR e.id=?)", [q, q, q, qid]
    for col, key in (("e.status", "status"), ("e.exam_type", "exam_type"), ("e.course_id", "course_id")):
        if request.args.get(key):
            sql += f" AND {col}=?"
            args.append(request.args[key])
    return jsonify(rows(get_db(), sql + " ORDER BY e.id DESC", args))


def _exam_fields(d):
    db = get_db()
    course_id = utils.number(d, "course_id", integer=True)
    if not one(db, "SELECT id FROM courses WHERE id=? AND status='Active'", (course_id,)):
        raise ApiError("Choose an active course")
    etype = utils.text(d, "exam_type")
    if etype not in EXAM_TYPES:
        raise ApiError("Invalid examination type")
    dates = {k: utils.date_str(d, k, required=False) for k in
             ("slot_create_start", "slot_create_end", "booking_start", "booking_end")}
    for a, b, label in (("slot_create_start", "slot_create_end", "Slot creation"),
                        ("booking_start", "booking_end", "Booking")):
        if dates[a] and dates[b] and dates[b] < dates[a]:
            raise ApiError(f"{label} end date must not be before its start date")
    return {"course_id": course_id, "name": utils.text(d, "name", max_len=150), "exam_type": etype,
            "duration": utils.number(d, "duration", 5, 600, integer=True),
            "max_marks": utils.number(d, "max_marks", 1, 1000, integer=True),
            "instructions": utils.text(d, "instructions", required=False, max_len=2000), **dates}


def _set_examiners(db, exam_id, ids):
    ids = [int(i) for i in (ids or [])]
    for i in ids:
        if not one(db, "SELECT id FROM users WHERE id=? AND role='examiner' AND status='Active'", (i,)):
            raise ApiError("Invalid examiner selected")
    db.execute("DELETE FROM exam_examiners WHERE exam_id=?", (exam_id,))
    for i in ids:
        db.execute("INSERT INTO exam_examiners VALUES(?,?)", (exam_id, i))


@bp.post("/exams")
@admin_only
def create_exam():
    d = utils.body()
    f = _exam_fields(d)
    db = get_db()
    with transaction(db):
        cur = db.execute("""INSERT INTO exams(course_id,name,exam_type,duration,max_marks,instructions,
            slot_create_start,slot_create_end,booking_start,booking_end) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                         (f["course_id"], f["name"], f["exam_type"], f["duration"], f["max_marks"], f["instructions"],
                          f["slot_create_start"], f["slot_create_end"], f["booking_start"], f["booking_end"]))
        _set_examiners(db, cur.lastrowid, d.get("examiner_ids"))
    cache.invalidate_exam()
    return jsonify({"id": cur.lastrowid}), 201


@bp.get("/exams/<int:eid>")
@admin_only
def exam_detail(eid):
    db = get_db()
    e = one(db, EXAM_SELECT + " WHERE e.id=?", (eid,))
    if not e:
        raise ApiError("Examination not found", 404)
    e["examiners"] = rows(db, "SELECT u.id,u.name,u.email FROM exam_examiners x JOIN users u ON u.id=x.examiner_id WHERE x.exam_id=?", (eid,))
    e["rubrics"] = rows(db, "SELECT * FROM rubrics WHERE exam_id=? ORDER BY id", (eid,))
    return jsonify(e)


@bp.put("/exams/<int:eid>")
@admin_only
def update_exam(eid):
    d = utils.body()
    f = _exam_fields(d)
    db = get_db()
    if not one(db, "SELECT id FROM exams WHERE id=?", (eid,)):
        raise ApiError("Examination not found", 404)
    with transaction(db):
        db.execute("""UPDATE exams SET course_id=?,name=?,exam_type=?,duration=?,max_marks=?,instructions=?,
            slot_create_start=?,slot_create_end=?,booking_start=?,booking_end=? WHERE id=?""",
                   (f["course_id"], f["name"], f["exam_type"], f["duration"], f["max_marks"], f["instructions"],
                    f["slot_create_start"], f["slot_create_end"], f["booking_start"], f["booking_end"], eid))
        if "examiner_ids" in d:
            _set_examiners(db, eid, d["examiner_ids"])
    cache.invalidate_exam(eid)
    return jsonify({"ok": True})


@bp.delete("/exams/<int:eid>")
@admin_only
def delete_exam(eid):
    db = get_db()
    if one(db, "SELECT id FROM slots WHERE exam_id=?", (eid,)):
        raise ApiError("This examination already has slots. Close it instead of deleting it.")
    db.execute("DELETE FROM exams WHERE id=?", (eid,))
    cache.invalidate_exam(eid)
    return jsonify({"ok": True})


@bp.post("/exams/<int:eid>/status")
@admin_only
def exam_status(eid):
    """Open / close examiner slot creation and student booking by moving the exam status."""
    new = utils.text(utils.body(), "status")
    db = get_db()
    e = one(db, "SELECT * FROM exams WHERE id=?", (eid,))
    if not e:
        raise ApiError("Examination not found", 404)
    if new not in STATUSES or new not in TRANSITIONS[e["status"]]:
        raise ApiError(f"Cannot move an examination from {e['status']} to {new}")
    if new == "Slot Creation" and not one(db, "SELECT 1 FROM exam_examiners WHERE exam_id=?", (eid,)):
        raise ApiError("Assign at least one examiner before opening slot creation")
    if new == "Booking Open" and not one(db, "SELECT 1 FROM slots WHERE exam_id=? AND status='Available'", (eid,)):
        raise ApiError("There are no available slots to open for booking")
    db.execute("UPDATE exams SET status=? WHERE id=?", (new, eid))
    cache.invalidate_exam(eid)
    return jsonify({"ok": True, "status": new})


@bp.post("/exams/<int:eid>/publish")
@admin_only
def publish_results(eid):
    db = get_db()
    e = one(db, "SELECT * FROM exams WHERE id=?", (eid,))
    if not e:
        raise ApiError("Examination not found", 404)
    pending = one(db, """SELECT COUNT(*) c FROM bookings b LEFT JOIN evaluations ev ON ev.booking_id=b.id
        WHERE b.exam_id=? AND b.status!='Cancelled' AND ev.id IS NULL""", (eid,))["c"]
    if pending:
        raise ApiError(f"{pending} booked student(s) are still not evaluated")
    students = rows(db, """SELECT u.id,u.name,u.email,ev.total_marks FROM evaluations ev
        JOIN bookings b ON b.id=ev.booking_id JOIN users u ON u.id=ev.student_id WHERE b.exam_id=?""", (eid,))
    with transaction(db):
        db.execute("UPDATE exams SET results_published=1 WHERE id=?", (eid,))
        for s in students:
            add_notification(db, s["id"], f"Results published for {e['name']}", "result")
    for s in students:
        try:
            send_email(s["email"], f"Results published: {e['name']}",
                       f"<p>Hi {s['name']},</p><p>Your result for <b>{e['name']}</b> is now available. "
                       f"You scored <b>{s['total_marks']}/{e['max_marks']}</b>. Log in to see feedback.</p>")
        except Exception as ex:  # mail failure must not block publishing
            print("mail error", ex)
    cache.invalidate_exam(eid)
    return jsonify({"ok": True, "notified": len(students)})


# ---------------------------------------------------------------- rubrics
def _rubric_fields(d):
    return (utils.text(d, "criterion", max_len=120), utils.number(d, "max_marks", 0.5, 1000),
            utils.number(d, "weightage", 0.1, 100, required=False) or 1,
            utils.text(d, "description", required=False, max_len=500))


@bp.get("/exams/<int:eid>/rubrics")
@admin_only
def get_rubrics(eid):
    return jsonify(rows(get_db(), "SELECT * FROM rubrics WHERE exam_id=? ORDER BY id", (eid,)))


@bp.post("/exams/<int:eid>/rubrics")
@admin_only
def add_rubric(eid):
    f = _rubric_fields(utils.body())
    db = get_db()
    if not one(db, "SELECT id FROM exams WHERE id=?", (eid,)):
        raise ApiError("Examination not found", 404)
    if one(db, "SELECT 1 FROM evaluations ev JOIN bookings b ON b.id=ev.booking_id WHERE b.exam_id=?", (eid,)):
        raise ApiError("Rubric cannot change after evaluation has started")
    db.execute("INSERT INTO rubrics(exam_id,criterion,max_marks,weightage,description) VALUES(?,?,?,?,?)", (eid, *f))
    cache.invalidate_exam(eid)
    return jsonify({"ok": True}), 201


@bp.put("/rubrics/<int:rid>")
@admin_only
def update_rubric(rid):
    f = _rubric_fields(utils.body())
    db = get_db()
    r = one(db, "SELECT * FROM rubrics WHERE id=?", (rid,))
    if not r:
        raise ApiError("Criterion not found", 404)
    if one(db, "SELECT 1 FROM evaluations ev JOIN bookings b ON b.id=ev.booking_id WHERE b.exam_id=?", (r["exam_id"],)):
        raise ApiError("Rubric cannot change after evaluation has started")
    db.execute("UPDATE rubrics SET criterion=?,max_marks=?,weightage=?,description=? WHERE id=?", (*f, rid))
    cache.invalidate_exam(r["exam_id"])
    return jsonify({"ok": True})


@bp.delete("/rubrics/<int:rid>")
@admin_only
def delete_rubric(rid):
    db = get_db()
    r = one(db, "SELECT * FROM rubrics WHERE id=?", (rid,))
    if not r:
        raise ApiError("Criterion not found", 404)
    if one(db, "SELECT 1 FROM evaluations ev JOIN bookings b ON b.id=ev.booking_id WHERE b.exam_id=?", (r["exam_id"],)):
        raise ApiError("Rubric cannot change after evaluation has started")
    db.execute("DELETE FROM rubrics WHERE id=?", (rid,))
    cache.invalidate_exam(r["exam_id"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------- examiners & students
def _idq():
    """Numeric search text also matches record IDs."""
    q = request.args.get("q", "").strip()
    return f"%{q}%", (int(q) if q.isdigit() else -1)


def _people(role):
    like, qid = _idq()
    db = get_db()
    if role == "examiner":
        return rows(db, """SELECT u.id,u.name,u.email,p.contact_details phone,p.department,p.designation,p.employee_id,p.status,
            p.approved_at,u.created_at FROM users u JOIN examiner_profiles p ON p.examiner_id=u.id
            WHERE u.role='examiner' AND (u.name LIKE ? OR u.email LIKE ? OR IFNULL(p.department,'') LIKE ?
            OR IFNULL(p.employee_id,'') LIKE ? OR u.id=?) ORDER BY u.id DESC""", (like, like, like, like, qid))
    return rows(db, """SELECT id,name,email,phone,enrollment_no,status,created_at FROM users
        WHERE role='student' AND (name LIKE ? OR email LIKE ? OR IFNULL(enrollment_no,'') LIKE ? OR id=?) ORDER BY id DESC""",
                (like, like, like, qid))


@bp.get("/examiners")
@admin_only
def examiners():
    return jsonify(_people("examiner"))


@bp.get("/students")
@admin_only
def students():
    return jsonify(_people("student"))


def _set_status(db, uid, status):
    """users.status gates login; examiner_profiles.status mirrors it."""
    db.execute("UPDATE users SET status=? WHERE id=?", (status, uid))
    db.execute("UPDATE examiner_profiles SET status=? WHERE examiner_id=?", (status, uid))


@bp.post("/examiners")
@admin_only
def add_examiner():
    """Creates a PENDING examiner. Credentials are generated and emailed on approval."""
    d = utils.body()
    mail = utils.email(d)
    db = get_db()
    if one(db, "SELECT id FROM users WHERE email=?", (mail,)):
        raise ApiError("An account with this email already exists", 409)
    with transaction(db):
        uid = db.execute("INSERT INTO users(name,email,password_hash,role,status) VALUES(?,?,?, 'examiner','Pending')",
                         (utils.text(d, "name", max_len=100), mail, generate_password_hash(secrets.token_urlsafe(24)))).lastrowid
        db.execute("INSERT INTO examiner_profiles(examiner_id,employee_id,department,designation,contact_details,status) VALUES(?,?,?,?,?,'Pending')",
                   (uid, utils.text(d, "employee_id", required=False, max_len=30), utils.text(d, "department", required=False, max_len=100),
                    utils.text(d, "designation", required=False, max_len=100), utils.text(d, "phone", required=False, max_len=20)))
    return jsonify({"id": uid}), 201


@bp.post("/examiners/<int:uid>/approve")
@admin_only
def approve_examiner(uid):
    """Approve a pending examiner (or resend credentials): generates a temporary password and emails it."""
    db = get_db()
    u = one(db, "SELECT u.* FROM users u JOIN examiner_profiles p ON p.examiner_id=u.id WHERE u.id=? AND u.role='examiner'", (uid,))
    if not u:
        raise ApiError("Examiner not found", 404)
    if u["status"] == "Inactive":
        raise ApiError("Activate this examiner before sending credentials")
    temp = secrets.token_urlsafe(8)
    with transaction(db):
        db.execute("UPDATE users SET password_hash=?, status='Active' WHERE id=?", (generate_password_hash(temp), uid))
        db.execute("UPDATE examiner_profiles SET status='Active', approved_at=COALESCE(approved_at, datetime('now')), credentials_sent_at=datetime('now') WHERE examiner_id=?", (uid,))
    mode = send_email(u["email"], "Your Examination Portal examiner account",
                      f"<p>Hello {u['name']},</p><p>The admin approved your examiner account.</p>"
                      f"<p><b>Login email:</b> {u['email']}<br><b>Temporary password:</b> {temp}</p>"
                      "<p>Please log in and change your password from the Profile page.</p>")
    out = {"ok": True, "mail_mode": mode}
    if mode == "outbox":  # no SMTP configured (local demo): show the credentials to the admin
        out["temp_password"] = temp
    return jsonify(out)


@bp.put("/users/<int:uid>")
@admin_only
def update_user(uid):
    d = utils.body()
    db = get_db()
    u = one(db, "SELECT * FROM users WHERE id=? AND role IN ('examiner','student')", (uid,))
    if not u:
        raise ApiError("User not found", 404)
    status = utils.text(d, "status", required=False, default=u["status"])
    if status not in ("Active", "Inactive"):
        raise ApiError("Status must be Active or Inactive")
    if u["status"] == "Pending":
        raise ApiError("Approve this examiner first (this sends their credentials)")
    with transaction(db):
        db.execute("UPDATE users SET name=?,phone=? WHERE id=?",
                   (utils.text(d, "name", max_len=100), utils.text(d, "phone", required=False, max_len=20), uid))
        _set_status(db, uid, status)
        if u["role"] == "examiner":
            db.execute("UPDATE examiner_profiles SET department=?,designation=?,employee_id=?,contact_details=? WHERE examiner_id=?",
                       (utils.text(d, "department", required=False, max_len=100), utils.text(d, "designation", required=False, max_len=100),
                        utils.text(d, "employee_id", required=False, max_len=30), utils.text(d, "phone", required=False, max_len=20), uid))
        if d.get("password"):
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(utils.password(d)), uid))
    return jsonify({"ok": True})


# ---------------------------------------------------------------- slots & bookings
SLOT_SELECT = """SELECT s.*, e.name exam_name, e.status exam_status, u.name examiner_name,
  (s.capacity - s.available_seats) booked FROM slots s JOIN exams e ON e.id=s.exam_id
  JOIN users u ON u.id=s.examiner_id"""


@bp.get("/slots")
@admin_only
def all_slots():
    sql, args = SLOT_SELECT + " WHERE 1=1", []
    for col, key in (("s.exam_id", "exam_id"), ("s.examiner_id", "examiner_id"), ("s.status", "status")):
        if request.args.get(key):
            sql += f" AND {col}=?"
            args.append(request.args[key])
    return jsonify(rows(get_db(), sql + " ORDER BY s.date DESC, s.start_time", args))


def _overlap(db, examiner_id, date, start, end, exclude=None):
    return one(db, """SELECT id FROM slots WHERE examiner_id=? AND date=? AND status!='Cancelled'
        AND start_time < ? AND end_time > ? AND id != ?""", (examiner_id, date, end, start, exclude or 0))


@bp.put("/slots/<int:sid>/reschedule")
@admin_only
def reschedule_slot(sid):
    """Exceptional reschedule of a slot (date/time); booked students are notified."""
    d = utils.body()
    date, start, end = utils.date_str(d, "date"), utils.time_str(d, "start_time"), utils.time_str(d, "end_time")
    if end <= start:
        raise ApiError("End time must be after start time")
    db = get_db()
    s = one(db, "SELECT * FROM slots WHERE id=?", (sid,))
    if not s or s["status"] in ("Cancelled", "Completed"):
        raise ApiError("Slot not found or no longer editable", 404)
    if _overlap(db, s["examiner_id"], date, start, end, sid):
        raise ApiError("The examiner already has a slot that overlaps this time")
    with transaction(db):
        db.execute("UPDATE slots SET date=?,start_time=?,end_time=? WHERE id=?", (date, start, end, sid))
        for b in rows(db, "SELECT student_id FROM bookings WHERE slot_id=? AND status='Booked'", (sid,)):
            add_notification(db, b["student_id"], f"Your exam slot was rescheduled to {date} {start}-{end}", "warning")
    cache.invalidate_exam(s["exam_id"])
    return jsonify({"ok": True})


@bp.put("/slots/<int:sid>/examiner")
@admin_only
def change_examiner(sid):
    eid = utils.number(utils.body(), "examiner_id", integer=True)
    db = get_db()
    s = one(db, "SELECT * FROM slots WHERE id=?", (sid,))
    if not s or s["status"] in ("Cancelled", "Completed"):
        raise ApiError("Slot not found or no longer editable", 404)
    if not one(db, "SELECT 1 FROM exam_examiners x JOIN users u ON u.id=x.examiner_id WHERE x.exam_id=? AND x.examiner_id=? AND u.status='Active'", (s["exam_id"], eid)):
        raise ApiError("That examiner is not assigned to this examination")
    if _overlap(db, eid, s["date"], s["start_time"], s["end_time"], sid):
        raise ApiError("The new examiner has an overlapping slot")
    with transaction(db):
        db.execute("UPDATE slots SET examiner_id=? WHERE id=?", (eid, sid))
        for b in rows(db, "SELECT student_id FROM bookings WHERE slot_id=? AND status='Booked'", (sid,)):
            add_notification(db, b["student_id"], "The examiner for your slot has changed", "warning")
    cache.invalidate_exam(s["exam_id"])
    return jsonify({"ok": True})


BOOKING_SELECT = """SELECT b.id,b.status,b.booking_date,b.exam_id,b.slot_id,u.id student_id,u.name student_name,u.email student_email,
  e.name exam_name,c.name course_name,s.date,s.start_time,s.end_time,x.name examiner_name,s.examiner_id,
  ev.total_marks,e.max_marks,e.results_published
  FROM bookings b JOIN users u ON u.id=b.student_id JOIN slots s ON s.id=b.slot_id
  JOIN exams e ON e.id=b.exam_id JOIN courses c ON c.id=e.course_id JOIN users x ON x.id=s.examiner_id
  LEFT JOIN evaluations ev ON ev.booking_id=b.id"""


@bp.get("/bookings")
@admin_only
def all_bookings():
    q, qid = _idq()
    sql = BOOKING_SELECT + " WHERE (u.name LIKE ? OR u.email LIKE ? OR e.name LIKE ? OR x.name LIKE ? OR b.id=? OR u.id=?)"
    args = [q, q, q, q, qid, qid]
    for col, key in (("b.status", "status"), ("b.exam_id", "exam_id")):
        if request.args.get(key):
            sql += f" AND {col}=?"
            args.append(request.args[key])
    return jsonify(rows(get_db(), sql + " ORDER BY b.id DESC", args))


@bp.post("/bookings/<int:bid>/reschedule")
@admin_only
def reschedule_booking(bid):
    """Move a student to another slot (also reassigns to another examiner)."""
    new_slot = utils.number(utils.body(), "slot_id", integer=True)
    db = get_db()
    with transaction(db):
        b = one(db, "SELECT * FROM bookings WHERE id=?", (bid,))
        if not b or b["status"] != "Booked":
            raise ApiError("Only active bookings can be rescheduled")
        s = one(db, "SELECT * FROM slots WHERE id=?", (new_slot,))
        if not s or s["exam_id"] != b["exam_id"]:
            raise ApiError("Choose a slot of the same examination")
        if s["id"] == b["slot_id"]:
            raise ApiError("Student is already in this slot")
        if s["status"] != "Available" or s["available_seats"] < 1:
            raise ApiError("That slot is full or unavailable")
        if one(db, "SELECT 1 FROM evaluations WHERE booking_id=?", (bid,)):
            raise ApiError("This student is already evaluated")
        old = b["slot_id"]
        db.execute("UPDATE bookings SET slot_id=? WHERE id=?", (new_slot, bid))
        db.execute("UPDATE slots SET available_seats=available_seats-1, status=CASE WHEN available_seats-1=0 THEN 'Full' ELSE status END WHERE id=?", (new_slot,))
        db.execute("UPDATE slots SET available_seats=available_seats+1, status='Available' WHERE id=? AND status IN ('Full','Available')", (old,))
        add_notification(db, b["student_id"], f"Your booking was moved to {s['date']} {s['start_time']}", "warning")
    cache.invalidate_exam(b["exam_id"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------- search / reports
@bp.get("/search")
@admin_only
def search():
    q = request.args.get("q", "").strip()
    if not q:
        raise ApiError("Type a name or ID to search")
    like, qid, db = f"%{q}%", (int(q) if q.isdigit() else -1), get_db()
    if len(q) < 2 and qid < 0:
        raise ApiError("Type at least 2 characters to search")
    return jsonify({
        "students": rows(db, "SELECT id,name,email,enrollment_no,status FROM users WHERE role='student' AND (name LIKE ? OR email LIKE ? OR IFNULL(enrollment_no,'') LIKE ? OR id=?) LIMIT 20", (like, like, like, qid)),
        "examiners": rows(db, """SELECT u.id,u.name,u.email,p.department,p.employee_id,p.status FROM users u JOIN examiner_profiles p ON p.examiner_id=u.id
            WHERE u.name LIKE ? OR u.email LIKE ? OR IFNULL(p.department,'') LIKE ? OR IFNULL(p.employee_id,'') LIKE ? OR u.id=? LIMIT 20""", (like, like, like, like, qid)),
        "exams": rows(db, EXAM_SELECT + " WHERE e.name LIKE ? OR c.name LIKE ? OR c.code LIKE ? OR e.id=? LIMIT 20", (like, like, like, qid)),
        "bookings": rows(db, BOOKING_SELECT + " WHERE u.name LIKE ? OR u.email LIKE ? OR e.name LIKE ? OR b.id=? ORDER BY b.id DESC LIMIT 20", (like, like, like, qid)),
    })


@bp.get("/reports")
@admin_only
def reports():
    import datetime
    db = get_db()
    today = datetime.date.today()
    start = today.replace(day=1).isoformat()
    return jsonify({"month_start": start, "month_report": stats.period_report(db, start, today.isoformat()),
                    "exam_summary": rows(db, """SELECT e.name, e.status, e.max_marks,
        COUNT(b.id) bookings, COUNT(ev.id) evaluated, ROUND(AVG(ev.total_marks),2) avg_marks
        FROM exams e LEFT JOIN bookings b ON b.exam_id=e.id AND b.status!='Cancelled'
        LEFT JOIN evaluations ev ON ev.booking_id=b.id GROUP BY e.id ORDER BY e.id DESC"""),
                    "summary": stats.result_summary(db), "pass_fail": stats.pass_fail(db),
                    "monthly_participation": stats.monthly_participation(db), **stats.charts(db)})


@bp.post("/reports/monthly")
@admin_only
def trigger_monthly():
    """Lets the admin trigger the monthly report job on demand (for demos)."""
    import tasks
    if cache.redis_available():
        tasks.monthly_report.delay()
        return jsonify({"ok": True, "message": "Monthly report job queued"})
    import threading
    threading.Thread(target=tasks.monthly_report, daemon=True).start()
    return jsonify({"ok": True, "message": "Redis is offline, report is running locally"})
