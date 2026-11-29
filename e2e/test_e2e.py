"""End-to-end tests: real server, real database, real Chromium."""
import re

import pytest
from playwright.sync_api import expect

from conftest import PW, login_ui


def open_home(page):
    page.goto("/")
    expect(page.get_by_role("heading", level=1)).to_contain_text("Prepare with goodwill")
    expect(page.get_by_test_id("course-grid").locator("article")).to_have_count(10)


@pytest.fixture(autouse=True)
def no_runtime_problems(page):
    yield
    assert page.problems == [], page.problems


# ---------- page load, navigation, theme ----------

def test_home_page_loads_with_live_data(page):
    open_home(page)
    expect(page).to_have_title("Goodwill Classes")
    expect(page.get_by_role("tab", name=re.compile("Today"))).to_have_count(1)
    expect(page.locator("#free article")).to_have_count(6)
    expect(page.get_by_test_id("jobs-body").locator("tr")).to_have_count(7)


def test_spa_fallback_api_404_and_no_path_traversal(page, server):
    r = page.request.get("/some/client/route")
    assert r.status == 200 and "<div id=\"root\">" in r.text()
    r = page.request.get("/api/does-not-exist")
    assert r.status == 404 and r.headers["content-type"].startswith("application/json")
    r = page.request.get("/..%2f..%2f..%2f..%2fetc%2fpasswd")
    assert "root:" not in r.text()
    assert page.request.get("/assets/missing.js").status == 404


def test_omr_bubbles_toggle(page):
    open_home(page)
    count = page.get_by_test_id("omr-count")
    expect(count).to_have_text("3 of 5 marked")
    page.get_by_role("button", name="Question 2, option C").click()
    expect(count).to_have_text("4 of 5 marked")
    page.get_by_role("button", name="Question 2, option C").click()
    expect(count).to_have_text("3 of 5 marked")
    page.get_by_role("button", name="Question 1, option A").click()  # change answer on a marked row
    expect(count).to_have_text("3 of 5 marked")
    expect(page.get_by_role("button", name="Question 1, option B")).to_have_attribute("aria-pressed", "false")


def test_theme_toggle(page):
    open_home(page)
    page.get_by_role("button", name="Toggle light or dark theme").click()
    first = page.evaluate("document.documentElement.getAttribute('data-theme')")
    page.get_by_role("button", name="Toggle light or dark theme").click()
    second = page.evaluate("document.documentElement.getAttribute('data-theme')")
    assert {first, second} == {"light", "dark"}


def test_more_menu_opens_the_right_tab(page):
    open_home(page)
    page.get_by_role("button", name=re.compile("More")).click()
    page.get_by_role("link", name="Books").click()
    expect(page.get_by_role("tab", name="Books")).to_have_attribute("aria-selected", "true")
    expect(page.locator("#resources .card")).to_have_count(4)
    expect(page.locator("#resources")).to_be_in_viewport()
    page.get_by_role("button", name=re.compile("More")).click()
    page.get_by_role("link", name="Score & Rank Calculator").click()
    expect(page.get_by_role("tab", name="Score & Rank")).to_have_attribute("aria-selected", "true")


@pytest.mark.parametrize("width", [360, 390])
def test_mobile_layout_and_menu(browser, server, width):
    ctx = browser.new_context(viewport={"width": width, "height": 800}, base_url=server["base"])
    host = server["base"].split("//")[1]
    ctx.route(lambda u: u.split("/")[2] != host, lambda r: r.abort())
    page = ctx.new_page()
    page.goto("/")
    expect(page.get_by_test_id("course-grid").locator("article")).to_have_count(10)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "page scrolls sideways"
    expect(page.get_by_role("link", name="Paid Classes")).to_be_hidden()
    page.get_by_role("button", name="Open menu").click()
    page.get_by_role("link", name="Paid Classes").click()
    expect(page.locator("#courses")).to_be_in_viewport()
    expect(page.get_by_role("link", name="Paid Classes")).to_be_hidden()  # menu closed after navigating
    ctx.close()


# ---------- courses ----------

