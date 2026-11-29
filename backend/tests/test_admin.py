from datetime import timedelta

import pytest
from sqlalchemy import select

from app import clock
from app.db import SessionLocal
from app.models import TimetableEntry

from .conftest import PASSWORD, auth

COURSE = {
    "category": "SSC", "title": "SSC CHSL 2027 · Lakshya Batch", "price": 799, "mrp": 1599, "language": "Hindi",
    "start_label": "Starts 20 Dec", "hours": 240, "description": "Tier-1 and Tier-2 for CHSL.", "features": ["Daily live class", "Mock tests"], "published": True,
}
TT = {"weekday": 2, "start": "07:30", "duration_min": 60, "subject": "Maths", "topic": "Algebra", "course_id": None}
JOB = {"organisation": "UPSC", "post": "Civil Services", "category": "UPSC", "last_date": (clock.today() + timedelta(days=30)).isoformat()}
QUESTION = {"subject": "Reasoning", "text": "Odd one out: 2, 4, 6, 9", "options": ["2", "4", "6", "9"], "answer": 3, "explanation": "9 is odd; the rest are even."}
SITE = {
    "brand": {"name": "GOODWILL CLASSES"},
    "hero": {"eyebrow": "Exam prep", "headline": "Learn well. Score higher.", "highlight": "Score", "lede": "Daily live classes.", "primary_cta": "See batches", "secondary_cta": "Try a quiz", "facts": ["A", "B"]},
    "contact": {"heading": "Talk to us", "blurb": "We reply within a day.", "email": "help@school.in", "phone": "+91 99999 99999"},
    "footer": {"tagline": "Good teaching.", "copyright": "© Goodwill"},
    "social": {"youtube": "https://youtube.com/@goodwill", "instagram": "", "telegram": "", "facebook": ""},
    "announcement": {"enabled": True, "text": "New SSC batch starts Monday."},
}

# every admin route, with a body where one is needed
ADMIN_ROUTES = [
    ("GET", "/api/admin/stats", None), ("PUT", "/api/admin/site", SITE),
    ("GET", "/api/admin/courses", None), ("POST", "/api/admin/courses", COURSE), ("PUT", "/api/admin/courses/1", COURSE), ("DELETE", "/api/admin/courses/9999", None),
    ("GET", "/api/admin/timetable", None), ("POST", "/api/admin/timetable", TT), ("PUT", "/api/admin/timetable/1", TT), ("DELETE", "/api/admin/timetable/9999", None),
    ("GET", "/api/admin/resources/free", None), ("POST", "/api/admin/resources/free", {}), ("PUT", "/api/admin/resources/free/1", {}), ("DELETE", "/api/admin/resources/free/9999", None),
    ("GET", "/api/admin/jobs", None), ("POST", "/api/admin/jobs", JOB), ("PUT", "/api/admin/jobs/1", JOB), ("DELETE", "/api/admin/jobs/9999", None),
    ("GET", "/api/admin/questions", None), ("POST", "/api/admin/questions", QUESTION), ("PUT", "/api/admin/questions/1", QUESTION), ("DELETE", "/api/admin/questions/9999", None),
    ("GET", "/api/admin/messages", None), ("PATCH", "/api/admin/messages/1", {"handled": True}), ("DELETE", "/api/admin/messages/9999", None),
    ("GET", "/api/admin/users", None), ("POST", "/api/admin/users", {"name": "X", "email": "x@example.com", "password": PASSWORD}), ("PATCH", "/api/admin/users/1", {"is_active": True}),
    ("GET", "/api/admin/enrollments", None),
]


# ---------------- access control ----------------
@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES, ids=[f"{m} {p}" for m, p, _ in ADMIN_ROUTES])
def test_admin_routes_need_an_admin(client, admin, demo_student, method, path, body):
    kw = {"json": body} if body is not None else {}
    assert client.request(method, path, **kw).status_code == 401                                   # signed out
    assert client.request(method, path, headers=demo_student[0], **kw).status_code == 403          # student
    assert client.request(method, path, headers=admin, **kw).status_code not in (401, 403)         # admin gets through


def test_matrix_covers_every_admin_route(client):
    declared = {(m, p.rsplit("/", 1)[0] if p[-1].isdigit() else p) for m, p, _ in ADMIN_ROUTES}
    for route in client.app.routes:
        if getattr(route, "path", "").startswith("/api/admin"):
            for m in route.methods - {"HEAD", "OPTIONS"}:
                norm = route.path.split("/{")[0]
                assert any(dm == m and (dp == route.path or dp == norm or dp.startswith(norm)) for dm, dp in declared), f"{m} {route.path} is not in the access matrix"


