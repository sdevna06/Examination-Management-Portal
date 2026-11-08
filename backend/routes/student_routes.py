import csv
import os
import threading
import uuid
from flask import Blueprint, jsonify, request, g, send_from_directory, Response
from db import get_db, rows, one, transaction
from auth import login_required
from notify import add_notification, send_email
import cache
import config
import utils
from utils import ApiError

bp = Blueprint("student", __name__, url_prefix="/api/student")
student_only = login_required("student")
_local_jobs = {}  # fallback job registry when Redis/Celery is not running


def _public_exams():
    return cache.cached("exams:public", config.CACHE_TTL_EXAMS, lambda: rows(get_db(), """
        SELECT e.id,e.name,e.exam_type,e.duration,e.max_marks,e.instructions,e.status,e.booking_start,e.booking_end,
          e.course_id,c.code course_code,c.name course_name,
          (SELECT COALESCE(SUM(available_seats),0) FROM slots s WHERE s.exam_id=e.id AND s.status='Available') seats
        FROM exams e JOIN courses c ON c.id=e.course_id WHERE e.status!='Draft' ORDER BY e.id DESC"""))


def _mail(user, subject, line):
    try:  # notification mails are best-effort and never block the request
        send_email(user["email"], subject, f"<p>Hi {user['name']},</p><p>{line}</p>")
    except Exception as ex:
        print("mail error:", ex)


@bp.get("/dashboard")
@student_only
def dashboard():
    db, me = get_db(), g.user["id"]
    mine = {b["exam_id"]: b for b in _my_bookings(db, me) if b["status"] != "Cancelled"}
    exams = [e for e in _public_exams() if e["status"] == "Booking Open" and e["id"] not in mine]
    return jsonify({
        "available_exams": exams[:6],
        "available_slots": sum(e["seats"] for e in exams),
        "upcoming": [b for b in mine.values() if b["status"] == "Booked"],
        "booked_count": sum(1 for b in mine.values() if b["status"] != "Cancelled"),
        "results": [b for b in mine.values() if b["results_published"] and b["total_marks"] is not None],
    })


# ---------------------------------------------------------------- exams
@bp.get("/exams")
@student_only
def exams():
    q = request.args.get("q", "").strip().lower()
    out = []
    mine = {b["exam_id"]: b["status"] for b in _my_bookings(get_db(), g.user["id"]) if b["status"] != "Cancelled"}
    for e in _public_exams():
        if q and q not in (e["name"] + " " + e["course_name"] + " " + e["course_code"]).lower():
            continue
        if request.args.get("exam_type") and e["exam_type"] != request.args["exam_type"]:
            continue
        if request.args.get("status") and e["status"] != request.args["status"]:
            continue
        if request.args.get("course_id") and str(e["course_id"]) != request.args["course_id"]:
            continue
        out.append({**e, "my_booking": mine.get(e["id"])})
    return jsonify(out)


@bp.get("/courses")
@student_only
def courses():
    return jsonify(rows(get_db(), "SELECT id,code,name FROM courses WHERE status='Active' ORDER BY name"))


@bp.get("/exams/<int:eid>")
@student_only
def exam_detail(eid):
    db = get_db()
    e = next((x for x in _public_exams() if x["id"] == eid), None)
    if not e:
        raise ApiError("Examination not found", 404)
    rub = cache.cached(f"exam:{eid}:rubrics:public", config.CACHE_TTL_RUBRICS,
                       lambda: rows(get_db(), "SELECT criterion,max_marks,weightage,description FROM rubrics WHERE exam_id=? ORDER BY id", (eid,)))
    slots = cache.cached(f"exam:{eid}:slots", config.CACHE_TTL_SCHEDULE, lambda: rows(get_db(), """
        SELECT s.id,s.date,s.start_time,s.end_time,s.capacity,s.available_seats,s.status,s.meeting_link,s.location,u.name examiner_name
        FROM slots s JOIN users u ON u.id=s.examiner_id WHERE s.exam_id=? AND s.status!='Cancelled' ORDER BY s.date,s.start_time""", (eid,)))
    mine = one(db, "SELECT id,slot_id,status FROM bookings WHERE student_id=? AND exam_id=? AND status!='Cancelled'", (g.user["id"], eid))
    return jsonify({**e, "rubrics": rub, "slots": slots, "my_booking": mine})