def test_category_filter(page):
    open_home(page)
    grid = page.get_by_test_id("course-grid").locator("article")
    chips = page.locator("#courses").get_by_role("group", name="Filter batches by exam")
    chips.get_by_role("button", name="SSC", exact=True).click()
    expect(grid).to_have_count(2)
    expect(grid.first).to_contain_text("SSC CGL 2027")
    chips.get_by_role("button", name="Railway", exact=True).click()
    expect(grid).to_have_count(2)
    chips.get_by_role("button", name="All", exact=True).click()
    expect(grid).to_have_count(10)


def test_course_details_modal(page):
    open_home(page)
    page.get_by_test_id("course-grid").locator("article").first.get_by_role("button", name="View details").click()
    dlg = page.get_by_role("dialog")
    expect(dlg).to_contain_text("SSC CGL 2027 · Vijay Batch")
    expect(dlg).to_contain_text("₹899")
    expect(dlg).to_contain_text("Handwritten PDF notes")
    page.keyboard.press("Escape")
    expect(dlg).to_be_hidden()


def test_enrol_flow_signed_out_then_sign_up_then_enrol(page, new_email, db):
    open_home(page)
    email = new_email()
    page.get_by_test_id("course-grid").locator("article").nth(4).get_by_role("button", name="View details").click()
    dlg = page.get_by_role("dialog")
    expect(dlg).to_contain_text("CTET and UPTET")
    dlg.get_by_role("button", name="Enrol now").click()

    # Not signed in: sign-up dialog opens, and after signing up we land back on the same batch.
    expect(page.get_by_role("dialog", name="Create your account")).to_be_visible()
    auth = page.get_by_role("dialog")
    auth.get_by_label("Full name").fill("Priya Sharma")
    auth.get_by_label("Email").fill(email)
    auth.get_by_label("Password", exact=True).fill("Passw0rd!")
    auth.get_by_role("button", name="Create account").click()

    expect(page.get_by_role("dialog", name="Batch details")).to_contain_text("CTET and UPTET")
    page.get_by_role("dialog").get_by_role("button", name="Enrol now").click()
    expect(page.get_by_test_id("enrolled")).to_contain_text("You are enrolled in CTET and UPTET · Shikshak Batch")
    expect(page.get_by_test_id("enrolled")).to_contain_text("₹499")

    rows = db("select e.amount, e.status from enrollments e join users u on u.id = e.user_id where u.email = ?", email)
    assert rows == [(499, "paid")]
    assert db("select role from users where email = ?", email) == [("student",)]

    page.keyboard.press("Escape")
    page.get_by_role("link", name="My dashboard").click()
    expect(page).to_have_url(re.compile(r"/dashboard$"))
    expect(page.get_by_test_id("my-batches")).to_contain_text("CTET and UPTET · Shikshak Batch")


def test_cannot_enrol_twice(page, signup):
    open_home(page)
    signup()
    for attempt in (1, 2):
        page.get_by_test_id("course-grid").locator("article").nth(1).get_by_role("button", name="View details").click()
        page.get_by_role("dialog").get_by_role("button", name="Enrol now").click()
        if attempt == 1:
            expect(page.get_by_test_id("enrolled")).to_be_visible()
            page.keyboard.press("Escape")
        else:
            expect(page.get_by_role("dialog").get_by_role("alert")).to_have_text("You are already enrolled in this batch.")


# ---------- auth ----------

def test_session_survives_reload_and_sign_out_clears_it(page, signup):
    open_home(page)
    signup(name="Meena Devi")
    page.reload()
    expect(page.get_by_role("button", name="Hi, Meena")).to_be_visible()
    page.get_by_role("button", name="Hi, Meena").click()
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("button", name="Sign up", exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_role("button", name="Sign up", exact=True)).to_be_visible()
    assert page.evaluate("localStorage.getItem('gw_token')") is None


def test_sign_in_existing_user(page, signup):
    open_home(page)
    email = signup(name="Kiran Raj")
    page.get_by_role("button", name="Hi, Kiran").click()
    page.get_by_role("button", name="Sign out").click()
    login_ui(page, email.upper(), PW, "Kiran")          # email is not case sensitive