# ---------------- batches ----------------
def test_course_crud_and_publish_flag(client, admin, signup):
    created = client.post("/api/admin/courses", json={**COURSE, "published": False}, headers=admin)
    assert created.status_code == 201 and created.json()["published"] is False and created.json()["enrollments"] == 0
    cid = created.json()["id"]

    assert cid not in [c["id"] for c in client.get("/api/courses").json()]            # hidden from students while unpublished
    assert client.get(f"/api/courses/{cid}").status_code == 404
    student, _ = signup()
    assert client.get(f"/api/courses/{cid}", headers=student).status_code == 404
    assert client.post(f"/api/courses/{cid}/enroll", headers=student).status_code == 404
    assert client.get(f"/api/courses/{cid}", headers=admin).status_code == 200         # admin can preview it
    assert cid in [c["id"] for c in client.get("/api/admin/courses", headers=admin).json()]

    r = client.put(f"/api/admin/courses/{cid}", json={**COURSE, "title": "SSC CHSL 2027 · Updated", "published": True}, headers=admin)
    assert r.status_code == 200 and r.json()["title"].endswith("Updated")
    assert client.get(f"/api/courses/{cid}").json()["title"].endswith("Updated")
    assert client.post(f"/api/courses/{cid}/enroll", headers=student).status_code == 201

    assert client.delete(f"/api/admin/courses/{cid}", headers=admin).status_code == 409   # has a student
    client.put(f"/api/admin/courses/{cid}", json={**COURSE, "published": False}, headers=admin)
    assert cid not in [c["id"] for c in client.get("/api/courses").json()]
    assert client.get("/api/me/enrollments", headers=student).json()[0]["course_id"] == cid  # the student keeps access to what they bought


def test_new_category_appears_only_while_published(client, admin):
    body = {**COURSE, "category": "Judiciary"}
    cid = client.post("/api/admin/courses", json=body, headers=admin).json()["id"]
    assert "Judiciary" in client.get("/api/categories").json()
    client.put(f"/api/admin/courses/{cid}", json={**body, "published": False}, headers=admin)
    assert "Judiciary" not in client.get("/api/categories").json()


@pytest.mark.parametrize("patch", [{"mrp": 100}, {"price": -1}, {"features": []}, {"features": ["  "]}, {"title": "  "}, {"hours": 0}, {"description": ""}, {"price": "abc"}])
def test_course_validation(client, admin, patch):
    assert client.post("/api/admin/courses", json={**COURSE, **patch}, headers=admin).status_code == 422


def test_delete_unenrolled_course_removes_its_classes(client, admin):
    cid = client.post("/api/admin/courses", json=COURSE, headers=admin).json()["id"]
    client.post("/api/admin/timetable", json={**TT, "course_id": cid}, headers=admin)
    assert client.delete(f"/api/admin/courses/{cid}", headers=admin).status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(TimetableEntry.id).where(TimetableEntry.course_id == cid)) is None
    assert client.get(f"/api/admin/courses/{cid}", headers=admin).status_code in (404, 405)
    assert client.delete(f"/api/admin/courses/{cid}", headers=admin).status_code == 404


# ---------------- timetable ----------------
def test_timetable_crud_and_batch_labels(client, admin):
    course = client.post("/api/admin/courses", json=COURSE, headers=admin).json()
    r = client.post("/api/admin/timetable", json={**TT, "course_id": course["id"]}, headers=admin)
    assert r.status_code == 201
    e = r.json()
    assert (e["batch"], e["start"], e["end"]) == (COURSE["title"], "07:30", "08:30")
    assert e["id"] in [x["id"] for x in client.get("/api/timetable", params={"day": 2}).json()]

    all_batches = client.put(f"/api/admin/timetable/{e['id']}", json={**TT, "start": "23:30", "duration_min": 90, "course_id": None}, headers=admin).json()
    assert (all_batches["batch"], all_batches["end"]) == ("All batches", "01:00")   # wraps past midnight

    assert client.delete(f"/api/admin/timetable/{e['id']}", headers=admin).status_code == 204
    assert client.delete(f"/api/admin/timetable/{e['id']}", headers=admin).status_code == 404
    assert client.put(f"/api/admin/timetable/{e['id']}", json=TT, headers=admin).status_code == 404


