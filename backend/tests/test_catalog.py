from datetime import timedelta

from sqlalchemy import select

from app import clock
from app.db import SessionLocal
from app.models import ContactMessage


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_categories_and_course_filter(client):
    cats = client.get("/api/categories").json()
    assert cats[0] == "SSC" and "Banking" in cats and len(cats) == len(set(cats))
    allc = client.get("/api/courses").json()
    assert len(allc) == 10
    ssc = client.get("/api/courses", params={"category": "SSC"}).json()
    assert [c["category"] for c in ssc] == ["SSC", "SSC"]
    assert len(client.get("/api/courses", params={"category": "All"}).json()) == 10
    assert client.get("/api/courses", params={"category": "Nope"}).json() == []


def test_course_detail(client):
    c = client.get("/api/courses/1").json()
    assert c["price"] < c["mrp"] and len(c["features"]) == 4
    assert client.get("/api/courses/9999").status_code == 404


def test_enroll_requires_sign_in(client):
    assert client.post("/api/courses/1/enroll").status_code == 401


def test_enroll_success_duplicate_and_listing(client, signup):
    headers, _ = signup()
    r = client.post("/api/courses/1/enroll", headers=headers, json={"payment_method": "demo"})
    assert r.status_code == 201
    body = r.json()
    assert body["amount"] == client.get("/api/courses/1").json()["price"] and body["status"] == "paid"

    assert client.post("/api/courses/1/enroll", headers=headers).status_code == 409
    assert client.post("/api/courses/2/enroll", headers=headers).status_code == 201
    assert client.post("/api/courses/9999/enroll", headers=headers).status_code == 404

    mine = client.get("/api/me/enrollments", headers=headers).json()
    assert [e["course_id"] for e in mine] == [2, 1]
    assert mine[0]["course_title"].startswith("SSC MTS")


def test_enrollments_are_private_per_user(client, signup):
    a, _ = signup(name="A")
    b, _ = signup(name="B")
    client.post("/api/courses/3/enroll", headers=a)
    assert client.get("/api/me/enrollments", headers=b).json() == []
    assert client.post("/api/courses/3/enroll", headers=b).status_code == 201  # same course, other user


def test_payment_method_is_validated(client, signup):
    headers, _ = signup()
    assert client.post("/api/courses/1/enroll", headers=headers, json={"payment_method": "bitcoin"}).status_code == 422


def test_timetable(client):
    for day in range(7):
        rows = client.get("/api/timetable", params={"day": day}).json()
        assert 3 <= len(rows) <= 4
        assert [r["start"] for r in rows] == sorted(r["start"] for r in rows)
    first = client.get("/api/timetable", params={"day": 1}).json()[0]
    assert (first["start"], first["end"]) == ("08:00", "09:30")
    assert client.get("/api/timetable", params={"day": 7}).status_code == 422
    assert client.get("/api/timetable").status_code == 422


def test_resources(client):
    for kind, n in {"free": 6, "series": 4, "pyq": 8, "notes": 6, "syllabus": 4, "books": 4, "blogs": 4}.items():
        r = client.get(f"/api/resources/{kind}")
        assert r.status_code == 200 and len(r.json()) == n, kind
    assert client.get("/api/resources/secrets").status_code == 404
    blogs = client.get("/api/resources/blogs").json()
    assert all("published" in b and "days_ago" not in b for b in blogs)
    assert blogs[0]["published"] == (clock.today() - timedelta(days=2)).isoformat()
    assert "subjects" in client.get("/api/resources/syllabus").json()[0]


def test_jobs_status_buckets(client):
    jobs = {j["post"]: j for j in client.get("/api/jobs").json()}
    assert jobs["Combined Graduate Level"]["status"] == "closing" and jobs["Combined Graduate Level"]["days_left"] == 3
    assert jobs["Assistant Loco Pilot"]["status"] == "open"
    assert jobs["Primary Teacher"]["status"] == "closed" and jobs["Primary Teacher"]["days_left"] == -4
    dates = [j["last_date"] for j in client.get("/api/jobs").json()]
    assert dates == sorted(dates)


def test_jobs_status_follows_the_clock(client, monkeypatch):
    real_today = clock.today()
    monkeypatch.setattr(clock, "today", lambda: real_today + timedelta(days=10))
    jobs = {j["post"]: j for j in client.get("/api/jobs").json()}
    assert jobs["Combined Graduate Level"]["status"] == "closed"   # was 3 days out
    assert jobs["Assistant Loco Pilot"]["status"] == "closed"      # was 9 days out, now -1
    assert jobs["Assistant Professor eligibility"]["status"] == "closing"  # was 12 days out, now 2
    assert jobs["Probationary Officer"]["status"] == "open"        # was 21 days out, now 11


def test_jobs_filter(client):
    cats = client.get("/api/job-categories").json()
    assert cats[0] == "All" and "Railway" in cats
    rail = client.get("/api/jobs", params={"category": "Railway"}).json()
    assert [j["organisation"] for j in rail] == ["RRB"]
    assert len(client.get("/api/jobs", params={"category": "All"}).json()) == 7


def test_contact_saved(client):
    r = client.post("/api/contact", json={"name": " Sita ", "phone": "98765 43210", "email": "", "message": "Fees for CGL batch?"})
    assert r.status_code == 201
    with SessionLocal() as db:
        row = db.scalar(select(ContactMessage))
        assert (row.name, row.phone, row.email) == ("Sita", "9876543210", None)


def test_contact_validation(client):
    ok = {"name": "Sita", "phone": "9876543210", "message": "Hello"}
    assert client.post("/api/contact", json=ok).status_code == 201
    assert client.post("/api/contact", json={**ok, "phone": "123"}).status_code == 422
    assert client.post("/api/contact", json={**ok, "message": "   "}).status_code == 422
    assert client.post("/api/contact", json={**ok, "message": "x" * 121}).status_code == 422
    assert client.post("/api/contact", json={**ok, "message": "x" * 120}).status_code == 201
    assert client.post("/api/contact", json={**ok, "email": "not-an-email"}).status_code == 422
    assert client.post("/api/contact", json={**ok, "name": ""}).status_code == 422
    assert client.post("/api/contact", json={**ok, "email": "a@b.co"}).status_code == 201
