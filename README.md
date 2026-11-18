\# Examination Management Portal (EMP) V2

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

