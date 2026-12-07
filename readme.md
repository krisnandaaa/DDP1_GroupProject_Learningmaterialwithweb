# studieasy

studieasy is a simple, focused academic workspace and centralized question bank platform designed for university students (accessible directly in Guest mode) and academic administrators.

## Features

- **Role-Based Access Control**: Strict separation between Students and Administrators enforced on backend routes and views.
- **Academic Dashboard**: Personalized overview with active/completed course counts, credit-weighted GPA, semester GPA trend chart, grade distribution chart, and upcoming academic targets.
- **Grade Tracker**: Personal course management, weighted assessment components, missing-grade-safe calculation engine, target grade calculator (handling achievable, impossible, already-achieved, and edge cases), interactive HTMX what-if simulator, per-course grading scale customization, and Chart.js visualizations.
- **Centralized Question Bank**: Administrator-only PDF upload (PyMuPDF extraction with strict extension, byte-size, and `%PDF-` signature validation), mandatory human review stage before publishing, topic/difficulty/exam-type organization, LaTeX & diagram support, and HTMX filtering for students.
- **Random Practice Generator & History**: Unbiased random sampling (`random.sample`) without duplicates, graceful handling when fewer questions are available than requested, immutable question snapshots, hidden answer key protection, and per-question working notes & review flags.

## Tech Stack

- **Backend**: Python, Django, PostgreSQL (`psycopg`)
- **Frontend**: Django Templates, Tailwind CSS, HTMX, Alpine.js, Chart.js
- **PDF Extraction**: PyMuPDF (`pymupdf`)

## Local Setup

1. Create and activate the Python virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Install frontend assets and build Tailwind CSS:
   ```bash
   npm install
   npx tailwindcss -i static/src/input.css -o static/css/app.css --minify
   ```
3. Configure `.env` from `.env.example` (defaults to SQLite for local development; set `DB_ENGINE=postgresql` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` for PostgreSQL in production).
4. Apply migrations and create an administrator account:
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```
5. Run the test suite:
   ```bash
   pytest
   ```
6. Start the development server:
   ```bash
   python manage.py runserver
   ```
