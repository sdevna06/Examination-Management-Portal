"""Database schema (tables, relations, constraints). Executed by db.init_db()."""
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','examiner','student')),
  phone TEXT, enrollment_no TEXT,
  status TEXT NOT NULL DEFAULT 'Active',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS examiner_profiles(
  examiner_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  employee_id TEXT, department TEXT, designation TEXT, contact_details TEXT,
  status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Active','Inactive')),
  approved_at TEXT, credentials_sent_at TEXT
);
CREATE TABLE IF NOT EXISTS courses(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE, name TEXT NOT NULL, description TEXT,
  credits INTEGER DEFAULT 3,
  status TEXT NOT NULL DEFAULT 'Active',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS exams(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  course_id INTEGER NOT NULL REFERENCES courses(id),
  name TEXT NOT NULL,
  exam_type TEXT NOT NULL CHECK(exam_type IN ('Viva','Practical','Project Demo','Assessment')),
  duration INTEGER NOT NULL, max_marks INTEGER NOT NULL, instructions TEXT,
  slot_create_start TEXT, slot_create_end TEXT, booking_start TEXT, booking_end TEXT,
  status TEXT NOT NULL DEFAULT 'Draft'
    CHECK(status IN ('Draft','Slot Creation','Booking Open','Closed','Completed')),
  results_published INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS exam_examiners(
  exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
  examiner_id INTEGER NOT NULL REFERENCES users(id),
  PRIMARY KEY(exam_id, examiner_id)
);
CREATE TABLE IF NOT EXISTS rubrics(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
  criterion TEXT NOT NULL, max_marks REAL NOT NULL, weightage REAL NOT NULL DEFAULT 1,
  description TEXT
);
CREATE TABLE IF NOT EXISTS slots(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
  examiner_id INTEGER NOT NULL REFERENCES users(id),
  date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
  capacity INTEGER NOT NULL, available_seats INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'Available'
    CHECK(status IN ('Available','Full','Cancelled','Completed')),
  meeting_link TEXT, location TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS bookings(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id INTEGER NOT NULL REFERENCES users(id),
  slot_id INTEGER NOT NULL REFERENCES slots(id),
  exam_id INTEGER NOT NULL REFERENCES exams(id),
  booking_date TEXT NOT NULL DEFAULT (datetime('now')),
  status TEXT NOT NULL DEFAULT 'Booked' CHECK(status IN ('Booked','Cancelled','Completed'))
);
-- one active booking per student per examination, enforced by the database itself
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_booking
  ON bookings(student_id, exam_id) WHERE status != 'Cancelled';
CREATE TABLE IF NOT EXISTS evaluations(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
  student_id INTEGER NOT NULL REFERENCES users(id),
  examiner_id INTEGER NOT NULL REFERENCES users(id),
  total_marks REAL NOT NULL, remarks TEXT,
  evaluation_date TEXT NOT NULL DEFAULT (datetime('now')),
  status TEXT NOT NULL DEFAULT 'Submitted'
);
CREATE TABLE IF NOT EXISTS evaluation_scores(
  evaluation_id INTEGER NOT NULL REFERENCES evaluations(id) ON DELETE CASCADE,
  rubric_id INTEGER NOT NULL REFERENCES rubrics(id) ON DELETE CASCADE,
  marks REAL NOT NULL,
  PRIMARY KEY(evaluation_id, rubric_id)
);
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id),
  message TEXT NOT NULL, kind TEXT DEFAULT 'info', is_read INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""