def test_auth_error_messages(page, signup, new_email):
    open_home(page)
    existing = signup(name="Old User")
    page.get_by_role("button", name="Hi, Old").click()
    page.get_by_role("button", name="Sign out").click()

    page.get_by_role("button", name="Sign in", exact=True).click()
    dlg = page.get_by_role("dialog")
    alert = dlg.get_by_role("alert")
    submit = dlg.get_by_role("button", name="Sign in", exact=True)
    submit.click()
    expect(alert).to_have_text("Enter a valid email address.")
    dlg.get_by_label("Email").fill("someone@example.com")
    submit.click()
    expect(alert).to_have_text("Enter your password.")

    dlg.get_by_label("Password", exact=True).fill("Wrong-pass1")           # unknown account and wrong password look the same
    submit.click()
    expect(alert).to_have_text("Incorrect email or password.")
    dlg.get_by_label("Email").fill(existing)
    submit.click()
    expect(alert).to_have_text("Incorrect email or password.")

    dlg.get_by_role("button", name="Create a new account").click()
    create = dlg.get_by_role("button", name="Create account")
    create.click()
    expect(alert).to_have_text("Enter your name.")
    dlg.get_by_label("Full name").fill("Someone")
    dlg.get_by_label("Password", exact=True).fill("short")
    create.click()
    expect(alert).to_contain_text("at least 8 characters")
    dlg.get_by_label("Password", exact=True).fill("Passw0rd!")
    create.click()                                                           # email already registered
    expect(alert).to_contain_text("already exists")

    dlg.get_by_label("Show password").check()
    expect(dlg.get_by_label("Password", exact=True)).to_have_attribute("type", "text")
    dlg.get_by_label("Email").fill(new_email())
    create.click()
    expect(page.get_by_role("button", name="Hi, Someone")).to_be_visible()


def test_account_locks_after_repeated_wrong_passwords(page, signup):
    open_home(page)
    email = signup(name="Lock Me")
    page.get_by_role("button", name="Hi, Lock").click()
    page.get_by_role("button", name="Sign out").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    dlg = page.get_by_role("dialog")
    dlg.get_by_label("Email").fill(email)
    for _ in range(5):
        dlg.get_by_label("Password", exact=True).fill("Wrong-pass1")
        dlg.get_by_role("button", name="Sign in", exact=True).click()
        expect(dlg.get_by_role("alert")).to_have_text("Incorrect email or password.")
    dlg.get_by_label("Password", exact=True).fill(PW)                       # the right password no longer works for a while
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(dlg.get_by_role("alert")).to_contain_text("Too many failed attempts")
    expect(page.get_by_role("button", name="Hi, Lock")).to_have_count(0)


def test_change_password(page, signup):
    open_home(page)
    email = signup(name="Pooja Rao")
    page.get_by_role("button", name="Hi, Pooja").click()
    page.get_by_role("button", name="Change password").click()
    form = page.get_by_role("form", name="Change password")
    form.get_by_label("Current password").fill("Wrong-pass1")
    form.get_by_label("New password").fill("Brand-new-1")
    form.get_by_role("button", name="Save password").click()
    expect(form.get_by_role("alert")).to_have_text("Current password is incorrect.")
    form.get_by_label("Current password").fill(PW)
    form.get_by_label("New password").fill("short")
    form.get_by_role("button", name="Save password").click()
    expect(form.get_by_role("alert")).to_contain_text("at least 8 characters")
    form.get_by_label("New password").fill("Brand-new-1")
    form.get_by_role("button", name="Save password").click()
    expect(page.get_by_role("status").filter(has_text="Password changed")).to_be_visible()
    page.reload()
    expect(page.get_by_role("button", name="Hi, Pooja")).to_be_visible()    # this device stays signed in

    page.get_by_role("button", name="Hi, Pooja").click()
    page.get_by_role("button", name="Sign out").click()
    page.get_by_role("button", name="Sign in", exact=True).click()
    dlg = page.get_by_role("dialog")
    dlg.get_by_label("Email").fill(email)
    dlg.get_by_label("Password", exact=True).fill(PW)
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(dlg.get_by_role("alert")).to_have_text("Incorrect email or password.")
    dlg.get_by_label("Password", exact=True).fill("Brand-new-1")
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.get_by_role("button", name="Hi, Pooja")).to_be_visible()


# ---------- timetable, resources, jobs ----------

