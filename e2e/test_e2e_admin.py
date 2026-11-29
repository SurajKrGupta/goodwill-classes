"""Admin and student journeys. Each test gets its own server and database, so it can change content freely."""
import re
from datetime import date, datetime, timedelta, timezone

import pytest
from playwright.sync_api import expect

from conftest import ADMIN, PW, STUDENT, api_in_page, login_ui, register_ui

NAV = "Admin sections"


@pytest.fixture(autouse=True)
def no_runtime_problems(app):
    yield
    for p in app.pages:
        assert p.problems == [], p.problems


def home(page):
    page.goto("/")
    expect(page.get_by_role("heading", level=1)).to_be_visible()


def admin_page(app):
    pg = app.new_page()
    home(pg)
    login_ui(pg, ADMIN[0], ADMIN[1], ADMIN[2])
    pg.get_by_role("link", name="Admin panel").click()
    expect(pg).to_have_url(re.compile(r"/admin$"))
    expect(pg.get_by_role("heading", name="Dashboard")).to_be_visible()
    return pg


def section(pg, name):
    pg.get_by_role("navigation", name=NAV).get_by_role("link", name=name, exact=True).click()
    expect(pg.get_by_role("heading", level=1, name=name)).to_be_visible()


def toast(pg, text):
    expect(pg.get_by_role("status").filter(has_text=text)).to_be_visible()


def save(dlg):
    dlg.get_by_role("button", name="Save", exact=True).click()


def row(pg, text):
    return pg.get_by_test_id("admin-table").locator("tr", has_text=text)


def ist_js_weekday():
    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    return (now.weekday() + 1) % 7  # JavaScript style: Sunday = 0


# ---------------- who can get in ----------------
def test_admin_signs_in_and_sees_the_dashboard(app):
    pg = admin_page(app)
    expect(pg.get_by_test_id("stat-students")).to_have_text("1")            # the demo student
    expect(pg.get_by_test_id("stat-enrolments")).to_have_text("0")
    expect(pg.get_by_test_id("stat-revenue")).to_have_text("₹0")
    expect(pg.get_by_test_id("stat-published-batches")).to_have_text("10 / 10")
    expect(pg.get_by_test_id("stat-new-messages")).to_have_text("0")
    links = pg.get_by_role("navigation", name=NAV).get_by_role("link")
    expect(links).to_have_count(10)
    expect(links.first).to_have_attribute("aria-current", "page")
    pg.get_by_role("button", name="Hi, Goodwill").click()
    expect(pg.get_by_test_id("role-badge")).to_have_text("Admin")
    expect(pg.get_by_role("link", name="Open admin panel")).to_be_visible()


def test_student_cannot_open_the_admin_panel(app):
    pg = app.new_page()
    home(pg)
    login_ui(pg, STUDENT[0], STUDENT[1], STUDENT[2])
    expect(pg.get_by_role("link", name="My dashboard")).to_be_visible()
    expect(pg.get_by_role("link", name="Admin panel")).to_have_count(0)
    pg.goto("/admin")                                                        # typing the address by hand
    expect(pg.get_by_test_id("admin-denied")).to_contain_text("Admin access only")
    expect(pg.get_by_role("navigation", name=NAV)).to_have_count(0)
    assert api_in_page(pg, "GET", "/api/admin/stats") == 403                # and the server refuses on its own
    assert api_in_page(pg, "POST", "/api/admin/courses", {}) == 403
    assert api_in_page(pg, "PUT", "/api/admin/site", {}) == 403
    pg.get_by_role("button", name="Hi, Demo").click()
    expect(pg.get_by_test_id("role-badge")).to_have_text("Student")
    expect(pg.get_by_role("link", name="Open my dashboard")).to_be_visible()