@pytest.mark.parametrize("patch", [{"weekday": 7}, {"weekday": -1}, {"start": "25:00"}, {"start": "9:30"}, {"duration_min": 5}, {"duration_min": 400}, {"subject": " "}])
def test_timetable_validation(client, admin, patch):
    assert client.post("/api/admin/timetable", json={**TT, **patch}, headers=admin).status_code == 422


def test_timetable_unknown_course(client, admin):
    assert client.post("/api/admin/timetable", json={**TT, "course_id": 9999}, headers=admin).status_code == 404


def test_classes_of_unpublished_batches_are_hidden_from_the_public_timetable(client, admin):
    cid = client.post("/api/admin/courses", json={**COURSE, "published": False}, headers=admin).json()["id"]
    tid = client.post("/api/admin/timetable", json={**TT, "course_id": cid}, headers=admin).json()["id"]
    assert tid not in [x["id"] for x in client.get("/api/timetable", params={"day": 2}).json()]
    assert tid in [x["id"] for x in client.get("/api/admin/timetable", headers=admin).json()]


def test_student_dashboard_shows_only_my_batches_classes(client, admin, signup):
    mine, _ = signup()
    other, _ = signup()
    assert client.post("/api/courses/1/enroll", headers=mine).status_code == 201   # SSC CGL Vijay batch
    cid = client.post("/api/admin/courses", json=COURSE, headers=admin).json()["id"]
    client.post("/api/admin/timetable", json={**TT, "course_id": cid, "subject": "ChslOnly"}, headers=admin)

    def week(headers):
        d = client.get("/api/me/dashboard", headers=headers).json()
        assert len(d["week"]) == 7 and d["week"][0]["date"] == clock.today().isoformat()
        return d, [e for day in d["week"] for e in day["entries"]]

    d, entries = week(mine)
    assert sum(e["batch"] == "SSC CGL · Vijay" for e in entries) == 5                # five Vijay classes in a week
    assert not any(e["subject"] == "ChslOnly" for e in entries)                       # not enrolled in the new batch
    assert any(e["batch"] == "All batches" for e in entries)                          # open-to-all classes show for everyone
    assert not any(e["batch"] == "Udaan" for e in entries)
    assert [x["course_id"] for x in d["enrollments"]] == [1] and d["user"]["role"] == "student"

    _, theirs = week(other)
    assert not any(e["batch"] == "SSC CGL · Vijay" for e in theirs)
    assert client.get("/api/me/dashboard").status_code == 401

    client.post(f"/api/courses/{cid}/enroll", headers=mine)
    _, after = week(mine)
    assert any(e["subject"] == "ChslOnly" for e in after)


# ---------------- resources ----------------
VALID = {
    "free": {"title": "GK basics", "subject": "GS", "blurb": "Static GK", "lessons": 10},
    "series": {"title": "Mini pack", "blurb": "5 tests", "price": 99},
    "pyq": {"exam": "SSC CHSL", "year": 2024, "paper": "Tier-1", "questions": 100},
    "notes": {"title": "Algebra sheet", "subject": "Maths", "pages": 8},
    "syllabus": {"exam": "SSC CHSL", "subjects": ["Maths", "English"]},
    "books": {"title": "Maths 101", "subject": "Maths", "price": 150},
    "blogs": {"title": "Study plan", "read": "3 min read", "published": "2026-11-20"},
}


@pytest.mark.parametrize("kind", sorted(VALID))
def test_resource_crud_for_every_kind(client, admin, kind):
    before = client.get(f"/api/resources/{kind}").json()
    r = client.post(f"/api/admin/resources/{kind}", json=VALID[kind], headers=admin)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    after = client.get(f"/api/resources/{kind}").json()
    assert len(after) == len(before) + 1 and after[-1]["id"] == rid                  # appended last, public site sees it

    key = next(iter(VALID[kind]))
    changed = {**VALID[kind], key: "Edited title" if isinstance(VALID[kind][key], str) else VALID[kind][key]}
    assert client.put(f"/api/admin/resources/{kind}/{rid}", json=changed, headers=admin).status_code == 200
    assert client.get(f"/api/resources/{kind}").json()[-1][key] == changed[key]

    assert client.delete(f"/api/admin/resources/{kind}/{rid}", headers=admin).status_code == 204
    assert len(client.get(f"/api/resources/{kind}").json()) == len(before)
    assert client.delete(f"/api/admin/resources/{kind}/{rid}", headers=admin).status_code == 404


