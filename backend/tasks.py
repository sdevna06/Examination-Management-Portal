"""Celery batch jobs. They use their own SQLite connection (no Flask context needed)."""
import csv
import os
import time
from datetime import date, timedelta
from html import escape as h
from celery_app import celery
import config
import db as dbm
from db import rows, one
from notify import send_email, send_chat, add_notification
import stats


@celery.task(name="tasks.daily_reminders")
def daily_reminders():
    """Daily job: remind students about examinations today and tomorrow (email + Google Chat)."""
    db = dbm.connect()
    today, tomorrow = date.today().isoformat(), (date.today() + timedelta(days=1)).isoformat()
    items = rows(db, """SELECT u.id uid,u.name,u.email,e.name exam_name,e.instructions,e.duration,s.date,s.start_time,s.end_time,
        s.meeting_link,s.location,x.name examiner FROM bookings b JOIN users u ON u.id=b.student_id
        JOIN slots s ON s.id=b.slot_id JOIN exams e ON e.id=b.exam_id JOIN users x ON x.id=s.examiner_id
        WHERE b.status='Booked' AND s.date IN (?,?) ORDER BY s.date,s.start_time""", (today, tomorrow))
    for i in items:
        when = "today" if i["date"] == today else "tomorrow"
        where = i["meeting_link"] or i["location"] or "as announced"
        msg = (f"Reminder: {i['exam_name']} is {when} ({i['date']}) {i['start_time']}-{i['end_time']}. "
               f"Examiner: {i['examiner']}. Venue/link: {where}. Instructions: {i['instructions'] or 'None'}")
        try:
            send_email(i["email"], f"Exam reminder: {i['exam_name']}",
                       f"<p>Hi {h(i['name'])},</p><p>{h(msg)}</p>")
            send_chat(f"{i['name']}: {msg}")
        except Exception as ex:
            print("reminder error:", ex)
        add_notification(db, i["uid"], msg, "reminder")
    db.close()
    return f"{len(items)} reminders sent"


@celery.task(name="tasks.monthly_report")
def monthly_report():
    """Monthly job (1st of every month): HTML report for the previous month, e-mailed to the admin."""
    db = dbm.connect()
    first_this = date.today().replace(day=1)
    last_prev = first_this - timedelta(days=1)
    start, end = last_prev.replace(day=1).isoformat(), last_prev.isoformat()
    r = stats.period_report(db, start, end)
    admin = one(db, "SELECT email FROM users WHERE role='admin'")
    top = "".join(f"<tr><td>{h(x['name'])}</td><td>{x['evaluations']}</td></tr>" for x in r["active_examiners"]) \
        or "<tr><td colspan=2>No evaluations this month</td></tr>"
    html = f"""<html><body style="font-family:Arial;max-width:640px;margin:auto">
<h2>Monthly Examination Report</h2><p>{start} to {end}</p>
<table border=1 cellpadding=8 cellspacing=0 width=100%>
<tr><td>Examinations conducted</td><td><b>{r['exams_conducted']}</b></td></tr>
<tr><td>Participants (students with bookings)</td><td><b>{r['participants']}</b></td></tr>
<tr><td>Examiners involved</td><td><b>{r['examiners_involved']}</b></td></tr>
<tr><td>Students evaluated</td><td><b>{r['students_evaluated']}</b></td></tr>
<tr><td>Completed bookings</td><td><b>{r['completed_bookings']}</b></td></tr>
<tr><td>Pending evaluations</td><td><b>{r['pending_evaluations']}</b></td></tr></table>
<h3>Most active examiners</h3><table border=1 cellpadding=8 cellspacing=0 width=100%>
<tr><th align=left>Examiner</th><th align=left>Evaluations</th></tr>{top}</table></body></html>"""
    os.makedirs(config.REPORT_DIR, exist_ok=True)
    with open(os.path.join(config.REPORT_DIR, f"report_{start[:7]}.html"), "w", encoding="utf-8") as f:
        f.write(html)
    send_email(admin["email"], f"Monthly examination report ({start[:7]})", html)
    db.close()
    return f"report for {start[:7]} sent"


@celery.task(name="tasks.export_history_csv")
def export_history_csv(student_id):
    """User triggered job: export the student's examination history to CSV and alert when done."""
    db = dbm.connect()
    data = rows(db, """SELECT u.id student_id,e.name exam_name,c.name course,s.date exam_date,x.name examiner,
        CASE WHEN e.results_published=1 THEN ev.total_marks ELSE NULL END marks, b.status booking_status
        FROM bookings b JOIN users u ON u.id=b.student_id JOIN slots s ON s.id=b.slot_id JOIN exams e ON e.id=b.exam_id
        JOIN courses c ON c.id=e.course_id JOIN users x ON x.id=s.examiner_id LEFT JOIN evaluations ev ON ev.booking_id=b.id
        WHERE b.student_id=? ORDER BY s.date DESC""", (student_id,))
    time.sleep(2)  # makes the async behaviour visible in demos
    os.makedirs(config.EXPORT_DIR, exist_ok=True)
    name = f"student_{student_id}_{int(time.time())}.csv"
    with open(os.path.join(config.EXPORT_DIR, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Student ID", "Examination Name", "Course", "Examination Date", "Examiner", "Marks Obtained", "Booking Status"])
        for r in data:
            w.writerow([r["student_id"], r["exam_name"], r["course"], r["exam_date"], r["examiner"],
                        "" if r["marks"] is None else r["marks"], r["booking_status"]])
    add_notification(db, student_id, "Your examination history export is ready to download", "export")
    db.close()
    return name