def test_signed_out_visitor_is_asked_to_sign_in_then_gets_in(app):
    pg = app.new_page()
    pg.goto("/admin/batches")
    expect(pg.get_by_text("Sign in with an admin account")).to_be_visible()
    expect(pg.get_by_role("navigation", name=NAV)).to_have_count(0)
    assert api_in_page(pg, "GET", "/api/admin/stats") == 401
    pg.get_by_role("main").get_by_role("button", name="Sign in").click()
    dlg = pg.get_by_role("dialog")
    dlg.get_by_label("Email").fill(ADMIN[0])
    dlg.get_by_label("Password", exact=True).fill(ADMIN[1])
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(pg.get_by_role("heading", level=1, name="Batches")).to_be_visible()   # lands on the page they asked for
    expect(pg).to_have_url(re.compile(r"/admin/batches$"))
    pg.reload()
    expect(pg.get_by_role("heading", level=1, name="Batches")).to_be_visible()   # deep links survive a reload


def test_student_dashboard_asks_a_signed_out_visitor_to_sign_in(app):
    pg = app.new_page()
    pg.goto("/dashboard")
    expect(pg.get_by_text("Sign in to see your batches")).to_be_visible()


# ---------------- website content ----------------
def test_admin_edits_the_website_and_students_see_it(app):
    pg = admin_page(app)
    section(pg, "Website content")
    pg.locator("#f-brand-name").fill("BRIGHT STAR CLASSES")
    pg.locator("#f-hero-headline").fill("Learn well. Score higher.")
    pg.locator("#f-hero-highlight").fill("Zebra")
    pg.get_by_role("button", name="Save changes").click()
    expect(pg.get_by_role("alert").filter(has_text="highlighted word must appear in the headline")).to_be_visible()

    pg.locator("#f-hero-highlight").fill("Score")
    pg.locator("#f-hero-lede").fill("Daily live classes and weekly tests.")
    pg.locator("#f-hero-facts").fill("Point one\nPoint two")
    pg.locator("#f-contact-heading").fill("Talk to our team")
    pg.locator("#f-contact-email").fill("help@school.in")
    pg.locator("#f-social-instagram").fill("")
    pg.locator("#f-social-youtube").fill("javascript:alert(1)")
    pg.locator("#f-announcement-enabled").check()
    pg.locator("#f-announcement-text").fill("Winter batches open Monday.")
    pg.get_by_role("button", name="Save changes").click()
    expect(pg.get_by_role("alert").filter(has_text="Links must start with http")).to_be_visible()
    pg.locator("#f-social-youtube").fill("https://www.youtube.com/@brightstar")
    pg.get_by_role("button", name="Save changes").click()
    toast(pg, "Website content saved")

    # A visitor who is not signed in sees every change.
    visitor = app.new_page()
    home(visitor)
    expect(visitor.locator("h1")).to_have_text("Learn well. Score higher.")
    expect(visitor.locator("h1 em")).to_have_text("Score")
    expect(visitor.locator(".hero .lede")).to_have_text("Daily live classes and weekly tests.")
    expect(visitor.locator(".hero .facts li")).to_have_text(["Point one", "Point two"])
    expect(visitor.get_by_test_id("announcement")).to_have_text("Winter batches open Monday.")
    expect(visitor.locator("header .brand-text")).to_have_text("BRIGHT STAR CLASSES")
    expect(visitor.locator("#contact h2")).to_have_text("Talk to our team")
    expect(visitor.locator("#contact")).to_contain_text("help@school.in")
    expect(visitor).to_have_title("Bright Star Classes")
    footer = visitor.locator("footer")
    expect(footer.get_by_role("link", name="YouTube")).to_have_attribute("href", "https://www.youtube.com/@brightstar")
    expect(footer.get_by_role("link", name="Instagram")).to_have_count(0)    # emptied links disappear
    expect(footer.get_by_role("link", name="Telegram")).to_have_count(1)

    # The saved values come back when the admin reopens the editor, and the banner can be switched off again.
    pg.reload()
    section(pg, "Website content")
    expect(pg.locator("#f-hero-headline")).to_have_value("Learn well. Score higher.")
    expect(pg.locator("#f-hero-facts")).to_have_value("Point one\nPoint two")
    pg.locator("#f-announcement-enabled").uncheck()
    pg.get_by_role("button", name="Save changes").click()
    toast(pg, "Website content saved")
    visitor.reload()
    expect(visitor.get_by_test_id("announcement")).to_have_count(0)
    expect(visitor.locator("h1")).to_have_text("Learn well. Score higher.")


