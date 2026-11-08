from flask import Blueprint, jsonify, g
from db import get_db, rows, one, transaction
from auth import login_required
from notify import add_notification
import cache
import utils
from utils import ApiError

bp = Blueprint("examiner", __name__, url_prefix="/api/examiner")
examiner_only = login_required("examiner")


def _assigned_exam(db, eid):
    e = one(db, """SELECT e.*, c.name course_name, c.code course_code FROM exams e
        JOIN exam_examiners x ON x.exam_id=e.id JOIN courses c ON c.id=e.course_id
        WHERE e.id=? AND x.examiner_id=?""", (eid, g.user["id"]))
    if not e:
        raise ApiError("You are not assigned to this examination", 403)
    return e


@bp.get("/dashboard")
@examiner_only
def dashboard():
    db, me = get_db(), g.user["id"]
    c = lambda sql: one(db, sql, (me,))["c"]
    return jsonify({
        "assigned_exams": c("SELECT COUNT(*) c FROM exam_examiners WHERE examiner_id=?"),
        "slots": c("SELECT COUNT(*) c FROM slots WHERE examiner_id=? AND status!='Cancelled'"),
        "booked_students": c("SELECT COUNT(*) c FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE s.examiner_id=? AND b.status!='Cancelled'"),
        "pending_evaluations": c("""SELECT COUNT(*) c FROM bookings b JOIN slots s ON s.id=b.slot_id
            LEFT JOIN evaluations ev ON ev.booking_id=b.id
            WHERE s.examiner_id=? AND b.status!='Cancelled' AND ev.id IS NULL"""),
        "upcoming": rows(db, """SELECT s.date,s.start_time,s.end_time,e.name exam_name,(s.capacity-s.available_seats) booked
            FROM slots s JOIN exams e ON e.id=s.exam_id WHERE s.examiner_id=? AND s.status IN ('Available','Full')
            AND s.date >= date('now') ORDER BY s.date,s.start_time LIMIT 5""", (me,)),
    })


@bp.get("/exams")
@examiner_only
def my_exams():
    return jsonify(rows(get_db(), """SELECT e.*, c.name course_name, c.code course_code,
        (SELECT COUNT(*) FROM slots s WHERE s.exam_id=e.id AND s.examiner_id=?1 AND s.status!='Cancelled') my_slots,
        (SELECT COUNT(*) FROM bookings b JOIN slots s ON s.id=b.slot_id WHERE s.examiner_id=?1 AND b.exam_id=e.id AND b.status!='Cancelled') my_students,
        (SELECT COUNT(*) FROM bookings b JOIN slots s ON s.id=b.slot_id LEFT JOIN evaluations ev ON ev.booking_id=b.id
          WHERE s.examiner_id=?1 AND b.exam_id=e.id AND b.status!='Cancelled' AND ev.id IS NULL) my_pending
        FROM exams e JOIN exam_examiners x ON x.exam_id=e.id JOIN courses c ON c.id=e.course_id
        WHERE x.examiner_id=?1 ORDER BY e.id DESC""", (g.user["id"],)))


@bp.get("/exams/<int:eid>/rubrics")
@examiner_only
def rubrics(eid):
    _assigned_exam(get_db(), eid)
    return jsonify(cache.cached(f"exam:{eid}:rubrics", 300,
                                lambda: rows(get_db(), "SELECT * FROM rubrics WHERE exam_id=? ORDER BY id", (eid,))))


# ---------------------------------------------------------------- slots
@bp.get("/slots")
@examiner_only
def my_slots():
    return jsonify(rows(get_db(), """SELECT s.*, e.name exam_name, e.status exam_status, (s.capacity-s.available_seats) booked
        FROM slots s JOIN exams e ON e.id=s.exam_id WHERE s.examiner_id=? ORDER BY s.date DESC, s.start_time""",
                        (g.user["id"],)))


def _slot_fields(d):
    date, start, end = utils.date_str(d, "date"), utils.time_str(d, "start_time"), utils.time_str(d, "end_time")
    if end <= start:
        raise ApiError("End time must be after start time")
    if date < utils.today():
        raise ApiError("Slot date cannot be in the past")
    link = utils.text(d, "meeting_link", required=False, max_len=300)
    if link and not link.lower().startswith(("http://", "https://")):
        raise ApiError("Meeting link must start with http:// or https://")
    return (date, start, end, utils.number(d, "capacity", 1, 500, integer=True), link,
            utils.text(d, "location", required=False, max_len=150))