def test_timetable_days(page):
    open_home(page)
    rows = page.get_by_test_id("timetable").locator(".tt-row")
    page.get_by_role("tab", name="Mon").click()
    expect(rows).to_have_count(4)
    expect(rows.first).to_contain_text("08:00 – 09:30")
    expect(rows.first).to_contain_text("Quantitative Aptitude")
    page.get_by_role("tab", name="Sun").click()
    expect(rows).to_have_count(3)
    expect(rows.first).to_contain_text("Current Affairs")
    expect(page.get_by_role("tab", name="Sun")).to_have_attribute("aria-selected", "true")


def test_resources_tabs(page):
    open_home(page)
    res = page.locator("#resources")
    expect(res.locator("tbody tr")).to_have_count(8)                       # papers, default tab
    expect(res).to_contain_text("SSC CGL")
    res.get_by_role("tab", name="PDF Class Notes").click()
    expect(res.locator(".card")).to_have_count(6)
    res.get_by_role("tab", name="Syllabus").click()
    expect(res.locator("details")).to_have_count(4)
    expect(res.locator("details").first).to_have_attribute("open", "")
    res.get_by_role("tab", name="Books").click()
    expect(res.locator(".card")).to_have_count(4)
    expect(res).to_contain_text("₹249")
    res.get_by_role("tab", name="Blogs").click()
    expect(res.locator(".card")).to_have_count(4)
    res.get_by_role("button", name="Read").first.click()
    expect(page.get_by_role("status").filter(has_text="Demo only")).to_be_visible()


def test_jobs_filter_and_status(page):
    open_home(page)
    body = page.get_by_test_id("jobs-body")
    expect(body.locator("tr")).to_have_count(7)
    expect(body.locator("tr", has_text="Primary Teacher").locator(".st")).to_have_text("Closed")
    expect(body.locator("tr", has_text="Combined Graduate Level").locator(".st")).to_have_text("Closing in 3 days")
    expect(body.locator("tr", has_text="Probationary Officer").locator(".st")).to_have_text("Open")
    page.locator("#jobs").get_by_role("button", name="Railway", exact=True).click()
    expect(body.locator("tr")).to_have_count(1)
    expect(body).to_contain_text("Assistant Loco Pilot")
    page.locator("#jobs").get_by_role("button", name="All", exact=True).click()
    expect(body.locator("tr")).to_have_count(7)


# ---------- quiz ----------

def answer_key(page):
    info = page.request.get("/api/quiz").json()
    review = page.request.post("/api/quiz/submit", data={"answers": []}).json()["review"]
    return info, {r["question_id"]: r["correct"] for r in review}


def test_quiz_scoring_with_negative_marking(page):
    open_home(page)
    info, key = answer_key(page)
    qs = info["questions"]
    quiz = page.locator("#tests")
    expect(quiz).to_contain_text("Question 1 of 6")
    expect(page.get_by_test_id("quiz-timer")).to_have_text(re.compile(r"^(10:00|09:5\d)$"))

    opts = quiz.locator("button.opt")
    opts.nth(key[qs[0]["id"]]).click()                       # Q1 right
    expect(opts.nth(key[qs[0]["id"]])).to_have_attribute("aria-pressed", "true")
    quiz.get_by_role("button", name="Save and next").click()
    opts.nth(key[qs[1]["id"]]).click()                       # Q2 right
    quiz.get_by_role("button", name="Save and next").click()
    opts.nth((key[qs[2]["id"]] + 1) % 4).click()             # Q3 wrong
    quiz.get_by_role("button", name="Save and next").click()
    opts.nth(0).click()                                      # Q4 answered, then cleared
    quiz.get_by_role("button", name="Clear").click()
    expect(opts.nth(0)).to_have_attribute("aria-pressed", "false")
    quiz.get_by_role("button", name="Previous").click()      # back to Q3, answer should still be there
    expect(quiz).to_contain_text("Question 3 of 6")
    expect(opts.nth((key[qs[2]["id"]] + 1) % 4)).to_have_attribute("aria-pressed", "true")
    quiz.get_by_role("button", name="Go to question 6").click()
    quiz.get_by_role("button", name="Submit test").click()

    expect(page.get_by_test_id("quiz-score")).to_have_text("3.5")
    result = page.get_by_test_id("quiz-result")
    expect(result).to_contain_text("/ 12")
    expect(result).to_contain_text("Correct (+4)")
    expect(result).to_contain_text("Wrong (−0.5)")
    expect(result).to_contain_text("Skipped")
    expect(result).to_contain_text("Sign in before you start to keep your attempts.")
    expect(result.locator(".rv")).to_have_count(6)
    expect(result.locator(".rv").nth(2)).to_contain_text("Correct answer:")

    result.get_by_role("button", name="Try again").click()
    expect(quiz).to_contain_text("Question 1 of 6")
    expect(quiz.locator("button[aria-pressed=true].opt")).to_have_count(0)