# ---------------- batches ----------------
def test_batch_lifecycle_draft_publish_enrol_unpublish(app):
    pg = admin_page(app)
    section(pg, "Batches")
    expect(pg.get_by_test_id("admin-table").locator("tbody tr")).to_have_count(10)
    pg.get_by_role("button", name="Add batch").click()
    dlg = pg.get_by_role("dialog", name="Add batch")
    dlg.locator("#f-title").fill("E2E Batch · Test")
    dlg.locator("#f-category").fill("E2E")
    dlg.locator("#f-price").fill("500")
    dlg.locator("#f-mrp").fill("300")
    dlg.locator("#f-start_label").fill("Starts tomorrow")
    dlg.locator("#f-description").fill("A batch made by the browser test.")
    dlg.locator("#f-features").fill("Live class\nNotes")
    save(dlg)
    expect(dlg.get_by_role("alert")).to_have_text("MRP cannot be lower than the selling price.")
    dlg.locator("#f-mrp").fill("900")
    dlg.locator("#f-published").uncheck()                                    # save as a draft first
    save(dlg)
    toast(pg, "Batch added.")
    expect(row(pg, "E2E Batch")).to_contain_text("Draft")

    visitor = app.new_page()
    home(visitor)
    expect(visitor.get_by_test_id("course-grid").locator("article")).to_have_count(10)   # drafts stay hidden

    row(pg, "E2E Batch").get_by_role("button", name=re.compile("^Edit")).click()
    edit = pg.get_by_role("dialog", name="Edit batch")
    expect(edit.locator("#f-features")).to_have_value("Live class\nNotes")
    edit.locator("#f-published").check()
    save(edit)
    toast(pg, "Batch updated.")
    expect(row(pg, "E2E Batch")).to_contain_text("Published")

    visitor.reload()
    grid = visitor.get_by_test_id("course-grid").locator("article")
    expect(grid).to_have_count(11)
    visitor.locator("#courses").get_by_role("button", name="E2E", exact=True).click()
    expect(grid).to_have_count(1)
    login_ui(visitor, STUDENT[0], STUDENT[1], STUDENT[2])
    grid.first.get_by_role("button", name="View details").click()
    dlg = visitor.get_by_role("dialog")
    expect(dlg).to_contain_text("₹500")
    dlg.get_by_role("button", name="Enrol now").click()
    expect(visitor.get_by_test_id("enrolled")).to_contain_text("E2E Batch · Test")

    section(pg, "Enrolments")
    expect(pg.get_by_test_id("enrollments-table")).to_contain_text("student@example.com")
    expect(pg.get_by_test_id("enrollments-table")).to_contain_text("E2E Batch · Test")
    section(pg, "Batches")
    expect(row(pg, "E2E Batch")).to_contain_text("1")
    row(pg, "E2E Batch").get_by_role("button", name=re.compile("^Delete")).click()
    row(pg, "E2E Batch").get_by_role("button", name="Yes, delete").click()
    expect(pg.get_by_role("alert").filter(has_text="Students are enrolled in this batch")).to_be_visible()   # protected
    expect(row(pg, "E2E Batch")).to_have_count(1)

    row(pg, "E2E Batch").get_by_role("button", name=re.compile("^Edit")).click()
    pg.get_by_role("dialog", name="Edit batch").locator("#f-published").uncheck()
    save(pg.get_by_role("dialog", name="Edit batch"))
    toast(pg, "Batch updated.")
    other = app.new_page()
    home(other)
    expect(other.get_by_test_id("course-grid").locator("article")).to_have_count(10)     # gone for new visitors
    visitor.goto("/dashboard")
    expect(visitor.get_by_test_id("my-batches")).to_contain_text("E2E Batch · Test")      # but the student keeps it