def _overlap(db, date, start, end, exclude=0):
    return one(db, """SELECT id FROM slots WHERE examiner_id=? AND date=? AND status!='Cancelled'
        AND start_time < ? AND end_time > ? AND id != ?""", (g.user["id"], date, end, start, exclude))


@bp.post("/slots")
@examiner_only
def create_slot():
    d = utils.body()
    db = get_db()
    e = _assigned_exam(db, utils.number(d, "exam_id", integer=True))
    if e["status"] != "Slot Creation":
        raise ApiError("Slot creation is not open for this examination")
    date, start, end, cap, link, loc = _slot_fields(d)
    if _overlap(db, date, start, end):
        raise ApiError("You already have a slot that overlaps this time")
    cur = db.execute("""INSERT INTO slots(exam_id,examiner_id,date,start_time,end_time,capacity,available_seats,meeting_link,location)
        VALUES(?,?,?,?,?,?,?,?,?)""", (e["id"], g.user["id"], date, start, end, cap, cap, link, loc))
    cache.invalidate_exam(e["id"])
    return jsonify({"id": cur.lastrowid}), 201


def _editable_slot(db, sid):
    s = one(db, "SELECT s.*, e.status exam_status FROM slots s JOIN exams e ON e.id=s.exam_id WHERE s.id=? AND s.examiner_id=?",
            (sid, g.user["id"]))
    if not s:
        raise ApiError("Slot not found", 404)
    if s["exam_status"] not in ("Slot Creation", "Draft"):
        raise ApiError("Slots can only be changed before student booking begins")
    if one(db, "SELECT 1 FROM bookings WHERE slot_id=? AND status!='Cancelled'", (sid,)):
        raise ApiError("This slot already has bookings")
    return s


@bp.put("/slots/<int:sid>")
@examiner_only
def update_slot(sid):
    db = get_db()
    s = _editable_slot(db, sid)
    date, start, end, cap, link, loc = _slot_fields(utils.body())
    if _overlap(db, date, start, end, sid):
        raise ApiError("You already have a slot that overlaps this time")
    db.execute("UPDATE slots SET date=?,start_time=?,end_time=?,capacity=?,available_seats=?,meeting_link=?,location=?,status='Available' WHERE id=?",
               (date, start, end, cap, cap, link, loc, sid))
    cache.invalidate_exam(s["exam_id"])
    return jsonify({"ok": True})