# ---------------------------------------------------------------- bookings
def _my_bookings(db, uid):
    return rows(db, """SELECT b.id,b.status,b.booking_date,b.exam_id,e.name exam_name,e.exam_type,e.status exam_status,e.max_marks,e.results_published,
        e.booking_end,e.instructions,c.code course_code,c.name course_name,s.id slot_id,s.date,s.start_time,s.end_time,s.meeting_link,s.location,
        x.name examiner_name, CASE WHEN e.results_published=1 THEN ev.total_marks END total_marks,
        CASE WHEN e.results_published=1 THEN ev.remarks END remarks
        FROM bookings b JOIN slots s ON s.id=b.slot_id JOIN exams e ON e.id=b.exam_id JOIN courses c ON c.id=e.course_id
        JOIN users x ON x.id=s.examiner_id LEFT JOIN evaluations ev ON ev.booking_id=b.id
        WHERE b.student_id=? ORDER BY s.date DESC, s.start_time DESC""", (uid,))


@bp.get("/bookings")
@student_only
def bookings():
    return jsonify(_my_bookings(get_db(), g.user["id"]))


@bp.post("/book")
@student_only
def book():
    slot_id = utils.number(utils.body(), "slot_id", integer=True)
    db = get_db()
    with transaction(db):  # BEGIN IMMEDIATE serialises writers -> no overbooking
        s = one(db, "SELECT s.*, e.status exam_status, e.name exam_name FROM slots s JOIN exams e ON e.id=s.exam_id WHERE s.id=?", (slot_id,))
        if not s:
            raise ApiError("Slot not found", 404)
        if s["exam_status"] != "Booking Open":
            raise ApiError("Booking is not open for this examination")
        if s["status"] != "Available" or s["available_seats"] < 1:
            raise ApiError("This slot is full")
        if one(db, "SELECT 1 FROM bookings WHERE student_id=? AND exam_id=? AND status!='Cancelled'", (g.user["id"], s["exam_id"])):
            raise ApiError("You already have a booking for this examination", 409)
        bid = db.execute("INSERT INTO bookings(student_id,slot_id,exam_id) VALUES(?,?,?)", (g.user["id"], slot_id, s["exam_id"])).lastrowid
        db.execute("UPDATE slots SET available_seats=available_seats-1, status=CASE WHEN available_seats-1<=0 THEN 'Full' ELSE 'Available' END WHERE id=?", (slot_id,))
        add_notification(db, g.user["id"], f"Booked {s['exam_name']} on {s['date']} at {s['start_time']}", "success")
    cache.invalidate_exam(s["exam_id"])
    _mail(g.user, f"Booking confirmed: {s['exam_name']}", f"Your slot is on {s['date']} at {s['start_time']}-{s['end_time']}.")
    return jsonify({"id": bid}), 201


@bp.post("/bookings/<int:bid>/cancel")
@student_only
def cancel(bid):
    db = get_db()
    with transaction(db):
        b = one(db, """SELECT b.*, e.booking_end, e.status exam_status, e.name exam_name FROM bookings b
            JOIN exams e ON e.id=b.exam_id WHERE b.id=? AND b.student_id=?""", (bid, g.user["id"]))
        if not b:
            raise ApiError("Booking not found", 404)
        if b["status"] != "Booked":
            raise ApiError("Only active bookings can be cancelled")
        if b["exam_status"] != "Booking Open" or (b["booking_end"] and utils.today() > b["booking_end"]):
            raise ApiError("The cancellation deadline has passed")
        db.execute("UPDATE bookings SET status='Cancelled' WHERE id=?", (bid,))
        db.execute("UPDATE slots SET available_seats=available_seats+1, status='Available' WHERE id=? AND status IN ('Full','Available')", (b["slot_id"],))
        add_notification(db, g.user["id"], f"Cancelled booking for {b['exam_name']}", "warning")
    cache.invalidate_exam(b["exam_id"])
    _mail(g.user, f"Booking cancelled: {b['exam_name']}", "Your booking was cancelled and the seat released.")
    return jsonify({"ok": True})