def test_unfilled_batch_form_shows_a_readable_error(app):
    pg = admin_page(app)
    section(pg, "Batches")
    pg.get_by_role("button", name="Add batch").click()
    dlg = pg.get_by_role("dialog", name="Add batch")
    save(dlg)
    expect(dlg.get_by_role("alert")).not_to_have_text("")
    assert "{" not in dlg.get_by_role("alert").inner_text()
    pg.keyboard.press("Escape")
    expect(dlg).to_be_hidden()


# ---------------- timetable and the student dashboard ----------------
def test_timetable_reaches_the_right_students(app, new_email):
    wd = ist_js_weekday()
    day = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][wd]
    pg = admin_page(app)
    section(pg, "Timetable")
    pg.get_by_role("button", name="Add class").click()
    dlg = pg.get_by_role("dialog", name="Add class")
    dlg.locator("#f-weekday").select_option(str(wd))
    dlg.locator("#f-start").fill("06:15")
    dlg.locator("#f-duration_min").fill("45")
    dlg.locator("#f-subject").fill("E2E Special Class")
    dlg.locator("#f-topic").fill("Live test")
    dlg.locator("#f-course_id").select_option(label="SSC MTS and Havaldar · Udaan Batch")
    save(dlg)
    toast(pg, "Class added.")
    expect(row(pg, "E2E Special Class")).to_contain_text("06:15 – 07:00")
    expect(row(pg, "E2E Special Class")).to_contain_text("Udaan Batch")

    enrolled, other = app.new_page(), app.new_page()
    home(enrolled); home(other)
    register_ui(enrolled, "Ira Sen", new_email())
    register_ui(other, "Omar Ali", new_email())
    assert api_in_page(enrolled, "POST", "/api/courses/2/enroll", {"payment_method": "demo"}) == 201

    enrolled.get_by_role("link", name="My dashboard").click()
    today_col = enrolled.get_by_test_id("week").locator(".day").first
    expect(today_col).to_contain_text("E2E Special Class")
    expect(today_col).to_contain_text("06:15 – 07:00")
    expect(enrolled.get_by_test_id("my-batches")).to_contain_text("SSC MTS and Havaldar")
    other.get_by_role("link", name="My dashboard").click()
    expect(other.get_by_test_id("no-batches")).to_be_visible()
    expect(other.get_by_test_id("week")).not_to_contain_text("E2E Special Class")

    home(other)                                                              # the public timetable lists it for everyone
    other.get_by_role("tab", name=re.compile(day)).click()
    expect(other.get_by_test_id("timetable")).to_contain_text("E2E Special Class")

    row(pg, "E2E Special Class").get_by_role("button", name=re.compile("^Edit")).click()          # open it to every batch
    edit = pg.get_by_role("dialog", name="Edit class")
    edit.locator("#f-course_id").select_option(label="All batches")
    save(edit)
    toast(pg, "Class updated.")
    other.get_by_role("button", name="Hi, Omar").click()
    other.get_by_role("link", name="Open my dashboard").click()
    expect(other.get_by_test_id("week").locator(".day").first).to_contain_text("E2E Special Class")

    row(pg, "E2E Special Class").get_by_role("button", name=re.compile("^Delete")).click()
    row(pg, "E2E Special Class").get_by_role("button", name="Yes, delete").click()
    toast(pg, "Class deleted.")
    enrolled.reload()
    expect(enrolled.get_by_test_id("week")).not_to_contain_text("E2E Special Class")


def test_class_validation_messages(app):
    pg = admin_page(app)
    section(pg, "Timetable")
    pg.get_by_role("button", name="Add class").click()
    dlg = pg.get_by_role("dialog", name="Add class")
    dlg.locator("#f-duration_min").fill("5")
    dlg.locator("#f-subject").fill("Maths")
    dlg.locator("#f-topic").fill("Algebra")
    save(dlg)
    expect(dlg.get_by_role("alert")).to_contain_text("greater than or equal to 15")


