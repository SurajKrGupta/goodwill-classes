from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import clock
from ..db import get_db
from ..models import ContactMessage, Course, Enrollment, Job, QuizAttempt, Resource, SiteSetting, TimetableEntry, User
from ..schemas import AttemptOut, ContactIn, CourseOut, EnrollIn, EnrollmentOut, JobOut, TimetableOut
from ..security import current_user, optional_user
from ..site_defaults import SITE_DEFAULT

router = APIRouter(prefix="/api", tags=["catalog"])

RESOURCE_KINDS = {"free", "series", "pyq", "notes", "syllabus", "books", "blogs"}
DAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def end_time(start: str, minutes: int) -> str:
    h, m = (int(x) for x in start.split(":"))
    t = h * 60 + m + minutes
    return f"{t // 60 % 24:02d}:{t % 60:02d}"


def timetable_out(r: TimetableEntry) -> TimetableOut:
    return TimetableOut(id=r.id, weekday=r.weekday, start=r.start, end=end_time(r.start, r.duration_min), subject=r.subject, topic=r.topic, batch=r.batch)


def _published_ids(db: Session) -> set[int]:
    return set(db.scalars(select(Course.id).where(Course.published.is_(True))).all())


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/site")
def site(db: Session = Depends(get_db)):
    row = db.get(SiteSetting, "site")
    return row.value if row else SITE_DEFAULT


@router.get("/categories", response_model=list[str])
def categories(db: Session = Depends(get_db)):
    # No DISTINCT: Postgres rejects ORDER BY columns that are not in a DISTINCT select list.
    rows = db.scalars(select(Course.category).where(Course.published.is_(True)).order_by(Course.id)).all()
    seen: list[str] = []
    for r in rows:
        if r not in seen:
            seen.append(r)
    return seen


@router.get("/courses", response_model=list[CourseOut])
def list_courses(category: str | None = None, db: Session = Depends(get_db)):
    q = select(Course).where(Course.published.is_(True)).order_by(Course.id)
    if category and category != "All":
        q = q.where(Course.category == category)
    return db.scalars(q).all()


@router.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None or (not course.published and not (user and user.role == "admin")):
        raise HTTPException(404, "Course not found.")
    return course


def _enrollment_out(e: Enrollment) -> EnrollmentOut:
    return EnrollmentOut(id=e.id, course_id=e.course_id, course_title=e.course.title, amount=e.amount, status=e.status, created_at=e.created_at)


@router.post("/courses/{course_id}/enroll", response_model=EnrollmentOut, status_code=201)
def enroll(course_id: int, _body: EnrollIn | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None or not course.published:
        raise HTTPException(404, "Course not found.")
    # Demo payment: replace with a gateway order and a webhook that flips status to "paid".
    enrollment = Enrollment(user_id=user.id, course_id=course.id, amount=course.price, status="paid")
    db.add(enrollment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You are already enrolled in this batch.")
    enrollment.course = course
    return _enrollment_out(enrollment)


@router.get("/me/enrollments", response_model=list[EnrollmentOut])
def my_enrollments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Enrollment).where(Enrollment.user_id == user.id).order_by(Enrollment.id.desc())).all()
    return [_enrollment_out(e) for e in rows]


@router.get("/me/dashboard")
def my_dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything a student needs on one page: their batches, this week's classes for those batches, recent attempts."""
    enrollments = db.scalars(select(Enrollment).where(Enrollment.user_id == user.id).order_by(Enrollment.id.desc())).all()
    mine = {e.course_id for e in enrollments}
    entries = db.scalars(select(TimetableEntry).order_by(TimetableEntry.start)).all()
    start = clock.today()
    week = []
    for i in range(7):
        d = start + timedelta(days=i)
        wd = (d.weekday() + 1) % 7  # Python Monday=0 -> Sunday=0
        rows = [timetable_out(e) for e in entries if e.weekday == wd and (e.course_id is None or e.course_id in mine)]
        week.append({"date": d.isoformat(), "weekday": wd, "label": DAY[wd], "entries": rows})
    attempts = db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id).order_by(QuizAttempt.id.desc()).limit(5)).all()
    return {
        "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role},
        "enrollments": [
            {"id": e.id, "course_id": e.course_id, "title": e.course.title, "category": e.course.category, "start_label": e.course.start_label,
             "hours": e.course.hours, "amount": e.amount, "created_at": e.created_at.isoformat()}
            for e in enrollments
        ],
        "week": week,
        "attempts": [AttemptOut.model_validate(a) for a in attempts],
    }


@router.get("/timetable", response_model=list[TimetableOut])
def timetable(day: int = Query(ge=0, le=6), db: Session = Depends(get_db)):
    published = _published_ids(db)
    rows = db.scalars(select(TimetableEntry).where(TimetableEntry.weekday == day).order_by(TimetableEntry.start, TimetableEntry.id)).all()
    return [timetable_out(r) for r in rows if r.course_id is None or r.course_id in published]


@router.get("/resources/{kind}")
def resources(kind: str, db: Session = Depends(get_db)):
    if kind not in RESOURCE_KINDS:
        raise HTTPException(404, "Unknown resource type.")
    rows = db.scalars(select(Resource).where(Resource.kind == kind).order_by(Resource.position, Resource.id)).all()
    return [{"id": r.id, **r.data} for r in rows]


@router.get("/jobs", response_model=list[JobOut])
def jobs(category: str | None = None, db: Session = Depends(get_db)):
    q = select(Job).order_by(Job.last_date, Job.id)
    if category and category != "All":
        q = q.where(Job.category == category)
    today = clock.today()
    out = []
    for j in db.scalars(q).all():
        left = (j.last_date - today).days
        status = "closed" if left < 0 else "closing" if left <= 7 else "open"
        out.append(JobOut(id=j.id, organisation=j.organisation, post=j.post, category=j.category, last_date=j.last_date.isoformat(), days_left=left, status=status))
    return out


@router.get("/job-categories", response_model=list[str])
def job_categories(db: Session = Depends(get_db)):
    return ["All"] + sorted(set(db.scalars(select(Job.category)).all()))


@router.post("/contact", status_code=201)
def contact(body: ContactIn, db: Session = Depends(get_db)):
    db.add(ContactMessage(name=body.name, phone=body.phone, email=body.email, message=body.message))
    db.commit()
    return {"received": True}