def test_quiz_attempt_is_saved_for_signed_in_user(page, signup):
    open_home(page)
    signup()
    info, key = answer_key(page)
    # page.request shares the browser context's storage, but the token lives in localStorage, so this
    # key lookup was anonymous. Now take the quiz through the UI as the signed-in user.
    quiz = page.locator("#tests")
    for q in info["questions"][:-1]:
        quiz.locator("button.opt").nth(key[q["id"]]).click()
        quiz.get_by_role("button", name="Save and next").click()
    quiz.locator("button.opt").nth(key[info["questions"][-1]["id"]]).click()
    quiz.get_by_role("button", name="Submit test").click()
    expect(page.get_by_test_id("quiz-score")).to_have_text("12.0")
    expect(page.get_by_test_id("quiz-result")).to_contain_text("saved to your account")

    page.get_by_role("link", name="My dashboard").click()
    expect(page.get_by_test_id("my-attempts").locator("li")).to_have_count(1)
    expect(page.get_by_test_id("my-attempts")).to_contain_text("6 right · 0 wrong · 0 skipped")


def test_quiz_submit_now_with_nothing_answered(page):
    open_home(page)
    page.locator("#tests").get_by_role("button", name="Submit now").click()
    expect(page.get_by_test_id("quiz-score")).to_have_text("0.0")
    expect(page.get_by_test_id("quiz-result")).to_contain_text("Skipped")


# ---------- score and rank calculator ----------

def test_rank_calculator(page):
    open_home(page)
    t = page.locator("#tests")
    t.get_by_role("tab", name="Score & Rank").click()
    expect(page.get_by_test_id("calc-score")).to_have_text("117.00")
    rank = page.get_by_test_id("calc-rank")
    expect(rank).not_to_have_text("")
    value = int(rank.inner_text().replace(",", ""))
    assert 30000 < value < 35000, value
    expect(page.get_by_test_id("calc-out")).to_contain_text("81.6%")

    t.get_by_label("Correct answers", exact=True).fill("95")
    t.get_by_label("Wrong answers", exact=True).fill("10")
    expect(page.get_by_test_id("calc-error")).to_have_text("Correct plus wrong answers cannot be more than total questions.")
    expect(page.get_by_test_id("calc-out")).to_contain_text("Your result will appear here.")

    t.get_by_label("Wrong answers", exact=True).fill("")
    expect(page.get_by_test_id("calc-error")).to_have_text("Fill in every field to see your result.")

    t.get_by_label("Wrong answers", exact=True).fill("4")
    expect(page.get_by_test_id("calc-error")).to_have_text("")
    expect(page.get_by_test_id("calc-score")).to_have_text("188.00")


def test_calculator_presets_and_custom(page):
    open_home(page)
    t = page.locator("#tests")
    t.get_by_role("tab", name="Score & Rank").click()
    t.get_by_label("Exam pattern").select_option(label="Railway style: 100 questions, +1 / −0.33")
    expect(t.get_by_label("Marks per correct")).to_have_value("1")
    expect(t.get_by_label("Negative per wrong")).to_have_value("0.33")
    expect(page.get_by_test_id("calc-score")).to_have_text("57.38")        # 62 - 14 * 0.33
    t.get_by_label("Negative per wrong").fill("0.5")
    expect(t.get_by_label("Exam pattern")).to_have_value("custom")
    expect(page.get_by_test_id("calc-score")).to_have_text("55.00")


# ---------- create test ----------