# ---------------- study material, jobs, quiz questions ----------------
def test_free_course_add_edit_delete(app):
    pg = admin_page(app)
    section(pg, "Study material")
    pg.get_by_role("button", name="Add free course").click()
    dlg = pg.get_by_role("dialog", name="Add free course")
    dlg.locator("#f-title").fill("E2E Free Course")
    dlg.locator("#f-subject").fill("GS")
    dlg.locator("#f-blurb").fill("Added by the browser test")
    dlg.locator("#f-lessons").fill("0")
    save(dlg)
    expect(dlg.get_by_role("alert")).to_contain_text("greater than or equal to 1")
    dlg.locator("#f-lessons").fill("5")
    save(dlg)
    toast(pg, "Free course added.")

    visitor = app.new_page()
    home(visitor)
    cards = visitor.locator("#free article")
    expect(cards).to_have_count(7)
    expect(cards.last).to_contain_text("E2E Free Course")
    expect(cards.last).to_contain_text("5 lessons")

    row(pg, "E2E Free Course").get_by_role("button", name=re.compile("^Edit")).click()
    edit = pg.get_by_role("dialog", name="Edit free course")
    edit.locator("#f-title").fill("E2E Free Course v2")
    save(edit)
    visitor.reload()
    expect(visitor.locator("#free article").last).to_contain_text("E2E Free Course v2")

    row(pg, "E2E Free Course v2").get_by_role("button", name=re.compile("^Delete")).click()
    row(pg, "E2E Free Course v2").get_by_role("button", name="Yes, delete").click()
    toast(pg, "Free course deleted.")
    visitor.reload()
    expect(visitor.locator("#free article")).to_have_count(6)


def test_syllabus_and_blog_kinds(app):
    pg = admin_page(app)
    section(pg, "Study material")
    pg.get_by_role("tab", name="Syllabus").click()
    pg.get_by_role("button", name="Add syllabus").click()
    dlg = pg.get_by_role("dialog", name="Add syllabus")
    dlg.locator("#f-exam").fill("E2E Exam")
    dlg.locator("#f-subjects").fill("Maths\n\n English \nReasoning")
    save(dlg)
    toast(pg, "Syllabus added.")
    expect(row(pg, "E2E Exam")).to_contain_text("Maths, English, Reasoning")

    pg.get_by_role("tab", name="Blogs").click()
    pg.get_by_role("button", name="Add blog post").click()
    dlg = pg.get_by_role("dialog", name="Add blog post")
    dlg.locator("#f-title").fill("E2E Blog")
    dlg.locator("#f-published").fill("2026-11-20")
    save(dlg)
    toast(pg, "Blog post added.")

    visitor = app.new_page()
    home(visitor)
    res = visitor.locator("#resources")
    res.get_by_role("tab", name="Syllabus").click()
    expect(res.locator("details")).to_have_count(5)
    expect(res).to_contain_text("E2E Exam")
    res.get_by_role("tab", name="Blogs").click()
    expect(res.locator(".card")).to_have_count(5)
    expect(res).to_contain_text("E2E Blog")
    expect(res).to_contain_text("20 Nov")


def test_job_alert_status_follows_the_date(app):
    in_20 = (date.today() + timedelta(days=20)).isoformat()
    pg = admin_page(app)
    section(pg, "Job alerts")
    pg.get_by_role("button", name="Add job alert").click()
    dlg = pg.get_by_role("dialog", name="Add job alert")
    dlg.locator("#f-organisation").fill("E2E Org")
    dlg.locator("#f-post").fill("Tester")
    dlg.locator("#f-category").fill("E2E")
    dlg.locator("#f-last_date").fill(in_20)
    save(dlg)
    toast(pg, "Job alert added.")

    visitor = app.new_page()
    home(visitor)
    body = visitor.get_by_test_id("jobs-body")
    expect(body.locator("tr")).to_have_count(8)
    expect(body.locator("tr", has_text="E2E Org").locator(".st")).to_have_text("Open")
    visitor.locator("#jobs").get_by_role("button", name="E2E", exact=True).click()
    expect(body.locator("tr")).to_have_count(1)

    row(pg, "E2E Org").get_by_role("button", name=re.compile("^Edit")).click()
    edit = pg.get_by_role("dialog", name="Edit job alert")
    edit.locator("#f-last_date").fill((date.today() + timedelta(days=3)).isoformat())
    save(edit)
    visitor.reload()
    visitor.locator("#jobs").get_by_role("button", name="E2E", exact=True).click()
    expect(body.locator("tr").first.locator(".st")).to_have_text("Closing in 3 days")


