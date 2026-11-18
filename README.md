<<<<<<< HEAD
﻿\# Examination Management Portal (EMP) V2

&#x20;

A web app for managing examinations. The \*\*Admin\*\* sets up courses, exams, rubrics and examiners. \*\*Examiners\*\* create slots and evaluate students. \*\*Students\*\* book slots and see their results.

&#x20;

\*\*Tech:\*\* Flask, SQLite, Vue 3 (CDN), Bootstrap 5, Chart.js, Redis, Celery.

&#x20;

\## Requirements

&#x20;

\- Python 3.10 or newer

\- Redis (optional for the basic app, needed for Celery jobs and caching)

\## How to run

&#x20;

Open a terminal in the project folder.

&#x20;

\*\*1. Install\*\*

&#x20;

```bash

cd backend

python -m venv venv

venv\\Scripts\\activate        # Windows

source venv/bin/activate     # Mac / Linux

pip install -r requirements.txt

```

&#x20;

\*\*2. (Optional) Add demo data\*\*

&#x20;

```bash

python seed\_demo.py

```

&#x20;

\*\*3. Start the app\*\*

&#x20;

```bash

python app.py

```

&#x20;

Open http://localhost:5000

&#x20;

The database (`emp.db`) and the Admin account are created automatically on the first run.

=======
# Examination Management Portal (EMP) V2
 
A web app for managing examinations. The **Admin** sets up courses, exams, rubrics and examiners. **Examiners** create slots and evaluate students. **Students** book slots and see their results.
 
**Tech:** Flask, SQLite, Vue 3 (CDN), Bootstrap 5, Chart.js, Redis, Celery.
 
## Requirements
 
- Python 3.10 or newer
- Redis (optional for the basic app, needed for Celery jobs and caching)
## How to run
 
Open a terminal in the project folder.
 
**1. Install**
 
```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac / Linux
pip install -r requirements.txt
```
 
**2. (Optional) Add demo data**
 
```bash
python seed_demo.py
```
 
**3. Start the app**
 
```bash
python app.py
```
 
Open http://localhost:5000
 
The database (`emp.db`) and the Admin account are created automatically on the first run.

## Logins
 
| Role | Email | Password |
|------|-------|----------|
| Admin | admin@emp.com | Admin@123 |
| Examiner (after `seed_demo.py`) | meera@emp.com | Pass@123 |
| Student (after `seed_demo.py`) | student1@emp.com | Pass@123 |
 
Students can also register on the login page. Examiners are added by the Admin, who then clicks **Approve** to send their login details by email.
 
## Quick demo
 
1. Admin: add a course, then an exam with examiners and a rubric, then click **Open slot creation**.
2. Examiner: create slots under **My slots**.
3. Admin: click **Open student booking**.
4. Student: open **Examinations** and book a slot.
5. Examiner: go to **Evaluations** and enter marks and remarks, then mark the exam completed.
6. Admin: **Publish results**.
7. Student: see the marks and feedback under **Results**.


## Folder structure
 
```
backend/    Flask API, database, Celery jobs, Redis cache
frontend/   Vue pages (index.html and src/)
api.yaml    API definition
```
>>>>>>> 13610e9f135b5f1cb8cbd1a21a530b33b09840a0
