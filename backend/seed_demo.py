"""Optional demo data:  python seed_demo.py
Creates 2 examiners, 3 students, 1 course and 1 exam with rubric (status: Slot Creation)."""
from werkzeug.security import generate_password_hash
import db as dbm
from db import one

dbm.init_db()
db = dbm.connect()


def user(name, email, role, dept=None, enrollment=None):
    if not one(db, "SELECT id FROM users WHERE email=?", (email,)):
        uid = db.execute("INSERT INTO users(name,email,password_hash,role,enrollment_no) VALUES(?,?,?,?,?)",
                         (name, email, generate_password_hash("Pass@123"), role, enrollment)).lastrowid
        if role == "examiner":
            db.execute("INSERT INTO examiner_profiles(examiner_id,department,designation,status,approved_at) VALUES(?,?,?,'Active',datetime('now'))",
                       (uid, dept, "Faculty"))
    return one(db, "SELECT id FROM users WHERE email=?", (email,))["id"]


e1 = user("Dr. Meera Iyer", "meera@emp.com", "examiner", "Computer Science")
e2 = user("Prof. Arun Das", "arun@emp.com", "examiner", "Computer Science")
for i, n in enumerate(["Asha Rao", "Vikram Singh", "Nisha Patel"], 1):
    user(n, f"student{i}@emp.com", "student", enrollment=f"22F100{i}")

if not one(db, "SELECT id FROM courses WHERE code='CS401'"):
    db.execute("INSERT INTO courses(code,name,description,credits) VALUES('CS401','Modern Application Development II','Flask, Vue, Redis, Celery',4)")
cid = one(db, "SELECT id FROM courses WHERE code='CS401'")["id"]
if not one(db, "SELECT id FROM exams WHERE name='MAD-II Project Viva'"):
    eid = db.execute("""INSERT INTO exams(course_id,name,exam_type,duration,max_marks,instructions,slot_create_start,slot_create_end,booking_start,booking_end,status)
        VALUES(?,?,?,?,?,?,date('now'),date('now','+7 day'),date('now','+1 day'),date('now','+14 day'),'Slot Creation')""",
                     (cid, "MAD-II Project Viva", "Viva", 15, 20, "Keep your ID card and run the project locally.")).lastrowid
    for x in (e1, e2):
        db.execute("INSERT INTO exam_examiners VALUES(?,?)", (eid, x))
    for crit, mx, w in (("Functionality", 8, 3), ("Code understanding", 8, 3), ("Presentation", 4, 1)):
        db.execute("INSERT INTO rubrics(exam_id,criterion,max_marks,weightage) VALUES(?,?,?,?)", (eid, crit, mx, w))
print("Demo data ready. Examiners: meera@emp.com / arun@emp.com, students: student1..3@emp.com, password Pass@123")
