"""Statistics shared by the admin dashboard, reports page and the monthly Celery report."""
from db import rows, one


def totals(db):
    q = lambda sql: one(db, sql)["c"]
    return {
        "courses": q("SELECT COUNT(*) c FROM courses"),
        "exams": q("SELECT COUNT(*) c FROM exams"),
        "students": q("SELECT COUNT(*) c FROM users WHERE role='student'"),
        "examiners": q("SELECT COUNT(*) c FROM users WHERE role='examiner'"),
        "slots": q("SELECT COUNT(*) c FROM slots"),
        "bookings": q("SELECT COUNT(*) c FROM bookings"),
    }


def charts(db):
    return {
        "popular_exams": rows(db, """SELECT e.name label, COUNT(b.id) value FROM exams e
            LEFT JOIN bookings b ON b.exam_id=e.id AND b.status!='Cancelled'
            GROUP BY e.id ORDER BY value DESC LIMIT 8"""),
        "examiner_workload": rows(db, """SELECT u.name label, COUNT(b.id) value FROM users u
            LEFT JOIN slots s ON s.examiner_id=u.id
            LEFT JOIN bookings b ON b.slot_id=s.id AND b.status!='Cancelled'
            WHERE u.role='examiner' GROUP BY u.id ORDER BY value DESC LIMIT 8"""),
        "booking_trend": rows(db, """SELECT substr(booking_date,1,10) label, COUNT(*) value
            FROM bookings GROUP BY label ORDER BY label DESC LIMIT 14""")[::-1],
    }


def period_report(db, start, end):
    """start/end are 'YYYY-MM-DD' inclusive (by slot date / evaluation date)."""
    return {
        "exams_conducted": one(db, """SELECT COUNT(DISTINCT s.exam_id) c FROM slots s
            JOIN bookings b ON b.slot_id=s.id WHERE b.status='Completed' AND s.date BETWEEN ? AND ?""",
                               (start, end))["c"],
        "students_evaluated": one(db, """SELECT COUNT(DISTINCT student_id) c FROM evaluations
            WHERE substr(evaluation_date,1,10) BETWEEN ? AND ?""", (start, end))["c"],
        "completed_bookings": one(db, """SELECT COUNT(*) c FROM bookings b JOIN slots s ON s.id=b.slot_id
            WHERE b.status='Completed' AND s.date BETWEEN ? AND ?""", (start, end))["c"],
        "participants": one(db, """SELECT COUNT(DISTINCT b.student_id) c FROM bookings b JOIN slots s ON s.id=b.slot_id
            WHERE b.status!='Cancelled' AND s.date BETWEEN ? AND ?""", (start, end))["c"],
        "examiners_involved": one(db, """SELECT COUNT(DISTINCT s.examiner_id) c FROM slots s
            WHERE s.status!='Cancelled' AND s.date BETWEEN ? AND ?""", (start, end))["c"],
        "pending_evaluations": one(db, """SELECT COUNT(*) c FROM bookings b JOIN slots s ON s.id=b.slot_id
            LEFT JOIN evaluations ev ON ev.booking_id=b.id
            WHERE b.status IN ('Booked','Completed') AND ev.id IS NULL AND s.date <= ?""", (end,))["c"],
        "active_examiners": rows(db, """SELECT u.name, COUNT(ev.id) evaluations FROM evaluations ev
            JOIN users u ON u.id=ev.examiner_id
            WHERE substr(ev.evaluation_date,1,10) BETWEEN ? AND ?
            GROUP BY u.id ORDER BY evaluations DESC LIMIT 5""", (start, end)),
    }


PASS_PERCENT = 40  # a student passes with at least 40% of the exam's maximum marks


def pass_fail(db):
    return rows(db, f"""SELECT e.name label,
        SUM(CASE WHEN ev.total_marks*100.0/e.max_marks >= {PASS_PERCENT} THEN 1 ELSE 0 END) passed,
        SUM(CASE WHEN ev.total_marks*100.0/e.max_marks < {PASS_PERCENT} THEN 1 ELSE 0 END) failed
        FROM exams e JOIN bookings b ON b.exam_id=e.id JOIN evaluations ev ON ev.booking_id=b.id
        GROUP BY e.id ORDER BY e.id DESC LIMIT 10""")


def monthly_participation(db):
    return rows(db, """SELECT substr(s.date,1,7) label, COUNT(*) value FROM bookings b JOIN slots s ON s.id=b.slot_id
        WHERE b.status!='Cancelled' GROUP BY label ORDER BY label DESC LIMIT 12""")[::-1]


def result_summary(db):
    r = one(db, f"""SELECT COUNT(ev.id) evaluated,
        COALESCE(SUM(CASE WHEN ev.total_marks*100.0/e.max_marks >= {PASS_PERCENT} THEN 1 ELSE 0 END),0) passed
        FROM evaluations ev JOIN bookings b ON b.id=ev.booking_id JOIN exams e ON e.id=b.exam_id""")
    return {"evaluated": r["evaluated"], "passed": r["passed"], "failed": r["evaluated"] - r["passed"],
            "pass_percent": round(r["passed"] * 100 / r["evaluated"], 1) if r["evaluated"] else 0,
            "results_published": one(db, "SELECT COUNT(*) c FROM exams WHERE results_published=1")["c"],
            "examiners": one(db, "SELECT COUNT(*) c FROM users WHERE role='examiner' AND status='Active'")["c"],
            "pass_mark_percent": PASS_PERCENT}
