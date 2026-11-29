import math


def quiz(client):
    return client.get("/api/quiz").json()


def correct_map(client):
    """Reads the answer key by submitting an empty attempt (the review lists correct options)."""
    review = client.post("/api/quiz/submit", json={"answers": []}).json()["review"]
    return {r["question_id"]: r["correct"] for r in review}


def test_quiz_never_leaks_answers(client):
    data = quiz(client)
    assert data["plus"] == 2 and data["minus"] == 0.5 and len(data["questions"]) == 6
    for q in data["questions"]:
        assert set(q) == {"id", "subject", "text", "options"}


def test_quiz_all_correct(client):
    key = correct_map(client)
    r = client.post("/api/quiz/submit", json={"answers": [{"question_id": k, "option": v} for k, v in key.items()]}).json()
    assert (r["score"], r["max_score"], r["right"], r["wrong"], r["skipped"], r["accuracy"]) == (12.0, 12.0, 6, 0, 0, 100.0)
    assert all(item["is_correct"] is True for item in r["review"])


def test_quiz_negative_marking_and_skips(client):
    key = correct_map(client)
    ids = sorted(key)
    answers = [
        {"question_id": ids[0], "option": key[ids[0]]},                 # right  +2
        {"question_id": ids[1], "option": key[ids[1]]},                 # right  +2
        {"question_id": ids[2], "option": (key[ids[2]] + 1) % 4},       # wrong  -0.5
        {"question_id": ids[3], "option": None},                        # skipped
    ]                                                                   # ids[4], ids[5] not sent: skipped
    r = client.post("/api/quiz/submit", json={"answers": answers}).json()
    assert (r["right"], r["wrong"], r["skipped"]) == (2, 1, 3)
    assert r["score"] == 3.5
    assert r["accuracy"] == 66.7
    states = {i["question_id"]: i["is_correct"] for i in r["review"]}
    assert states[ids[0]] is True and states[ids[2]] is False and states[ids[3]] is None


def test_quiz_all_wrong_can_go_negative(client):
    key = correct_map(client)
    r = client.post("/api/quiz/submit", json={"answers": [{"question_id": k, "option": (v + 1) % 4} for k, v in key.items()]}).json()
    assert r["score"] == -3.0 and r["accuracy"] == 0.0


def test_quiz_rejects_bad_payloads(client):
    ids = sorted(correct_map(client))
    assert client.post("/api/quiz/submit", json={"answers": [{"question_id": 9999, "option": 0}]}).status_code == 422
    assert client.post("/api/quiz/submit", json={"answers": [{"question_id": ids[0], "option": 0}, {"question_id": ids[0], "option": 1}]}).status_code == 422
    assert client.post("/api/quiz/submit", json={"answers": [{"question_id": ids[0], "option": 4}]}).status_code == 422
    assert client.post("/api/quiz/submit", json={"answers": [{"question_id": ids[0], "option": -1}]}).status_code == 422
    assert client.post("/api/quiz/submit", json={}).status_code == 422


def test_attempts_saved_only_when_signed_in(client, signup):
    key = correct_map(client)  # anonymous attempt
    headers, _ = signup()
    assert client.get("/api/me/attempts").status_code == 401
    assert client.get("/api/me/attempts", headers=headers).json() == []

    ans = {"answers": [{"question_id": k, "option": v} for k, v in key.items()]}
    anon = client.post("/api/quiz/submit", json=ans).json()
    mine = client.post("/api/quiz/submit", json=ans, headers=headers).json()
    assert anon["saved_to_account"] is False and mine["saved_to_account"] is True

    attempts = client.get("/api/me/attempts", headers=headers).json()
    assert len(attempts) == 1 and attempts[0]["id"] == mine["attempt_id"] and attempts[0]["score"] == 12.0


def test_quiz_with_bad_token_is_401_not_silently_anonymous(client):
    r = client.post("/api/quiz/submit", json={"answers": []}, headers={"Authorization": "Bearer junk"})
    assert r.status_code == 401


RANK = {"total": 100, "mark": 2, "neg": 0.5, "right": 62, "wrong": 14, "mean": 95, "sd": 28, "pool": 150000}