@pytest.mark.parametrize("kind,patch", [
    ("free", {"lessons": 0}), ("free", {"title": ""}), ("free", {"surprise": 1}), ("series", {"price": -5}), ("pyq", {"year": 1800}),
    ("notes", {"pages": 0}), ("syllabus", {"subjects": []}), ("syllabus", {"subjects": ["  "]}), ("books", {"price": "free"}), ("blogs", {"published": "yesterday"}),
])
def test_resource_validation(client, admin, kind, patch):
    r = client.post(f"/api/admin/resources/{kind}", json={**VALID[kind], **patch}, headers=admin)
    assert r.status_code == 422 and isinstance(r.json()["detail"][0]["msg"], str)


def test_resource_wrong_kind_or_unknown(client, admin):
    assert client.post("/api/admin/resources/secrets", json={}, headers=admin).status_code == 404
    assert client.get("/api/admin/resources/secrets", headers=admin).status_code == 404
    rid = client.get("/api/resources/free").json()[0]["id"]
    assert client.put(f"/api/admin/resources/books/{rid}", json=VALID["books"], headers=admin).status_code == 404   # id belongs to another kind
    assert client.delete(f"/api/admin/resources/books/{rid}", headers=admin).status_code == 404
    assert client.get("/api/resources/free").json()[0]["id"] == rid


def test_syllabus_lines_are_trimmed(client, admin):
    r = client.post("/api/admin/resources/syllabus", json={"exam": "X", "subjects": [" Maths ", "", "  English"]}, headers=admin)
    assert r.json()["subjects"] == ["Maths", "English"]


# ---------------- jobs ----------------
def test_job_crud_and_status(client, admin):
    r = client.post("/api/admin/jobs", json=JOB, headers=admin)
    assert r.status_code == 201
    jid = r.json()["id"]
    job = next(j for j in client.get("/api/jobs").json() if j["id"] == jid)
    assert job["status"] == "open" and job["days_left"] == 30
    tomorrow = (clock.today() + timedelta(days=1)).isoformat()
    assert client.put(f"/api/admin/jobs/{jid}", json={**JOB, "last_date": tomorrow}, headers=admin).status_code == 200
    assert next(j for j in client.get("/api/jobs").json() if j["id"] == jid)["status"] == "closing"
    assert "UPSC" in client.get("/api/job-categories").json()
    assert client.delete(f"/api/admin/jobs/{jid}", headers=admin).status_code == 204
    assert client.delete(f"/api/admin/jobs/{jid}", headers=admin).status_code == 404


@pytest.mark.parametrize("patch", [{"last_date": "31-12-2026"}, {"last_date": "not a date"}, {"post": ""}, {"organisation": "  "}])
def test_job_validation(client, admin, patch):
    assert client.post("/api/admin/jobs", json={**JOB, **patch}, headers=admin).status_code == 422


# ---------------- questions ----------------
def test_questions_feed_the_quiz(client, admin):
    assert client.get("/api/quiz").json()["questions"].__len__() == 6
    r = client.post("/api/admin/questions", json=QUESTION, headers=admin)
    assert r.status_code == 201 and r.json()["answer"] == 3
    qid = r.json()["id"]
    quiz = client.get("/api/quiz").json()
    assert len(quiz["questions"]) == 7 and "answer" not in quiz["questions"][-1]

    result = client.post("/api/quiz/submit", json={"answers": [{"question_id": qid, "option": 3}]}).json()
    assert (result["right"], result["skipped"], result["max_score"], result["score"]) == (1, 6, 14.0, 2.0)

    assert client.put(f"/api/admin/questions/{qid}", json={**QUESTION, "answer": 0}, headers=admin).status_code == 200
    assert client.post("/api/quiz/submit", json={"answers": [{"question_id": qid, "option": 3}]}).json()["wrong"] == 1
    assert client.delete(f"/api/admin/questions/{qid}", headers=admin).status_code == 204
    assert len(client.get("/api/quiz").json()["questions"]) == 6


@pytest.mark.parametrize("patch", [{"answer": 4}, {"answer": -1}, {"options": ["a"]}, {"options": ["a", "a"]}, {"options": ["a", " "]}, {"options": list("abcdefg")}, {"text": " "}])
def test_question_validation(client, admin, patch):
    assert client.post("/api/admin/questions", json={**QUESTION, **patch}, headers=admin).status_code == 422