def test_new_quiz_question_appears_and_is_scored(app):
    pg = admin_page(app)
    section(pg, "Quiz questions")
    pg.get_by_role("button", name="Add question").click()
    dlg = pg.get_by_role("dialog", name="Add question")
    dlg.locator("#f-subject").fill("Reasoning")
    dlg.locator("#f-text").fill("Pick the odd one out")
    dlg.locator("#f-options").fill("2\n2")
    dlg.locator("#f-answer").fill("1")
    dlg.locator("#f-explanation").fill("9 is odd.")
    save(dlg)
    expect(dlg.get_by_role("alert")).to_contain_text("Options must all be different")
    dlg.locator("#f-options").fill("2\n4\n6\n9")
    dlg.locator("#f-answer").fill("9")
    save(dlg)
    expect(dlg.get_by_role("alert")).to_contain_text("correct option must be one of the options")
    dlg.locator("#f-answer").fill("4")
    save(dlg)
    toast(pg, "Question added.")
    expect(row(pg, "Pick the odd one out")).to_contain_text("D")             # option 4 is shown as the letter D

    visitor = app.new_page()
    home(visitor)
    quiz = visitor.locator("#tests")
    expect(quiz).to_contain_text("Question 1 of 7")
    quiz.get_by_role("button", name="Go to question 7").click()
    expect(quiz).to_contain_text("Pick the odd one out")
    quiz.locator("button.opt").nth(3).click()
    quiz.get_by_role("button", name="Submit test").click()
    expect(visitor.get_by_test_id("quiz-score")).to_have_text("2.0")
    expect(visitor.get_by_test_id("quiz-result")).to_contain_text("/ 14")

    row(pg, "Pick the odd one out").get_by_role("button", name=re.compile("^Edit")).click()
    edit = pg.get_by_role("dialog", name="Edit question")
    expect(edit.locator("#f-answer")).to_have_value("4")                      # shown as 1-based, as the admin typed it
    expect(edit.locator("#f-options")).to_have_value("2\n4\n6\n9")


# ---------------- messages ----------------
def test_contact_message_reaches_the_admin(app):
    pg = admin_page(app)
    expect(pg.get_by_test_id("stat-new-messages")).to_have_text("0")
    visitor = app.new_page()
    home(visitor)
    form = visitor.get_by_role("form", name="Contact form")
    form.get_by_label("Name").fill("Sunita Verma")
    form.get_by_label("Phone number").fill("98765 43210")
    form.get_by_label("How can we help you?").fill("Fees for the CGL batch?")
    form.get_by_role("button", name="Send message").click()
    toast(visitor, "We received your message")

    pg.reload()
    expect(pg.get_by_test_id("stat-new-messages")).to_have_text("1")
    section(pg, "Messages")
    card = pg.get_by_test_id("messages").locator("article").first
    expect(card).to_contain_text("Sunita Verma")
    expect(card).to_contain_text("Fees for the CGL batch?")
    expect(card).to_contain_text("9876543210")
    expect(card.locator(".st")).to_have_text("New")
    card.get_by_role("button", name="Mark handled").click()
    toast(pg, "Marked as handled")
    expect(card.locator(".st")).to_have_text("Handled")
    section(pg, "Dashboard")
    expect(pg.get_by_test_id("stat-new-messages")).to_have_text("0")
    section(pg, "Messages")
    card = pg.get_by_test_id("messages").locator("article").first
    card.get_by_role("button", name="Delete").click()
    card.get_by_role("button", name="Yes, delete").click()
    expect(pg.get_by_text("No messages yet")).to_be_visible()