def test_create_test_blueprint(page):
    open_home(page)
    t = page.locator("#tests")
    t.get_by_role("tab", name="Create Test").click()
    bp = page.get_by_test_id("blueprint")
    expect(bp).to_contain_text("50 questions · 38 minutes")
    expect(bp.locator(".bp div")).to_have_count(6)       # 4 subjects + max marks + wrong penalty
    expect(bp).to_contain_text("Maximum marks")

    t.locator("#qCount").fill("30")
    expect(page.get_by_test_id("q-count")).to_have_text("30")
    expect(bp).to_contain_text("30 questions · 23 minutes")

    t.get_by_label("Marking scheme").select_option(label="+2 correct, −0.5 wrong")
    expect(bp).to_contain_text("60")
    t.get_by_label("Pace").select_option(label="Fast: 30 seconds per question")
    expect(bp).to_contain_text("30 questions · 15 minutes")

    for s in ("Quantitative Aptitude", "Reasoning", "English", "General Awareness"):
        t.get_by_label(s).uncheck()
    expect(t.get_by_role("alert").filter(has_text="Choose at least one subject.")).to_be_visible()
    t.get_by_label("Hindi").check()
    expect(bp).to_contain_text("Hindi")
    expect(bp).to_contain_text("30 Q")

    t.get_by_role("button", name="Start the sample quiz").click()
    expect(t.get_by_role("tab", name="Quiz")).to_have_attribute("aria-selected", "true")
    expect(t).to_contain_text("Question 1 of 6")


def test_test_series_tab(page):
    open_home(page)
    t = page.locator("#tests")
    t.get_by_role("tab", name="Test Series").click()
    expect(t.locator(".card")).to_have_count(4)
    t.get_by_role("button", name="Buy pack").first.click()
    expect(page.get_by_role("status").filter(has_text="payments are not connected")).to_be_visible()


# ---------- contact ----------

def test_contact_form_validation_and_submit(page, db):
    open_home(page)
    form = page.get_by_role("form", name="Contact form")
    err = page.get_by_test_id("contact-error")
    form.get_by_role("button", name="Send message").click()
    expect(err).to_have_text("Enter your name.")
    form.get_by_label("Name").fill("Sunita Verma")
    form.get_by_role("button", name="Send message").click()
    expect(err).to_have_text("Enter a phone number with at least 10 digits.")
    form.get_by_label("Phone number").fill("98765 43210")
    form.get_by_role("button", name="Send message").click()
    expect(err).to_have_text("Tell us how we can help.")

    form.get_by_label("Email").fill("not-an-email")
    form.get_by_label("How can we help you?").fill("Fees for CGL batch? e2e-marker-1")
    form.get_by_role("button", name="Send message").click()
    expect(err).to_contain_text("email")                      # server-side validation reaches the user

    form.get_by_label("Email").fill("sunita@example.com")
    form.get_by_role("button", name="Send message").click()
    expect(page.get_by_role("status").filter(has_text="We received your message")).to_be_visible()
    expect(form.get_by_label("Name")).to_have_value("")
    expect(err).to_have_text("")

    rows = db("select name, phone, email, message from contact_messages where message like '%e2e-marker-1%'")
    assert rows == [("Sunita Verma", "9876543210", "sunita@example.com", "Fees for CGL batch? e2e-marker-1")]


def test_contact_message_counter_and_limit(page):
    open_home(page)
    box = page.get_by_label("How can we help you?")
    box.press_sequentially("x" * 130)
    expect(box).to_have_value("x" * 120)
    expect(page.locator(".counter")).to_have_text("120/120")


# ---------- resilience ----------

def test_api_failure_is_shown_not_a_blank_page(page):
    page.route("**/api/courses**", lambda route: route.fulfill(status=500, json={}))
    page.goto("/")
    expect(page.locator("#courses").get_by_role("alert")).to_contain_text("Something went wrong")
    expect(page.locator("#free article")).to_have_count(6)   # the rest of the page still works
    page.problems.clear()                                     # the 500 was injected on purpose


def test_expired_token_falls_back_to_signed_out(page):
    page.goto("/")
    page.evaluate("localStorage.setItem('gw_token', 'garbage')")
    page.reload()
    expect(page.get_by_role("button", name="Sign up", exact=True)).to_be_visible()
    assert page.evaluate("localStorage.getItem('gw_token')") is None