def test_quiz_cannot_be_emptied(client, admin):
    ids = [q["id"] for q in client.get("/api/admin/questions", headers=admin).json()]
    for qid in ids[:-1]:
        assert client.delete(f"/api/admin/questions/{qid}", headers=admin).status_code == 204
    assert client.delete(f"/api/admin/questions/{ids[-1]}", headers=admin).status_code == 409
    assert len(client.get("/api/quiz").json()["questions"]) == 1


def test_questions_with_more_than_four_options_are_scored(client, admin):
    qid = client.post("/api/admin/questions", json={**QUESTION, "options": list("ABCDEF"), "answer": 5}, headers=admin).json()["id"]
    assert client.post("/api/quiz/submit", json={"answers": [{"question_id": qid, "option": 5}]}).json()["right"] == 1


# ---------------- messages ----------------
def test_messages_flow(client, admin):
    client.post("/api/contact", json={"name": "Sita", "phone": "9876543210", "message": "Fees?"})
    client.post("/api/contact", json={"name": "Gita", "phone": "9876543211", "message": "Timings?"})
    msgs = client.get("/api/admin/messages", headers=admin).json()
    assert len(msgs) == 2 and not any(m["handled"] for m in msgs)
    assert client.get("/api/admin/stats", headers=admin).json()["unhandled_messages"] == 2

    mid = next(m["id"] for m in msgs if m["name"] == "Sita")
    assert client.patch(f"/api/admin/messages/{mid}", json={"handled": True}, headers=admin).json()["handled"] is True
    assert client.get("/api/admin/stats", headers=admin).json()["unhandled_messages"] == 1
    assert client.get("/api/admin/messages", headers=admin).json()[-1]["id"] == mid        # handled ones sink to the bottom
    assert client.patch(f"/api/admin/messages/{mid}", json={"handled": "maybe"}, headers=admin).status_code == 422
    assert client.delete(f"/api/admin/messages/{mid}", headers=admin).status_code == 204
    assert client.patch(f"/api/admin/messages/{mid}", json={"handled": True}, headers=admin).status_code == 404


# ---------------- users ----------------
def test_admin_creates_admin_and_student(client, admin, login):
    r = client.post("/api/admin/users", json={"name": "Second Admin", "email": "Boss2@Example.com", "password": PASSWORD, "role": "admin"}, headers=admin)
    assert r.status_code == 201 and r.json()["email"] == "boss2@example.com" and r.json()["role"] == "admin"
    h, _ = login("boss2@example.com", PASSWORD)
    assert client.get("/api/admin/stats", headers=h).status_code == 200
    assert client.post("/api/admin/users", json={"name": "Dup", "email": "boss2@example.com", "password": PASSWORD}, headers=admin).status_code == 409
    assert client.post("/api/admin/users", json={"name": "Weak", "email": "weak@example.com", "password": "abc"}, headers=admin).status_code == 422
    s = client.post("/api/admin/users", json={"name": "Stu", "email": "stu@example.com", "password": PASSWORD}, headers=admin).json()
    assert s["role"] == "student"


def test_deactivating_a_student_ends_their_session(client, admin, signup, login):
    headers, user = signup(email="victim@example.com")
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.patch(f"/api/admin/users/{user['id']}", json={"is_active": False}, headers=admin).json()["is_active"] is False
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert client.post("/api/auth/login", json={"email": "victim@example.com", "password": PASSWORD}).status_code == 403
    client.patch(f"/api/admin/users/{user['id']}", json={"is_active": True}, headers=admin)
    assert client.get("/api/auth/me", headers=headers).status_code == 401      # the old token stays dead
    assert login("victim@example.com", PASSWORD)[1]["id"] == user["id"]       # but a fresh sign-in works


def test_role_change_takes_effect_and_ends_old_sessions(client, admin, signup, login):
    headers, user = signup(email="promote@example.com")
    assert client.get("/api/admin/stats", headers=headers).status_code == 403
    assert client.patch(f"/api/admin/users/{user['id']}", json={"role": "admin"}, headers=admin).json()["role"] == "admin"
    assert client.get("/api/admin/stats", headers=headers).status_code == 401
    assert client.get("/api/admin/stats", headers=login("promote@example.com", PASSWORD)[0]).status_code == 200