def test_rank_math(client):
    r = client.post("/api/tools/rank", json=RANK)
    assert r.status_code == 200
    out = r.json()
    assert out["score"] == 117.0 and out["max_score"] == 200.0 and out["attempted"] == 76
    assert out["negative_loss"] == 7.0 and out["accuracy"] == 81.6
    z = (117 - 95) / 28
    cdf = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    assert out["percentile"] == round(cdf * 100, 1)
    assert out["rank"] == round((1 - cdf) * 150000)
    assert 30000 < out["rank"] < 35000


def test_rank_at_the_mean_is_median(client):
    out = client.post("/api/tools/rank", json={**RANK, "right": 50, "wrong": 10, "mean": 95, "sd": 28, "pool": 1000}).json()
    assert out["score"] == 95.0 and out["percentile"] == 50.0 and out["rank"] == 500


def test_rank_is_never_below_one(client):
    out = client.post("/api/tools/rank", json={**RANK, "right": 100, "wrong": 0, "mean": 20, "sd": 5}).json()
    assert out["rank"] == 1


def test_rank_zero_attempts(client):
    out = client.post("/api/tools/rank", json={**RANK, "right": 0, "wrong": 0}).json()
    assert out["accuracy"] == 0.0 and out["score"] == 0.0


def test_rank_validation(client):
    assert client.post("/api/tools/rank", json={**RANK, "right": 90, "wrong": 20}).status_code == 422
    assert client.post("/api/tools/rank", json={**RANK, "sd": 0}).status_code == 422
    assert client.post("/api/tools/rank", json={**RANK, "pool": 0}).status_code == 422
    assert client.post("/api/tools/rank", json={**RANK, "right": -1}).status_code == 422
    assert client.post("/api/tools/rank", json={**RANK, "total": 0}).status_code == 422
    assert client.post("/api/tools/rank", json={"total": 100}).status_code == 422


BP = {"subjects": ["Quantitative Aptitude", "Reasoning", "English", "General Awareness"], "count": 50, "mark": 1, "neg": 0.25, "seconds_per_question": 45}


def test_blueprint(client):
    out = client.post("/api/tools/blueprint", json=BP).json()
    assert out["minutes"] == 38 and out["max_marks"] == 50 and out["neg"] == 0.25
    counts = [d["questions"] for d in out["distribution"]]
    assert counts == [13, 13, 12, 12] and sum(counts) == 50


def test_blueprint_minutes_round_up_not_to_even(client):
    # 30 questions x 45 s = 22.5 min. Python's round() would give 22 (half to even); students must get 23.
    assert client.post("/api/tools/blueprint", json={**BP, "count": 30}).json()["minutes"] == 23
    assert client.post("/api/tools/blueprint", json={**BP, "count": 10, "seconds_per_question": 30}).json()["minutes"] == 5
    assert client.post("/api/tools/blueprint", json={**BP, "count": 11, "seconds_per_question": 30}).json()["minutes"] == 6


def test_blueprint_always_sums_to_count(client):
    for n in (10, 15, 35, 55, 95, 100):
        out = client.post("/api/tools/blueprint", json={**BP, "count": n, "subjects": BP["subjects"][:3]}).json()
        assert sum(d["questions"] for d in out["distribution"]) == n


def test_blueprint_validation(client):
    assert client.post("/api/tools/blueprint", json={**BP, "subjects": []}).status_code == 422
    assert client.post("/api/tools/blueprint", json={**BP, "subjects": ["Astrology"]}).status_code == 422
    assert client.post("/api/tools/blueprint", json={**BP, "subjects": ["English", "English"]}).status_code == 422
    assert client.post("/api/tools/blueprint", json={**BP, "count": 5}).status_code == 422
    assert client.post("/api/tools/blueprint", json={**BP, "count": 101}).status_code == 422
    assert client.post("/api/tools/blueprint", json={**BP, "neg": 2}).status_code == 422
    assert client.post("/api/tools/blueprint", json={**BP, "seconds_per_question": 5}).status_code == 422
    assert client.get("/api/tools/subjects").json()[0] == "Quantitative Aptitude"