@bp.delete("/slots/<int:sid>")
@examiner_only
def delete_slot(sid):
    db = get_db()
    s = _editable_slot(db, sid)
    db.execute("DELETE FROM slots WHERE id=?", (sid,))
    cache.invalidate_exam(s["exam_id"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------- students & evaluation
@bp.get("/slots/<int:sid>/students")
@examiner_only
def slot_students(sid):
    db = get_db()
    s = one(db, "SELECT * FROM slots WHERE id=? AND examiner_id=?", (sid, g.user["id"]))
    if not s:
        raise ApiError("Slot not found", 404)
    return jsonify(rows(db, """SELECT b.id booking_id,b.status,u.id student_id,u.name,u.email,u.enrollment_no,
        ev.id evaluation_id, ev.total_marks FROM bookings b JOIN users u ON u.id=b.student_id
        LEFT JOIN evaluations ev ON ev.booking_id=b.id WHERE b.slot_id=? AND b.status!='Cancelled' ORDER BY u.name""", (sid,)))


@bp.get("/evaluations")
@examiner_only
def my_evaluations():
    """All bookings the examiner must evaluate (pending first)."""
    return jsonify(rows(get_db(), """SELECT b.id booking_id,b.status,u.name student_name,u.enrollment_no,e.id exam_id,e.name exam_name,
        e.max_marks,e.results_published,s.date,s.start_time,ev.id evaluation_id,ev.total_marks
        FROM bookings b JOIN slots s ON s.id=b.slot_id JOIN users u ON u.id=b.student_id JOIN exams e ON e.id=b.exam_id
        LEFT JOIN evaluations ev ON ev.booking_id=b.id WHERE s.examiner_id=? AND b.status!='Cancelled'
        ORDER BY (ev.id IS NOT NULL), s.date, s.start_time""", (g.user["id"],)))


def _my_booking(db, bid):
    b = one(db, """SELECT b.*, s.examiner_id, e.max_marks, e.results_published, e.name exam_name, u.name student_name
        FROM bookings b JOIN slots s ON s.id=b.slot_id JOIN exams e ON e.id=b.exam_id JOIN users u ON u.id=b.student_id
        WHERE b.id=?""", (bid,))
    if not b or b["examiner_id"] != g.user["id"]:
        raise ApiError("You can only evaluate students booked into your own slots", 403)
    if b["status"] == "Cancelled":
        raise ApiError("This booking was cancelled")
    return b


@bp.get("/bookings/<int:bid>/evaluation")
@examiner_only
def get_evaluation(bid):
    db = get_db()
    b = _my_booking(db, bid)
    rub = rows(db, "SELECT * FROM rubrics WHERE exam_id=? ORDER BY id", (b["exam_id"],))
    ev = one(db, "SELECT * FROM evaluations WHERE booking_id=?", (bid,))
    scores = {}
    if ev:
        scores = {r["rubric_id"]: r["marks"] for r in rows(db, "SELECT * FROM evaluation_scores WHERE evaluation_id=?", (ev["id"],))}
    return jsonify({"booking": b, "rubrics": rub, "evaluation": ev, "scores": scores})


@bp.post("/bookings/<int:bid>/evaluate")
@examiner_only
def evaluate(bid):
    d = utils.body()
    db = get_db()
    b = _my_booking(db, bid)
    if b["results_published"]:
        raise ApiError("Results are published, evaluation is locked")
    rub = rows(db, "SELECT * FROM rubrics WHERE exam_id=?", (b["exam_id"],))
    if not rub:
        raise ApiError("This examination has no rubric yet. Ask the admin to add one.")
    given = d.get("scores") or {}
    got, weighted, wsum = {}, 0.0, 0.0
    for r in rub:
        raw = given.get(str(r["id"]), given.get(r["id"]))
        try:
            m = float(raw)
        except (TypeError, ValueError):
            raise ApiError(f"Enter marks for '{r['criterion']}'")
        if m < 0 or m > r["max_marks"]:
            raise ApiError(f"Marks for '{r['criterion']}' must be between 0 and {r['max_marks']}")
        got[r["id"]] = m
        weighted += (m / r["max_marks"]) * r["weightage"]
        wsum += r["weightage"]
    total = round(weighted / wsum * b["max_marks"], 2)
    remarks = utils.text(d, "remarks", required=False, max_len=2000)
    with transaction(db):
        ev = one(db, "SELECT id FROM evaluations WHERE booking_id=?", (bid,))
        if ev:
            db.execute("UPDATE evaluations SET total_marks=?,remarks=?,evaluation_date=datetime('now') WHERE id=?", (total, remarks, ev["id"]))
            db.execute("DELETE FROM evaluation_scores WHERE evaluation_id=?", (ev["id"],))
            evid = ev["id"]
        else:
            evid = db.execute("INSERT INTO evaluations(booking_id,student_id,examiner_id,total_marks,remarks) VALUES(?,?,?,?,?)",
                              (bid, b["student_id"], g.user["id"], total, remarks)).lastrowid
        for rid, m in got.items():
            db.execute("INSERT INTO evaluation_scores VALUES(?,?,?)", (evid, rid, m))
    return jsonify({"ok": True, "total_marks": total})


@bp.post("/exams/<int:eid>/complete")
@examiner_only
def complete_exam(eid):
    """Examiner marks their part of the examination as completed."""
    db = get_db()
    e = _assigned_exam(db, eid)
    if e["status"] not in ("Booking Open", "Closed"):
        raise ApiError("Only examinations with booking opened or closed can be completed")
    pending = one(db, """SELECT COUNT(*) c FROM bookings b JOIN slots s ON s.id=b.slot_id LEFT JOIN evaluations ev ON ev.booking_id=b.id
        WHERE s.examiner_id=? AND b.exam_id=? AND b.status!='Cancelled' AND ev.id IS NULL""", (g.user["id"], eid))["c"]
    if pending:
        raise ApiError(f"Evaluate the remaining {pending} student(s) before completing")
    with transaction(db):
        db.execute("""UPDATE bookings SET status='Completed' WHERE status='Booked' AND exam_id=? AND slot_id IN
            (SELECT id FROM slots WHERE examiner_id=?)""", (eid, g.user["id"]))
        db.execute("UPDATE slots SET status='Completed' WHERE exam_id=? AND examiner_id=? AND status!='Cancelled'", (eid, g.user["id"]))
        open_left = one(db, "SELECT COUNT(*) c FROM slots WHERE exam_id=? AND status NOT IN ('Completed','Cancelled')", (eid,))["c"]
        if open_left == 0:
            db.execute("UPDATE exams SET status='Completed' WHERE id=?", (eid,))
    cache.invalidate_exam(eid)
    return jsonify({"ok": True, "exam_status": one(db, "SELECT status FROM exams WHERE id=?", (eid,))["status"]})