def test_admin_cannot_lock_themselves_out(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}, headers=admin).status_code == 400
    assert client.patch(f"/api/admin/users/{me['id']}", json={"role": "student"}, headers=admin).status_code == 400
    assert client.get("/api/auth/me", headers=admin).status_code == 200
    assert client.patch("/api/admin/users/9999", json={"is_active": False}, headers=admin).status_code == 404


def test_user_and_enrollment_listings(client, admin, signup):
    headers, user = signup(name="Lata", email="lata@example.com")
    client.post("/api/courses/2/enroll", headers=headers)
    users = client.get("/api/admin/users", headers=admin).json()
    lata = next(u for u in users if u["email"] == "lata@example.com")
    assert lata["enrollments"] == 1 and lata["is_active"] is True and "password_hash" not in lata
    assert users[0]["role"] == "admin"
    rows = client.get("/api/admin/enrollments", headers=admin).json()
    assert rows[0]["email"] == "lata@example.com" and rows[0]["course_title"].startswith("SSC MTS") and rows[0]["amount"] == 599


# ---------------- stats ----------------
def test_dashboard_numbers(client, admin, signup):
    base = client.get("/api/admin/stats", headers=admin).json()
    assert (base["students"], base["admins"], base["courses_total"], base["courses_published"], base["enrollments"], base["revenue"]) == (1, 1, 10, 10, 0, 0)
    assert len(base["last_7_days"]) == 7 and base["last_7_days"][-1]["date"] == clock.today().isoformat()

    a, _ = signup()
    b, _ = signup()
    client.post("/api/courses/1/enroll", headers=a)   # 899
    client.post("/api/courses/1/enroll", headers=b)   # 899
    client.post("/api/courses/2/enroll", headers=a)   # 599
    client.post("/api/quiz/submit", json={"answers": []}, headers=a)
    client.post("/api/admin/courses", json={**COURSE, "published": False}, headers=admin)

    s = client.get("/api/admin/stats", headers=admin).json()
    assert (s["students"], s["enrollments"], s["revenue"], s["quiz_attempts"]) == (3, 3, 899 * 2 + 599, 1)
    assert (s["courses_total"], s["courses_published"]) == (11, 10)
    assert s["top_courses"][0] == {"title": "SSC CGL 2027 · Vijay Batch", "enrollments": 2, "revenue": 1798}
    assert s["top_courses"][1]["enrollments"] == 1 and len(s["top_courses"]) == 5
    today = s["last_7_days"][-1]
    assert today["signups"] == 3 and today["enrollments"] == 3          # 2 new students plus the demo student created at server start
    assert today["signups"] + sum(d["signups"] for d in s["last_7_days"][:-1]) <= s["students"]


# ---------------- site content ----------------
def test_site_content_is_editable_and_public(client, admin):
    assert client.get("/api/site").json()["hero"]["highlight"] == "Score"
    r = client.put("/api/admin/site", json=SITE, headers=admin)
    assert r.status_code == 200
    got = client.get("/api/site").json()          # no sign-in needed to read it
    assert got["hero"]["headline"] == "Learn well. Score higher." and got["contact"]["email"] == "help@school.in"
    assert got["announcement"] == {"enabled": True, "text": "New SSC batch starts Monday."}
    assert got["social"]["instagram"] == ""


def test_site_content_validation(client, admin):
    def put(**section):
        body = {**SITE, **{k: {**SITE[k], **v} for k, v in section.items()}}
        return client.put("/api/admin/site", json=body, headers=admin)
    assert put(hero={"highlight": "Missing"}).status_code == 422
    assert put(hero={"headline": ""}).status_code == 422
    assert put(hero={"facts": list("abcdefg")}).status_code == 422
    assert put(hero={"facts": ["x" * 81]}).status_code == 422
    assert put(contact={"email": "nope"}).status_code == 422
    assert put(social={"youtube": "javascript:alert(1)"}).status_code == 422
    assert put(social={"telegram": "t.me/goodwill"}).status_code == 422
    assert put(announcement={"enabled": True, "text": "  "}).status_code == 422
    assert put(brand={"name": ""}).status_code == 422
    assert client.put("/api/admin/site", json={"brand": SITE["brand"]}, headers=admin).status_code == 422   # partial documents are refused
    assert client.get("/api/site").json()["hero"]["highlight"] == "Score"                                    # nothing was saved by the failures
    assert put(hero={"highlight": ""}).status_code == 200
    assert put(announcement={"enabled": False, "text": ""}).status_code == 200
    assert put(hero={"facts": [" A ", "", "B "]}).json()["hero"]["facts"] == ["A", "B"]
