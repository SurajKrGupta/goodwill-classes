import math

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Question, QuizAttempt, User
from ..schemas import (AttemptOut, BlueprintIn, BlueprintOut, QuestionOut, QuizResult, QuizReviewItem, QuizSubmit, RankIn, RankOut)
from ..security import current_user, optional_user

router = APIRouter(prefix="/api", tags=["practice"])

SUBJECTS = ["Quantitative Aptitude", "Reasoning", "English", "General Awareness", "Hindi", "Computer"]


@router.get("/quiz")
def quiz_info(db: Session = Depends(get_db)):
    questions = db.scalars(select(Question).order_by(Question.id)).all()
    return {
        "duration_seconds": 600,
        "plus": settings.quiz_plus,
        "minus": settings.quiz_minus,
        "questions": [QuestionOut.model_validate(q) for q in questions],  # answers are never sent
    }


@router.post("/quiz/submit", response_model=QuizResult)
def quiz_submit(body: QuizSubmit, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    questions = {q.id: q for q in db.scalars(select(Question)).all()}
    chosen: dict[int, int | None] = {}
    for a in body.answers:
        q = questions.get(a.question_id)
        if q is None:
            raise HTTPException(422, f"Unknown question {a.question_id}.")
        if a.question_id in chosen:
            raise HTTPException(422, f"Question {a.question_id} was answered twice.")
        if a.option is not None and not 0 <= a.option < len(q.options):
            raise HTTPException(422, f"Option {a.option} is not valid for question {a.question_id}.")
        chosen[a.question_id] = a.option

    right = wrong = skipped = 0
    review = []
    for qid in sorted(questions):
        q = questions[qid]
        pick = chosen.get(qid)
        if pick is None:
            skipped += 1
            ok = None
        elif pick == q.answer:
            right += 1
            ok = True
        else:
            wrong += 1
            ok = False
        review.append(QuizReviewItem(question_id=qid, text=q.text, options=q.options, chosen=pick, correct=q.answer, is_correct=ok, explanation=q.explanation))

    score = right * settings.quiz_plus - wrong * settings.quiz_minus
    attempted = right + wrong
    attempt = QuizAttempt(user_id=user.id if user else None, score=score, right=right, wrong=wrong, skipped=skipped)
    db.add(attempt)
    db.commit()
    return QuizResult(
        attempt_id=attempt.id, score=score, max_score=len(questions) * settings.quiz_plus, right=right, wrong=wrong, skipped=skipped,
        accuracy=round(right / attempted * 100, 1) if attempted else 0.0, saved_to_account=user is not None, review=review,
    )


@router.get("/me/attempts", response_model=list[AttemptOut])
def my_attempts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(QuizAttempt).where(QuizAttempt.user_id == user.id).order_by(QuizAttempt.id.desc())).all()


@router.post("/tools/rank", response_model=RankOut)
def rank(body: RankIn):
    score = body.right * body.mark - body.wrong * body.neg
    attempted = body.right + body.wrong
    z = (score - body.mean) / body.sd
    cdf = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return RankOut(
        score=round(score, 2), max_score=body.total * body.mark, attempted=attempted,
        accuracy=round(body.right / attempted * 100, 1) if attempted else 0.0,
        negative_loss=round(body.wrong * body.neg, 2), percentile=round(cdf * 100, 1),
        rank=max(1, round((1 - cdf) * body.pool)),
    )


@router.post("/tools/blueprint", response_model=BlueprintOut)
def blueprint(body: BlueprintIn):
    bad = [s for s in body.subjects if s not in SUBJECTS]
    if bad:
        raise HTTPException(422, f"Unknown subject: {bad[0]}.")
    base, extra = divmod(body.count, len(body.subjects))
    return BlueprintOut(
        count=body.count, minutes=math.ceil(body.count * body.seconds_per_question / 60), max_marks=body.count * body.mark, neg=body.neg,
        distribution=[{"subject": s, "questions": base + (1 if i < extra else 0)} for i, s in enumerate(body.subjects)],
    )


@router.get("/tools/subjects", response_model=list[str])
def subjects():
    return SUBJECTS
