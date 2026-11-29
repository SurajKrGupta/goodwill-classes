from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .security import check_password_policy, normalize_phone

HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


def _clean(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("This field cannot be empty.")
    return v


# ======================= auth =======================
class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str

    v_name = field_validator("name")(lambda cls, v: _clean(v))
    v_pw = field_validator("password")(lambda cls, v: check_password_policy(v))

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str

    v_pw = field_validator("new_password")(lambda cls, v: check_password_policy(v))


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: Literal["student", "admin"]


class TokenOut(BaseModel):
    token: str
    user: UserOut


# ======================= public catalogue =======================
class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    category: str
    title: str
    price: int
    mrp: int
    language: str
    start_label: str
    hours: int
    description: str
    features: list[str]


class EnrollIn(BaseModel):
    payment_method: Literal["demo"] = "demo"


class EnrollmentOut(BaseModel):
    id: int
    course_id: int
    course_title: str
    amount: int
    status: str
    created_at: datetime


class TimetableOut(BaseModel):
    id: int
    weekday: int
    start: str
    end: str
    subject: str
    topic: str
    batch: str


class JobOut(BaseModel):
    id: int
    organisation: str
    post: str
    category: str
    last_date: str
    days_left: int
    status: Literal["open", "closing", "closed"]


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject: str
    text: str
    options: list[str]


class QuizAnswer(BaseModel):
    question_id: int
    option: int | None = None


class QuizSubmit(BaseModel):
    answers: list[QuizAnswer] = Field(max_length=200)


class QuizReviewItem(BaseModel):
    question_id: int
    text: str
    options: list[str]
    chosen: int | None
    correct: int
    is_correct: bool | None
    explanation: str


class QuizResult(BaseModel):
    attempt_id: int
    score: float
    max_score: float
    right: int
    wrong: int
    skipped: int
    accuracy: float
    saved_to_account: bool
    review: list[QuizReviewItem]


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    score: float
    right: int
    wrong: int
    skipped: int
    created_at: datetime


class RankIn(BaseModel):
    total: int = Field(ge=1, le=1000)
    mark: float = Field(gt=0, le=10)
    neg: float = Field(ge=0, le=10)
    right: int = Field(ge=0)
    wrong: int = Field(ge=0)
    mean: float
    sd: float = Field(gt=0)
    pool: int = Field(ge=1, le=100_000_000)

    @model_validator(mode="after")
    def _counts(self):
        if self.right + self.wrong > self.total:
            raise ValueError("Correct plus wrong answers cannot be more than total questions.")
        return self


class RankOut(BaseModel):
    score: float
    max_score: float
    attempted: int
    accuracy: float
    negative_loss: float
    percentile: float
    rank: int


class BlueprintIn(BaseModel):
    subjects: list[str] = Field(min_length=1, max_length=8)
    count: int = Field(ge=10, le=100)
    mark: float = Field(gt=0, le=10)
    neg: float = Field(ge=0, le=10)
    seconds_per_question: int = Field(ge=20, le=120)

    @model_validator(mode="after")
    def _check(self):
        if len(set(self.subjects)) != len(self.subjects):
            raise ValueError("Each subject can be chosen once.")
        if self.neg > self.mark:
            raise ValueError("Negative marks cannot be more than marks for a correct answer.")
        return self


class BlueprintOut(BaseModel):
    count: int
    minutes: int
    max_marks: float
    neg: float
    distribution: list[dict]


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    phone: str
    email: EmailStr | None = None
    message: str = Field(min_length=1, max_length=120)

    v_strip = field_validator("name", "message")(lambda cls, v: _clean(v))

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("email", mode="before")
    @classmethod
    def _blank_email(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


# ======================= site content =======================
def _url_or_blank(v: str) -> str:
    v = v.strip()
    if v and not (v.startswith(("http://", "https://")) and " " not in v and len(v) <= 300):
        raise ValueError("Links must start with http:// or https://")
    return v


class Brand(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class Hero(BaseModel):
    eyebrow: str = Field(min_length=1, max_length=60)
    headline: str = Field(min_length=1, max_length=120)
    highlight: str = Field(default="", max_length=40)
    lede: str = Field(min_length=1, max_length=300)
    primary_cta: str = Field(min_length=1, max_length=30)
    secondary_cta: str = Field(min_length=1, max_length=30)
    facts: list[str] = Field(max_length=6)

    @field_validator("facts")
    @classmethod
    def _facts(cls, v: list[str]) -> list[str]:
        v = [x.strip() for x in v if x.strip()]
        if any(len(x) > 80 for x in v):
            raise ValueError("Each point must be 80 characters or fewer.")
        return v

    @model_validator(mode="after")
    def _hl(self):
        if self.highlight and self.highlight not in self.headline:
            raise ValueError("The highlighted word must appear in the headline.")
        return self


class ContactInfo(BaseModel):
    heading: str = Field(min_length=1, max_length=80)
    blurb: str = Field(min_length=1, max_length=300)
    email: EmailStr
    phone: str = Field(min_length=1, max_length=30)


class Footer(BaseModel):
    tagline: str = Field(min_length=1, max_length=160)
    copyright: str = Field(min_length=1, max_length=160)


class Social(BaseModel):
    youtube: str = ""
    instagram: str = ""
    telegram: str = ""
    facebook: str = ""

    v_urls = field_validator("youtube", "instagram", "telegram", "facebook")(lambda cls, v: _url_or_blank(v))


class Announcement(BaseModel):
    enabled: bool = False
    text: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def _need_text(self):
        if self.enabled and not self.text.strip():
            raise ValueError("Write the announcement text, or switch the banner off.")
        return self


class SiteContent(BaseModel):
    brand: Brand
    hero: Hero
    contact: ContactInfo
    footer: Footer
    social: Social
    announcement: Announcement


# ======================= admin =======================
class CourseIn(BaseModel):
    category: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=160)
    price: int = Field(ge=0, le=1_000_000)
    mrp: int = Field(ge=0, le=1_000_000)
    language: str = Field(min_length=1, max_length=40)
    start_label: str = Field(min_length=1, max_length=40)
    hours: int = Field(ge=1, le=5000)
    description: str = Field(min_length=1, max_length=600)
    features: list[str] = Field(min_length=1, max_length=8)
    published: bool = True

    v_strip = field_validator("category", "title", "language", "start_label", "description")(lambda cls, v: _clean(v))

    @field_validator("features")
    @classmethod
    def _features(cls, v: list[str]) -> list[str]:
        v = [x.strip() for x in v if x.strip()]
        if not v:
            raise ValueError("Add at least one feature.")
        if any(len(x) > 120 for x in v):
            raise ValueError("Each feature must be 120 characters or fewer.")
        return v

    @model_validator(mode="after")
    def _mrp(self):
        if self.mrp < self.price:
            raise ValueError("MRP cannot be lower than the selling price.")
        return self


class CourseAdminOut(CourseOut):
    published: bool
    enrollments: int


class TimetableIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start: str = Field(pattern=HHMM)
    duration_min: int = Field(ge=15, le=300)
    subject: str = Field(min_length=1, max_length=80)
    topic: str = Field(min_length=1, max_length=120)
    course_id: int | None = None  # None = every batch

    v_strip = field_validator("subject", "topic")(lambda cls, v: _clean(v))


class TimetableAdminOut(TimetableOut):
    course_id: int | None
    duration_min: int


class JobIn(BaseModel):
    organisation: str = Field(min_length=1, max_length=80)
    post: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=40)
    last_date: date

    v_strip = field_validator("organisation", "post", "category")(lambda cls, v: _clean(v))


class QuestionIn(BaseModel):
    subject: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int = Field(ge=0)
    explanation: str = Field(min_length=1, max_length=500)

    v_strip = field_validator("subject", "text", "explanation")(lambda cls, v: _clean(v))

    @field_validator("options")
    @classmethod
    def _options(cls, v: list[str]) -> list[str]:
        v = [x.strip() for x in v]
        if any(not x for x in v):
            raise ValueError("Options cannot be blank.")
        if len(set(v)) != len(v):
            raise ValueError("Options must all be different.")
        return v

    @model_validator(mode="after")
    def _answer(self):
        if self.answer >= len(self.options):
            raise ValueError("The correct option must be one of the options.")
        return self


class QuestionAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject: str
    text: str
    options: list[str]
    answer: int
    explanation: str


class _Res(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FreeRes(_Res):
    title: str = Field(min_length=1, max_length=120)
    subject: str = Field(min_length=1, max_length=40)
    blurb: str = Field(min_length=1, max_length=200)
    lessons: int = Field(ge=1, le=1000)


class SeriesRes(_Res):
    title: str = Field(min_length=1, max_length=120)
    blurb: str = Field(min_length=1, max_length=200)
    price: int = Field(ge=0, le=1_000_000)


class PyqRes(_Res):
    exam: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1990, le=2100)
    paper: str = Field(min_length=1, max_length=80)
    questions: int = Field(ge=1, le=1000)


class NotesRes(_Res):
    title: str = Field(min_length=1, max_length=120)
    subject: str = Field(min_length=1, max_length=40)
    pages: int = Field(ge=1, le=5000)


class SyllabusRes(_Res):
    exam: str = Field(min_length=1, max_length=80)
    subjects: list[str] = Field(min_length=1, max_length=30)

    @field_validator("subjects")
    @classmethod
    def _subjects(cls, v: list[str]) -> list[str]:
        v = [x.strip() for x in v if x.strip()]
        if not v:
            raise ValueError("Add at least one subject.")
        return v


class BooksRes(_Res):
    title: str = Field(min_length=1, max_length=120)
    subject: str = Field(min_length=1, max_length=40)
    price: int = Field(ge=0, le=1_000_000)


class BlogsRes(_Res):
    title: str = Field(min_length=1, max_length=160)
    read: str = Field(min_length=1, max_length=30)
    published: date


RESOURCE_MODELS: dict[str, type[_Res]] = {
    "free": FreeRes, "series": SeriesRes, "pyq": PyqRes, "notes": NotesRes,
    "syllabus": SyllabusRes, "books": BooksRes, "blogs": BlogsRes,
}


class UserCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str
    role: Literal["student", "admin"] = "student"

    v_name = field_validator("name")(lambda cls, v: _clean(v))
    v_pw = field_validator("password")(lambda cls, v: check_password_policy(v))

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.lower()


class UserPatch(BaseModel):
    is_active: bool | None = None
    role: Literal["student", "admin"] | None = None


class UserAdminOut(UserOut):
    is_active: bool
    created_at: datetime
    enrollments: int


class AdminEnrollmentOut(BaseModel):
    id: int
    student: str
    email: str
    course_title: str
    amount: int
    status: str
    created_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    phone: str
    email: str | None
    message: str
    handled: bool
    created_at: datetime


class MessagePatch(BaseModel):
    handled: bool