# ---------------- people ----------------
def test_admin_manages_accounts(app, new_email):
    email, admin_email = new_email(), new_email()
    pg = admin_page(app)
    section(pg, "Students & admins")
    users = pg.get_by_test_id("users-table")
    me = users.locator("tr", has_text="admin@example.com")
    expect(me).to_contain_text("(you)")
    expect(me.get_by_role("button")).to_have_count(0)                         # cannot deactivate or demote yourself

    pg.get_by_role("button", name="Add account").click()
    dlg = pg.get_by_role("dialog", name="Add account")
    dlg.locator("#f-name").fill("Nina Das")
    dlg.locator("#f-email").fill(email)
    dlg.locator("#f-password").fill("abc")
    dlg.get_by_role("button", name="Create account").click()
    expect(dlg.get_by_role("alert")).to_contain_text("at least 8 characters")
    dlg.locator("#f-password").fill("Temp-pass-1")
    dlg.get_by_role("button", name="Create account").click()
    toast(pg, "Account created.")
    expect(users.locator("tr", has_text=email)).to_contain_text("Student")

    student = app.new_page()
    home(student)
    login_ui(student, email, "Temp-pass-1", "Nina")

    users.locator("tr", has_text=email).get_by_role("button", name="Deactivate").click()
    toast(pg, "Account deactivated.")
    expect(users.locator("tr", has_text=email)).to_contain_text("Deactivated")
    student.reload()                                                          # the open session ends straight away
    expect(student.get_by_role("button", name="Sign up", exact=True)).to_be_visible()
    student.get_by_role("button", name="Sign in", exact=True).click()
    dlg = student.get_by_role("dialog")
    dlg.get_by_label("Email").fill(email)
    dlg.get_by_label("Password", exact=True).fill("Temp-pass-1")
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(dlg.get_by_role("alert")).to_contain_text("deactivated")

    users.locator("tr", has_text=email).get_by_role("button", name="Reactivate").click()
    toast(pg, "Account reactivated.")
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(student.get_by_role("button", name="Hi, Nina")).to_be_visible()

    users.locator("tr", has_text=email).get_by_role("button", name="Make admin").click()
    toast(pg, "Account type changed.")
    student.reload()                                                          # role change ends the old session too
    expect(student.get_by_role("button", name="Sign up", exact=True)).to_be_visible()
    login_ui(student, email, "Temp-pass-1", "Nina")
    expect(student.get_by_role("link", name="Admin panel")).to_be_visible()

    pg.get_by_role("button", name="Add account").click()                      # create a second admin directly
    dlg = pg.get_by_role("dialog", name="Add account")
    dlg.locator("#f-name").fill("Second Admin")
    dlg.locator("#f-email").fill(admin_email)
    dlg.locator("#f-password").fill("Temp-pass-2")
    dlg.locator("#f-role").select_option("admin")
    dlg.get_by_role("button", name="Create account").click()
    toast(pg, "Account created.")
    expect(users.locator("tr", has_text=admin_email)).to_contain_text("Admin")


# ---------------- layout ----------------
@pytest.mark.parametrize("path", ["/admin", "/admin/batches", "/admin/site", "/admin/timetable", "/admin/students"])
def test_admin_pages_fit_a_phone_screen(app, path):
    pg = app.new_page(390, 844)
    pg.goto("/")
    token = pg.request.post("/api/auth/login", data={"email": ADMIN[0], "password": ADMIN[1]}).json()["token"]
    pg.evaluate("t => localStorage.setItem('gw_token', t)", token)
    pg.goto(path)
    expect(pg.get_by_role("navigation", name=NAV)).to_be_visible()
    expect(pg.locator(".adm-main h1")).to_be_visible()
    pg.wait_for_timeout(600)
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), f"{path} scrolls sideways on a phone"
