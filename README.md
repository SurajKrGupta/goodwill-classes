# Goodwill Classes

FastAPI + SQLAlchemy backend, React (Vite) frontend, pytest API tests, Playwright browser tests.
Everyone signs in with **email + password**. Two account types: **Admin** and **Student**.

## Demo accounts (development only)
| Type    | Email               | Password     |
|---------|---------------------|--------------|
| Admin   | admin@example.com   | Admin@12345  |
| Student | student@example.com | Student@12345 |

They are created automatically when GW_ENV=dev. Production refuses to start while they are enabled.

## What each account does
- **Admin** (`/admin`): dashboard stats and revenue, edit all website text (hero, contact, footer, social links, announcement banner), add/edit/publish/delete batches, weekly timetable (per batch or all batches), study material (free courses, test series, PYQs, notes, syllabus, books, blogs), job alerts, quiz questions, contact messages, student/admin accounts (add, deactivate, change type), enrolments.
- **Student**: browses the site, enrols in batches, takes quizzes, and has a personal dashboard (`/dashboard`) with their batches, this week's classes and recent test attempts.

## Run (one process: API plus the built site)
    cd frontend && npm install && npm run build
    cd ../backend && pip install -r requirements.txt
    uvicorn app.main:app --port 8000        # open http://localhost:8000

## Develop with hot reload
    uvicorn app.main:app --reload --port 8000     # terminal 1
    cd frontend && npm run dev                    # terminal 2, http://localhost:5173 (proxies /api)

## Test
    cd backend && python -m pytest                # 150 API tests, SQLite temp DB
    cd frontend && npm run build                  # e2e runs against the built bundle
    cd e2e && python -m pytest                    # 50 browser tests, real server + Chromium
    # one-time: pip install playwright pytest && playwright install chromium

## Before going live
1. Set `GW_ENV=production` and `GW_JWT_SECRET` (32+ random chars). Demo accounts are then off and the app refuses weak settings.
2. Create your real admin: `cd backend && python -m app.create_admin --email you@school.in --name "Your Name"` (prompts for the password, or set GW_ADMIN_PASSWORD).
3. Use Postgres (`GW_DATABASE_URL`). The suites run on SQLite only; Postgres has not been tested.
4. Payments are a demo: enrolling marks the order paid. Replace with a gateway order plus a webhook.
5. There is no password-reset email yet; an admin can create a replacement account or run `create_admin` again to reset a password.
