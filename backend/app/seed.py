"""Sample catalogue. Replace with real content through an admin tool or SQL."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .clock import today
from .config import DEMO_ADMIN, DEMO_STUDENT, settings
from .models import Course, Job, Question, Resource, SiteSetting, TimetableEntry, User
from .security import hash_password
from .site_defaults import SITE_DEFAULT

# Which batch (index into COURSES) each short label in TIMETABLE belongs to. Others run for every batch.
BATCH_OF = {"SSC CGL · Vijay": 0, "Udaan": 1, "Rail Rath": 2, "ALP Technical": 3, "Shikshak": 4,
            "Gurukul": 5, "Rakshak": 6, "Arth": 8, "Pratham": 9}

COURSES = [
    ("SSC", "SSC CGL 2027 · Vijay Batch", 899, 1999, "Hindi + English", "Starts 1 Dec", 420,
     "Complete Tier-1 and Tier-2 coverage with daily practice sets.",
     ["Quant, Reasoning, English, GS", "Daily live class with recording", "40 sectional and 20 full mocks", "Handwritten PDF notes"]),
    ("SSC", "SSC MTS and Havaldar · Udaan Batch", 599, 1299, "Hindi", "Starts 28 Nov", 260,
     "Built around the MTS paper pattern, from basics to speed drills.",
     ["Maths, Reasoning, English, GS", "Live classes six days a week", "25 full mocks", "Previous year paper discussion"]),
    ("Railway", "RRB NTPC CBT-1 · Rail Rath Batch", 799, 1699, "Hindi", "Starts 5 Dec", 300,
     "Focused on railway-style GS, maths and reasoning with timed practice.",
     ["Maths, Reasoning, GS", "Current affairs every Sunday", "30 full mocks", "Revision capsules"]),
    ("Railway", "RRB ALP CBT-2 · Technical Trade Batch", 799, 1599, "Hindi + English", "Starts 30 Nov", 240,
     "Trade-wise technical coverage for ALP aspirants.",
     ["Electrician, Fitter, Diesel, Electronics trades", "Concept videos with diagrams", "Trade-wise mock tests", "Formula sheets"]),
    ("Teaching", "CTET and UPTET · Shikshak Batch", 499, 1199, "Hindi", "Starts 25 Nov", 280,
     "Child development, pedagogy, language and subject papers for Paper 1 and 2.",
     ["CDP and pedagogy deep dive", "Hindi and English language papers", "Topic-wise quizzes", "Previous year analysis"]),
    ("Teaching", "BPSC TRE · Gurukul Batch", 699, 1499, "Hindi", "Starts 3 Dec", 320,
     "Subject and general studies for school teacher recruitment.",
     ["General studies and Hindi", "Bihar special coverage", "20 full mocks", "Doubt sessions on weekends"]),
    ("Defence & Police", "Bihar Police Constable · Rakshak Batch", 599, 1299, "Hindi", "Starts 27 Nov", 200,
     "GK, maths, reasoning and current affairs for constable exams.",
     ["Daily GK and current affairs", "Maths and reasoning basics", "15 full mocks", "Physical test guidance notes"]),
    ("Defence & Police", "CAPF AC and SI · Veer Batch", 899, 1899, "Hindi + English", "Starts 2 Dec", 260,
     "Paper 1 and Paper 2 preparation with essay and comprehension practice.",
     ["General ability and intelligence", "Essay and comprehension writing", "Answer writing feedback", "12 full mocks"]),
    ("Banking", "IBPS PO and Clerk · Arth Batch", 999, 2199, "English + Hindi", "Starts 6 Dec", 350,
     "Prelims and mains with speed-building and banking awareness.",
     ["Quant, Reasoning, English", "Banking and economy awareness", "50 sectional tests", "Interview basics"]),
    ("Higher Ed", "UGC NET Paper 1 · Pratham Batch", 1499, 2999, "Hindi + English", "Starts 10 Dec", 180,
     "Teaching aptitude, research, reasoning, data interpretation and more.",
     ["All ten Paper 1 units", "Data interpretation drills", "Unit-wise tests", "Previous year solutions"]),
]

# weekday: 0 = Sunday ... 6 = Saturday. Entries are (start, subject, topic, batch)
TIMETABLE = {
    0: [("09:00", "Current Affairs", "Weekly revision", "All batches"), ("11:00", "Mock Test Discussion", "Sunday test review", "SSC and Railway"), ("16:00", "Doubt Session", "Open Q and A", "All batches")],
    1: [("08:00", "Quantitative Aptitude", "Percentage and ratio", "SSC CGL · Vijay"), ("10:00", "General Awareness", "Indian polity", "Rail Rath"), ("15:00", "Reasoning", "Number series", "Udaan"), ("18:00", "English", "Error spotting", "Arth")],
    2: [("08:00", "Quantitative Aptitude", "Profit and loss", "SSC CGL · Vijay"), ("10:00", "Child Development", "Piaget and Vygotsky", "Shikshak"), ("15:00", "Hindi", "Vyakaran: sandhi", "Gurukul"), ("18:00", "Reasoning", "Coding-decoding", "Arth")],
    3: [("08:00", "General Studies", "Medieval history", "Rakshak"), ("10:00", "Quantitative Aptitude", "Time and work", "Rail Rath"), ("15:00", "English", "Reading comprehension", "SSC CGL · Vijay"), ("18:00", "Computer Awareness", "Basics and MS Office", "All batches")],
    4: [("08:00", "Reasoning", "Syllogism", "SSC CGL · Vijay"), ("10:00", "Technical Trade", "Electrical machines", "ALP Technical"), ("15:00", "Maths", "Mensuration", "Udaan"), ("18:00", "Teaching Aptitude", "Paper 1 unit 1", "Pratham")],
    5: [("08:00", "General Science", "Physics: motion", "Rail Rath"), ("10:00", "Quantitative Aptitude", "Data interpretation", "Arth"), ("15:00", "English", "Vocabulary", "Udaan"), ("18:00", "Current Affairs", "Monthly capsule", "All batches")],
    6: [("08:00", "Geography", "Indian rivers and soils", "Rakshak"), ("10:00", "Pedagogy", "Inclusive education", "Shikshak"), ("15:00", "Quantitative Aptitude", "Geometry", "SSC CGL · Vijay"), ("18:00", "Mock Test", "Sectional test", "All batches")],
}

RESOURCES = {
    "free": [
        {"title": "Quant foundation", "subject": "Maths", "blurb": "Percentage, ratio, profit and loss", "lessons": 24},
        {"title": "Reasoning starter", "subject": "Reasoning", "blurb": "Series, coding-decoding, analogy", "lessons": 18},
        {"title": "English error spotting", "subject": "English", "blurb": "Rules with 200 solved examples", "lessons": 16},
        {"title": "Indian polity basics", "subject": "GS", "blurb": "Preamble to Parliament", "lessons": 20},
        {"title": "Hindi vyakaran", "subject": "Hindi", "blurb": "Sandhi, samas, ras and alankar", "lessons": 14},
        {"title": "Computer awareness", "subject": "Computer", "blurb": "Hardware, software, internet, MS Office", "lessons": 12},
    ],
    "series": [
        {"title": "SSC CGL Tier-1 mock pack", "blurb": "30 full tests · 10 sectional", "price": 399},
        {"title": "Railway NTPC and ALP pack", "blurb": "25 full tests · trade-wise sets", "price": 349},
        {"title": "Teaching exams pack", "blurb": "CTET, UPTET and BPSC TRE · 20 tests", "price": 299},
        {"title": "Banking prelims pack", "blurb": "40 sectional · 15 full tests", "price": 449},
    ],
    "pyq": [
        {"exam": "SSC CGL", "year": 2025, "paper": "Tier-1 · Shift 1", "questions": 100},
        {"exam": "SSC CGL", "year": 2024, "paper": "Tier-1 · Shift 2", "questions": 100},
        {"exam": "SSC MTS", "year": 2025, "paper": "Session 1", "questions": 90},
        {"exam": "RRB NTPC", "year": 2025, "paper": "CBT-1", "questions": 100},
        {"exam": "RRB ALP", "year": 2025, "paper": "CBT-2 · Part A", "questions": 75},
        {"exam": "CTET", "year": 2025, "paper": "Paper 1", "questions": 150},
        {"exam": "IBPS PO", "year": 2025, "paper": "Prelims", "questions": 100},
        {"exam": "UGC NET", "year": 2025, "paper": "Paper 1", "questions": 50},
    ],
    "notes": [
        {"title": "Percentage shortcuts", "subject": "Maths", "pages": 18},
        {"title": "Indian polity in one page each", "subject": "GS", "pages": 32},
        {"title": "Error spotting rules", "subject": "English", "pages": 14},
        {"title": "Coding-decoding patterns", "subject": "Reasoning", "pages": 20},
        {"title": "Child development summary", "subject": "Pedagogy", "pages": 26},
        {"title": "Vyakaran quick sheet", "subject": "Hindi", "pages": 12},
    ],
    "syllabus": [
        {"exam": "SSC CGL Tier-1", "subjects": ["General Intelligence and Reasoning", "General Awareness", "Quantitative Aptitude", "English Comprehension"]},
        {"exam": "Railway NTPC CBT-1", "subjects": ["Mathematics", "General Intelligence and Reasoning", "General Awareness"]},
        {"exam": "CTET Paper 1", "subjects": ["Child Development and Pedagogy", "Language I", "Language II", "Mathematics", "Environmental Studies"]},
        {"exam": "IBPS PO Prelims", "subjects": ["English Language", "Quantitative Aptitude", "Reasoning Ability"]},
    ],
    "books": [
        {"title": "Quant Practice Book", "subject": "Maths", "price": 249},
        {"title": "GS Capsule", "subject": "General studies", "price": 199},
        {"title": "Reasoning Workbook", "subject": "Reasoning", "price": 229},
        {"title": "English Grammar Handbook", "subject": "English", "price": 179},
    ],
    "blogs": [
        {"title": "How negative marking changes your attempt strategy", "read": "6 min read", "days_ago": 2},
        {"title": "A four-week plan for the last month before Tier-1", "read": "8 min read", "days_ago": 8},
        {"title": "Reading a notification: eligibility, age and dates", "read": "5 min read", "days_ago": 14},
        {"title": "Why error logs beat re-reading notes", "read": "4 min read", "days_ago": 20},
    ],
}

# (organisation, post, category, days from today until the last date)
JOBS = [
    ("SSC", "Combined Graduate Level", "SSC", 3),
    ("RRB", "Assistant Loco Pilot", "Railway", 9),
    ("State Police Board", "Constable", "Police", 15),
    ("IBPS", "Probationary Officer", "Banking", 21),
    ("State Teacher Board", "Primary Teacher", "Teaching", -4),
    ("CAPF", "Sub Inspector (LDCE)", "Defence", 28),
    ("UGC NET", "Assistant Professor eligibility", "Higher Ed", 12),
]

QUESTIONS = [
    ("General Awareness", "Article 21 of the Indian Constitution deals with:",
     ["Right to equality", "Protection of life and personal liberty", "Freedom of religion", "Right to education"], 1,
     "Article 21 protects life and personal liberty."),
    ("Quantitative Aptitude", "What is 15% of 240?", ["32", "34", "36", "40"], 2, "240 × 15 ÷ 100 = 36."),
    ("General Awareness", "Who was the first Governor-General of independent India?",
     ["C. Rajagopalachari", "Lord Mountbatten", "Lord Wavell", "Rajendra Prasad"], 1,
     "Lord Mountbatten served from August 1947 until June 1948."),
    ("Reasoning", "Find the next number: 2, 6, 12, 20, ?", ["28", "30", "32", "36"], 1,
     "Differences are 4, 6, 8, so the next difference is 10 and 20 + 10 = 30."),
    ("General Awareness", "Which river is known as the 'Sorrow of Bihar'?", ["Gandak", "Son", "Kosi", "Punpun"], 2,
     "The Kosi is known for shifting its course and flooding."),
    ("General Awareness", "The SI unit of force is:", ["Joule", "Newton", "Pascal", "Watt"], 1,
     "One newton is the force that gives 1 kg an acceleration of 1 m/s²."),
]


def seed_demo_accounts(db: Session) -> None:
    for email, password, name in (DEMO_ADMIN, DEMO_STUDENT):
        if db.scalar(select(User.id).where(User.email == email)) is None:
            role = "admin" if email == DEMO_ADMIN[0] else "student"
            db.add(User(name=name, email=email, password_hash=hash_password(password), role=role))
    db.commit()


def seed(db: Session) -> None:
    """Idempotent: fills each table only when it is empty."""
    if not db.scalar(select(Course.id).limit(1)):
        db.add_all(Course(category=c, title=t, price=p, mrp=m, language=l, start_label=s, hours=h, description=d, features=f, published=True)
                   for c, t, p, m, l, s, h, d, f in COURSES)
        db.flush()
    if not db.scalar(select(TimetableEntry.id).limit(1)):
        ids = db.scalars(select(Course.id).order_by(Course.id)).all()
        db.add_all(TimetableEntry(weekday=day, start=st, subject=sub, topic=top, batch=b,
                                  course_id=ids[BATCH_OF[b]] if b in BATCH_OF and BATCH_OF[b] < len(ids) else None)
                   for day, rows in TIMETABLE.items() for st, sub, top, b in rows)
    if not db.scalar(select(Resource.id).limit(1)):
        for kind, rows in RESOURCES.items():
            for i, row in enumerate(rows):
                data = dict(row)
                if kind == "blogs":
                    data["published"] = (today() - timedelta(days=data.pop("days_ago"))).isoformat()
                db.add(Resource(kind=kind, position=i, data=data))
    if not db.scalar(select(Job.id).limit(1)):
        db.add_all(Job(organisation=o, post=p, category=c, last_date=today() + timedelta(days=d)) for o, p, c, d in JOBS)
    if not db.scalar(select(Question.id).limit(1)):
        db.add_all(Question(subject=s, text=t, options=o, answer=a, explanation=e) for s, t, o, a, e in QUESTIONS)
    if db.get(SiteSetting, "site") is None:
        db.add(SiteSetting(key="site", value=SITE_DEFAULT))
    db.commit()
    if settings.demo_accounts:
        seed_demo_accounts(db)
