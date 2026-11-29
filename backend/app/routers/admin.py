"""Admin-only API. Every route here requires an active user whose role is "admin"."""
from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import clock
from ..db import get_db
from ..models import (ContactMessage, Course, Enrollment, Job, Question, QuizAttempt, Resource, SiteSetting, TimetableEntry, User)
from ..schemas import (AdminEnrollmentOut, CourseAdminOut, CourseIn, JobIn, MessageOut, MessagePatch, QuestionAdminOut, QuestionIn,
                       RESOURCE_MODELS, SiteContent, TimetableAdminOut, TimetableIn, UserAdminOut, UserCreateIn, UserPatch)
from ..security import hash_password, require_admin
from .catalog import end_time

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _get_or_404(db: Session, model, ident, what: str):
    row = db.get(model, ident)
    if row is None:
        raise HTTPException(404, f"{what} not found.")
    return row


# ---------------- dashboard ----------------
@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    count = lambda q: db.scalar(q) or 0  # noqa: E731
    enroll_by_course = {cid: (n, rev) for cid, n, rev in db.execute(
        select(Enrollment.course_id, func.count(Enrollment.id), func.coalesce(func.sum(Enrollment.amount), 0)).group_by(Enrollment.course_id)).all()}
    courses = db.scalars(select(Course).order_by(Course.id)).all()
    top = sorted(({"title": c.title, "enrollments": enroll_by_course.get(c.id, (0, 0))[0], "revenue": int(enroll_by_course.get(c.id, (0, 0))[1])} for c in courses),
                 key=lambda x: (-x["enrollments"], x["title"]))[:5]

    today = clock.today()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    first = days[0] - timedelta(days=1)
    signups, enrols = defaultdict(int), defaultdict(int)
    for (created,) in db.execute(select(User.created_at).where(User.role == "student", User.created_at >= first)).all():
        signups[(created + timedelta(hours=5, minutes=30)).date()] += 1
    for (created,) in db.execute(select(Enrollment.created_at).where(Enrollment.created_at >= first)).all():
        enrols[(created + timedelta(hours=5, minutes=30)).date()] += 1

    return {
        "students": count(select(func.count(User.id)).where(User.role == "student")),
        "admins": count(select(func.count(User.id)).where(User.role == "admin")),
        "courses_total": len(courses),
        "courses_published": sum(1 for c in courses if c.published),
        "enrollments": count(select(func.count(Enrollment.id))),
        "revenue": int(count(select(func.sum(Enrollment.amount)))),
        "unhandled_messages": count(select(func.count(ContactMessage.id)).where(ContactMessage.handled.is_(False))),
        "quiz_attempts": count(select(func.count(QuizAttempt.id))),
        "top_courses": top,
        "last_7_days": [{"date": d.isoformat(), "signups": signups[d], "enrollments": enrols[d]} for d in days],
    }


# ---------------- site content ----------------
@router.put("/site", response_model=SiteContent)
def update_site(body: SiteContent, db: Session = Depends(get_db)):
    row = db.get(SiteSetting, "site")
    data = body.model_dump()
    if row is None:
        db.add(SiteSetting(key="site", value=data))
    else:
        row.value = data
    db.commit()
    return body


# ---------------- batches ----------------
def _course_admin(db: Session, c: Course) -> CourseAdminOut:
    n = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == c.id)) or 0
    return CourseAdminOut(**{k: getattr(c, k) for k in CourseAdminOut.model_fields if k != "enrollments"}, enrollments=n)


@router.get("/courses", response_model=list[CourseAdminOut])
def admin_courses(db: Session = Depends(get_db)):
    return [_course_admin(db, c) for c in db.scalars(select(Course).order_by(Course.id)).all()]


@router.post("/courses", response_model=CourseAdminOut, status_code=201)
def create_course(body: CourseIn, db: Session = Depends(get_db)):
    c = Course(**body.model_dump())
    db.add(c)
    db.commit()
    return _course_admin(db, c)


@router.put("/courses/{course_id}", response_model=CourseAdminOut)
def update_course(course_id: int, body: CourseIn, db: Session = Depends(get_db)):
    c = _get_or_404(db, Course, course_id, "Course")
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    db.commit()
    return _course_admin(db, c)