@bp.get("/results")
@student_only
def results():
    return jsonify([b for b in _my_bookings(get_db(), g.user["id"]) if b["results_published"] and b["total_marks"] is not None])


@bp.get("/scorecard/<int:bid>")
@student_only
def scorecard(bid):
    """Downloadable, printable scorecard (HTML)."""
    db = get_db()
    b = next((x for x in _my_bookings(db, g.user["id"]) if x["id"] == bid), None)
    if not b or b["total_marks"] is None:
        raise ApiError("Result is not published yet", 404)
    scores = rows(db, """SELECT r.criterion,r.max_marks,sc.marks FROM evaluation_scores sc JOIN rubrics r ON r.id=sc.rubric_id
        JOIN evaluations ev ON ev.id=sc.evaluation_id WHERE ev.booking_id=? ORDER BY r.id""", (bid,))
    from html import escape as h
    trs = "".join(f"<tr><td>{h(s['criterion'])}</td><td>{s['marks']:g} / {s['max_marks']:g}</td></tr>" for s in scores)
    html = f"""<!doctype html><meta charset=utf-8><title>Scorecard</title>
<body style="font-family:Arial;max-width:640px;margin:40px auto"><h2>Examination Scorecard</h2>
<p><b>{h(g.user['name'])}</b> ({h(g.user['email'])})</p>
<p>{h(b['course_code'])} - {h(b['course_name'])}<br>{h(b['exam_name'])} ({h(b['exam_type'])}) on {b['date']}<br>Examiner: {h(b['examiner_name'])}</p>
<table border=1 cellpadding=8 cellspacing=0 width=100%><tr><th align=left>Criterion</th><th align=left>Marks</th></tr>{trs}
<tr><td><b>Total</b></td><td><b>{b['total_marks']:g} / {b['max_marks']}</b></td></tr></table>
<p><b>Examiner remarks:</b> {h(b['remarks'] or '-')}</p></body>"""
    return Response(html, mimetype="text/html",
                    headers={"Content-Disposition": f"attachment; filename=scorecard_{bid}.html"})


# ---------------------------------------------------------------- notifications
@bp.get("/notifications")
@student_only
def notifications():
    return jsonify(rows(get_db(), "SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 30", (g.user["id"],)))


@bp.post("/notifications/read")
@student_only
def mark_read():
    get_db().execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (g.user["id"],))
    return jsonify({"ok": True})


# ---------------------------------------------------------------- CSV export (async job)
@bp.post("/export")
@student_only
def start_export():
    import tasks
    uid = g.user["id"]
    if cache.redis_available():
        job = tasks.export_history_csv.delay(uid)
        return jsonify({"job_id": job.id, "mode": "celery"}), 202
    job_id = "local-" + uuid.uuid4().hex
    _local_jobs[job_id] = {"state": "PENDING"}

    def run():
        try:
            _local_jobs[job_id] = {"state": "SUCCESS", "file": tasks.export_history_csv(uid)}
        except Exception as ex:
            _local_jobs[job_id] = {"state": "FAILURE", "error": str(ex)}
    threading.Thread(target=run, daemon=True).start()
    return jsonify({"job_id": job_id, "mode": "thread"}), 202


@bp.get("/export/<job_id>")
@student_only
def export_status(job_id):
    if job_id.startswith("local-"):
        j = _local_jobs.get(job_id)
        if not j:
            raise ApiError("Job not found", 404)
        return jsonify(j)
    from celery_app import celery
    r = celery.AsyncResult(job_id)
    out = {"state": r.state}
    if r.state == "SUCCESS":
        out["file"] = r.result
    elif r.state == "FAILURE":
        out["error"] = str(r.result)
    return jsonify(out)


@bp.get("/export/download/<filename>")
@student_only
def export_download(filename):
    # files are named student_<id>_<timestamp>.csv; a student may only fetch their own
    if not filename.startswith(f"student_{g.user['id']}_") or not filename.endswith(".csv") or "/" in filename or "\\" in filename:
        raise ApiError("File not found", 404)
    return send_from_directory(config.EXPORT_DIR, filename, as_attachment=True)
