import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DIST = ROOT / "frontend" / "dist"

ADMIN = ("admin@example.com", "Admin@12345", "Goodwill")      # email, password, first name shown in "Hi, ..."
STUDENT = ("student@example.com", "Student@12345", "Demo")
PW = "Passw0rd!"

expect.set_options(timeout=7000)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def spawn_server():
    """The real app: FastAPI serving the built React bundle, on a fresh database."""
    assert (DIST / "index.html").exists(), "Run `npm run build` in frontend/ first."
    tmp = tempfile.mkdtemp(prefix="gw-e2e-")
    db_path = Path(tmp) / "e2e.db"
    port = _free_port()
    env = {
        **os.environ,
        "GW_ENV": "dev",
        "GW_DATABASE_URL": f"sqlite:///{db_path}",
        "GW_FRONTEND_DIST": str(DIST),
        "GW_JWT_SECRET": "e2e-secret-e2e-secret-e2e-secret-e2e",
        "GW_PASSWORD_COST": "10",
    }
    log_path = Path(tmp) / "server.log"
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=BACKEND, env=env, stdout=open(log_path, "w"), stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{port}"
    for _ in range(80):
        try:
            if urllib.request.urlopen(f"{base}/api/health", timeout=1).status == 200:
                return proc, {"base": base, "db": str(db_path), "log": log_path}
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError(log_path.read_text())
            time.sleep(0.25)
    proc.kill()
    raise RuntimeError("server did not start")


def make_db(server):
    def q(sql, *args):
        con = sqlite3.connect(server["db"])
        try:
            return con.execute(sql, args).fetchall()
        finally:
            con.close()
    return q


@pytest.fixture(scope="session")
def server():
    proc, info = spawn_server()
    yield info
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture
def isolated():
    """A private server and database, for tests that change shared content (admin tests)."""
    proc, info = spawn_server()
    yield info
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def _page_factory(browser, server):
    """Pages in separate browser contexts (separate sign-ins). Google Fonts are blocked so tests never wait on them."""
    host = urlparse(server["base"]).netloc
    contexts, pages = [], []

    def new_page(width=1280, height=900):
        ctx = browser.new_context(viewport={"width": width, "height": height}, base_url=server["base"])
        ctx.route(lambda url: urlparse(url).netloc != host, lambda route: route.abort())
        pg = ctx.new_page()
        pg.problems = []
        pg.on("pageerror", lambda e: pg.problems.append(f"pageerror: {e}"))
        pg.on("console", lambda m: pg.problems.append(f"console.{m.type}: {m.text}")
              if m.type == "error" and not m.text.startswith("Failed to load resource") and urlparse(m.location.get("url", "")).netloc in ("", host) else None)
        pg.on("response", lambda r: pg.problems.append(f"HTTP {r.status} {r.url}") if r.status >= 500 else None)
        contexts.append(ctx)
        pages.append(pg)
        return pg

    return new_page, contexts, pages


@pytest.fixture
def new_page(browser, server):
    factory, contexts, pages = _page_factory(browser, server)
    yield factory
    for c in contexts:
        c.close()


@pytest.fixture
def page(new_page):
    return new_page()


@pytest.fixture
def db(server):
    return make_db(server)


# ---- fixtures for admin tests: everything runs against a private server ----
@pytest.fixture
def app(browser, isolated):
    factory, contexts, pages = _page_factory(browser, isolated)
    yield type("App", (), {"base": isolated["base"], "db": staticmethod(make_db(isolated)), "new_page": staticmethod(factory), "pages": pages})
    for c in contexts:
        c.close()


_n = iter(range(1, 10**6))


@pytest.fixture
def new_email():
    return lambda: f"e2e{next(_n)}-{int(time.time()) % 100000}@example.com"


def login_ui(page, email, password, first):
    page.get_by_role("button", name="Sign in", exact=True).click()
    dlg = page.get_by_role("dialog")
    dlg.get_by_label("Email").fill(email)
    dlg.get_by_label("Password", exact=True).fill(password)
    dlg.get_by_role("button", name="Sign in", exact=True).click()
    expect(page.get_by_role("button", name=f"Hi, {first}")).to_be_visible()


@pytest.fixture
def signup(page, new_email):
    """UI sign-up from the header. Returns the email."""
    def _signup(name="Asha Kumari", email=None, password=PW):
        email = email or new_email()
        page.get_by_role("button", name="Sign up", exact=True).click()
        dlg = page.get_by_role("dialog")
        dlg.get_by_label("Full name").fill(name)
        dlg.get_by_label("Email").fill(email)
        dlg.get_by_label("Password", exact=True).fill(password)
        dlg.get_by_role("button", name="Create account").click()
        expect(page.get_by_role("button", name=f"Hi, {name.split()[0]}")).to_be_visible()
        return email
    return _signup


def register_ui(page, name, email, password=PW):
    page.get_by_role("button", name="Sign up", exact=True).click()
    dlg = page.get_by_role("dialog")
    dlg.get_by_label("Full name").fill(name)
    dlg.get_by_label("Email").fill(email)
    dlg.get_by_label("Password", exact=True).fill(password)
    dlg.get_by_role("button", name="Create account").click()
    expect(page.get_by_role("button", name=f"Hi, {name.split()[0]}")).to_be_visible()


def api_in_page(page, method, path, body=None):
    """Calls the API from inside the page, with the signed-in user's token. Returns the HTTP status."""
    return page.evaluate(
        """async ([method, path, body]) => {
            const h = {Authorization: 'Bearer ' + localStorage.getItem('gw_token')};
            if (body) h['Content-Type'] = 'application/json';
            const r = await fetch(path, {method, headers: h, body: body ? JSON.stringify(body) : undefined});
            return r.status;
        }""", [method, path, body])