@router.delete("/courses/{course_id}", status_code=204)
def delete_course(course_id: int, db: Session = Depends(get_db)):
    c = _get_or_404(db, Course, course_id, "Course")
    if db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == c.id)):
        raise HTTPException(409, "Students are enrolled in this batch, so it cannot be deleted. Unpublish it instead.")
    for e in db.scalars(select(TimetableEntry).where(TimetableEntry.course_id == c.id)).all():
        db.delete(e)
    db.delete(c)
    db.commit()


# ---------------- timetable ----------------
def _batch_label(db: Session, course_id: int | None) -> str:
    if course_id is None:
        return "All batches"
    return _get_or_404(db, Course, course_id, "Course").title


def _tt_admin(e: TimetableEntry) -> TimetableAdminOut:
    return TimetableAdminOut(id=e.id, weekday=e.weekday, start=e.start, end=end_time(e.start, e.duration_min), subject=e.subject, topic=e.topic,
                             batch=e.batch, course_id=e.course_id, duration_min=e.duration_min)


@router.get("/timetable", response_model=list[TimetableAdminOut])
def admin_timetable(db: Session = Depends(get_db)):
    rows = db.scalars(select(TimetableEntry).order_by(TimetableEntry.weekday, TimetableEntry.start, TimetableEntry.id)).all()
    return [_tt_admin(r) for r in rows]


@router.post("/timetable", response_model=TimetableAdminOut, status_code=201)
def create_timetable(body: TimetableIn, db: Session = Depends(get_db)):
    e = TimetableEntry(**body.model_dump(), batch=_batch_label(db, body.course_id))
    db.add(e)
    db.commit()
    return _tt_admin(e)


@router.put("/timetable/{entry_id}", response_model=TimetableAdminOut)
def update_timetable(entry_id: int, body: TimetableIn, db: Session = Depends(get_db)):
    e = _get_or_404(db, TimetableEntry, entry_id, "Class")
    label = _batch_label(db, body.course_id)
    for k, v in body.model_dump().items():
        setattr(e, k, v)
    e.batch = label
    db.commit()
    return _tt_admin(e)


@router.delete("/timetable/{entry_id}", status_code=204)
def delete_timetable(entry_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, TimetableEntry, entry_id, "Class"))
    db.commit()


# ---------------- resources (free, series, pyq, notes, syllabus, books, blogs) ----------------
def _kind(kind: str):
    if kind not in RESOURCE_MODELS:
        raise HTTPException(404, "Unknown resource type.")
    return RESOURCE_MODELS[kind]


def _validated(kind: str, payload: dict) -> dict:
    try:
        return _kind(kind).model_validate(payload).model_dump(mode="json")
    except ValidationError as e:
        # Re-raise in FastAPI's own 422 shape so the frontend shows the same kind of message everywhere.
        raise HTTPException(422, [{"loc": ["body", *err["loc"]], "msg": err["msg"], "type": err["type"]} for err in e.errors()])


@router.get("/resources/{kind}")
def admin_resources(kind: str, db: Session = Depends(get_db)):
    _kind(kind)
    rows = db.scalars(select(Resource).where(Resource.kind == kind).order_by(Resource.position, Resource.id)).all()
    return [{"id": r.id, **r.data} for r in rows]


@router.post("/resources/{kind}", status_code=201)
def create_resource(kind: str, payload: dict = Body(...), db: Session = Depends(get_db)):
    data = _validated(kind, payload)
    last = db.scalar(select(func.max(Resource.position)).where(Resource.kind == kind))
    r = Resource(kind=kind, position=(last if last is not None else -1) + 1, data=data)
    db.add(r)
    db.commit()
    return {"id": r.id, **r.data}


@router.put("/resources/{kind}/{res_id}")
def update_resource(kind: str, res_id: int, payload: dict = Body(...), db: Session = Depends(get_db)):
    data = _validated(kind, payload)
    r = db.get(Resource, res_id)
    if r is None or r.kind != kind:
        raise HTTPException(404, "Item not found.")
    r.data = data
    db.commit()
    return {"id": r.id, **r.data}


@router.delete("/resources/{kind}/{res_id}", status_code=204)
def delete_resource(kind: str, res_id: int, db: Session = Depends(get_db)):
    _kind(kind)
    r = db.get(Resource, res_id)
    if r is None or r.kind != kind:
        raise HTTPException(404, "Item not found.")
    db.delete(r)
    db.commit()


# ---------------- jobs ----------------
def _job_out(j: Job) -> dict:
    return {"id": j.id, "organisation": j.organisation, "post": j.post, "category": j.category, "last_date": j.last_date.isoformat()}


@router.get("/jobs")
def admin_jobs(db: Session = Depends(get_db)):
    return [_job_out(j) for j in db.scalars(select(Job).order_by(Job.last_date, Job.id)).all()]


@router.post("/jobs", status_code=201)
def create_job(body: JobIn, db: Session = Depends(get_db)):
    j = Job(**body.model_dump())
    db.add(j)
    db.commit()
    return _job_out(j)


@router.put("/jobs/{job_id}")
def update_job(job_id: int, body: JobIn, db: Session = Depends(get_db)):
    j = _get_or_404(db, Job, job_id, "Job")
    for k, v in body.model_dump().items():
        setattr(j, k, v)
    db.commit()
    return _job_out(j)


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, Job, job_id, "Job"))
    db.commit()


# ---------------- quiz questions ----------------
@router.get("/questions", response_model=list[QuestionAdminOut])
def admin_questions(db: Session = Depends(get_db)):
    return db.scalars(select(Question).order_by(Question.id)).all()


@router.post("/questions", response_model=QuestionAdminOut, status_code=201)
def create_question(body: QuestionIn, db: Session = Depends(get_db)):
    q = Question(**body.model_dump())
    db.add(q)
    db.commit()
    return q


@router.put("/questions/{qid}", response_model=QuestionAdminOut)
def update_question(qid: int, body: QuestionIn, db: Session = Depends(get_db)):
    q = _get_or_404(db, Question, qid, "Question")
    for k, v in body.model_dump().items():
        setattr(q, k, v)
    db.commit()
    return q


@router.delete("/questions/{qid}", status_code=204)
def delete_question(qid: int, db: Session = Depends(get_db)):
    if (db.scalar(select(func.count(Question.id))) or 0) <= 1:
        raise HTTPException(409, "The quiz needs at least one question.")
    db.delete(_get_or_404(db, Question, qid, "Question"))
    db.commit()


# ---------------- messages ----------------
@router.get("/messages", response_model=list[MessageOut])
def admin_messages(db: Session = Depends(get_db)):
    return db.scalars(select(ContactMessage).order_by(ContactMessage.handled, ContactMessage.id.desc())).all()


@router.patch("/messages/{mid}", response_model=MessageOut)
def patch_message(mid: int, body: MessagePatch, db: Session = Depends(get_db)):
    m = _get_or_404(db, ContactMessage, mid, "Message")
    m.handled = body.handled
    db.commit()
    return m


@router.delete("/messages/{mid}", status_code=204)
def delete_message(mid: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, ContactMessage, mid, "Message"))
    db.commit()


# ---------------- users and enrolments ----------------
def _user_admin(db: Session, u: User) -> UserAdminOut:
    n = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.user_id == u.id)) or 0
    return UserAdminOut(id=u.id, name=u.name, email=u.email, role=u.role, is_active=u.is_active, created_at=u.created_at, enrollments=n)


@router.get("/users", response_model=list[UserAdminOut])
def admin_users(db: Session = Depends(get_db)):
    return [_user_admin(db, u) for u in db.scalars(select(User).order_by(User.role, User.id)).all()]


@router.post("/users", response_model=UserAdminOut, status_code=201)
def create_user(body: UserCreateIn, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.email == body.email)) is not None:
        raise HTTPException(409, "An account with this email already exists.")
    u = User(name=body.name, email=body.email, password_hash=hash_password(body.password), role=body.role)
    db.add(u)
    db.commit()
    return _user_admin(db, u)


@router.patch("/users/{uid}", response_model=UserAdminOut)
def patch_user(uid: int, body: UserPatch, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _get_or_404(db, User, uid, "User")
    if u.id == me.id and (body.is_active is False or (body.role and body.role != "admin")):
        raise HTTPException(400, "You cannot deactivate or demote your own account.")
    if body.is_active is not None and body.is_active != u.is_active:
        u.is_active = body.is_active
        u.token_version += 1  # end any open sessions straight away
    if body.role and body.role != u.role:
        u.role = body.role
        u.token_version += 1
    db.commit()
    return _user_admin(db, u)


@router.get("/enrollments", response_model=list[AdminEnrollmentOut])
def admin_enrollments(db: Session = Depends(get_db)):
    rows = db.scalars(select(Enrollment).order_by(Enrollment.id.desc())).all()
    return [AdminEnrollmentOut(id=e.id, student=e.user.name, email=e.user.email, course_title=e.course.title, amount=e.amount, status=e.status, created_at=e.created_at) for e in rows]
