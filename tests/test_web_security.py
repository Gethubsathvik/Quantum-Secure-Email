import io
import re

import pytest

from qsemail import webapp
from qsemail.keystore import Account
from qsemail.transport import LocalTransport

HOST = {"Host": "127.0.0.1"}
FAST = 2**10


def make(tmp_path, address="alice@qse.test", **kw):
    root = tmp_path / "mail"

    def factory(account, mailpw):
        return LocalTransport(root, account.address)

    app = webapp.create_app(tmp_path / "data", transport_factory=factory, scrypt_n=FAST, **kw)
    return app, app.test_client()


def csrf(c, path):
    return re.search(r'name="csrf" value="([^"]+)"', c.get(path, headers=HOST).get_data(as_text=True)).group(1)


def setup_account(c, address="alice@qse.test", pw="correct-horse-1"):
    return c.post("/setup", data={
        "csrf": csrf(c, "/setup"), "address": address, "password": pw, "password2": pw,
        "provider": "custom", "smtp_host": "x", "smtp_port": "587", "smtp_security": "starttls",
        "imap_host": "x", "imap_port": "993", "imap_security": "ssl", "username": address, "mailpw": "m",
    }, headers=HOST, follow_redirects=True)


def test_requires_login(tmp_path):
    _, c = make(tmp_path)
    for path in ("/inbox", "/compose", "/contacts", "/settings", "/key.json"):
        r = c.get(path, headers=HOST)
        assert r.status_code == 302 and "/login" in r.headers["Location"] or "/setup" in r.headers["Location"], path


def test_post_without_csrf_is_rejected(tmp_path):
    _, c = make(tmp_path)
    r = c.post("/setup", data={"address": "a@b.co", "password": "longenough1", "password2": "longenough1"}, headers=HOST)
    assert r.status_code == 400
    assert not (tmp_path / "data" / "accounts").exists()


def test_post_with_wrong_csrf_is_rejected(tmp_path):
    _, c = make(tmp_path)
    c.get("/setup", headers=HOST)
    r = c.post("/setup", data={"csrf": "forged", "address": "a@b.co"}, headers=HOST)
    assert r.status_code == 400


@pytest.mark.parametrize("host", ["evil.com", "127.0.0.1.evil.com", "attacker.example:8765"])
def test_foreign_host_header_rejected(tmp_path, host):
    _, c = make(tmp_path)
    assert c.get("/setup", headers={"Host": host}).status_code == 400


def test_security_headers_and_cookie_flags(tmp_path):
    _, c = make(tmp_path)
    r = c.get("/setup", headers=HOST)
    csp = r.headers["Content-Security-Policy"]
    assert "default-src 'none'" in csp and "unsafe-inline" not in csp and "frame-ancestors 'none'" in csp
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cache-Control"] == "no-store"
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie


def test_no_inline_script_or_style_in_pages(tmp_path):
    _, c = make(tmp_path)
    setup_account(c)
    for path in ("/inbox", "/compose", "/contacts", "/settings"):
        html = c.get(path, headers=HOST).get_data(as_text=True)
        assert not re.search(r"<script(?![^>]*\bsrc=)", html), path
        assert " style=" not in html and "onclick=" not in html, path


def test_html_in_message_is_escaped_and_attachment_name_sanitised(tmp_path):
    app, c = make(tmp_path)
    setup_account(c)
    acct = Account(tmp_path / "data", "alice@qse.test")
    ident = acct.load("correct-horse-1")
    from qsemail.client import QSEClient

    cl = QSEClient(acct, ident, LocalTransport(tmp_path / "mail", "alice@qse.test"))
    acct.add_contact(ident.public)
    cl.send(["alice@qse.test"], "<script>alert(1)</script>", "<img src=x onerror=alert(2)>",
            [("../../evil.sh", b"data")], include_self=False)
    inbox = c.get("/inbox?refresh=1", headers=HOST).get_data(as_text=True)
    assert "<script>alert(1)" not in inbox and "&lt;script&gt;alert(1)" in inbox
    mid = re.search(r"/message/([^\"]+)\"", inbox).group(1)
    page = c.get(f"/message/{mid}", headers=HOST).get_data(as_text=True)
    assert "<img src=x" not in page and "&lt;img src=x" in page
    dl = c.get(f"/message/{mid}/attachment/0", headers=HOST)
    assert dl.data == b"data"
    disp = dl.headers["Content-Disposition"]
    assert "attachment" in disp and ".." not in disp and "/" not in disp.split("filename=")[1]
    assert c.get(f"/message/{mid}/attachment/5", headers=HOST).status_code == 404


def test_wrong_password_lockout_after_five_failures(tmp_path):
    _, c = make(tmp_path)
    setup_account(c)
    c.post("/logout", data={"csrf": csrf(c, "/inbox")}, headers=HOST)
    for _ in range(5):
        c.post("/login", data={"csrf": csrf(c, "/login"), "address": "alice@qse.test", "password": "wrong-wrong-1"}, headers=HOST)
    r = c.post("/login", data={"csrf": csrf(c, "/login"), "address": "alice@qse.test", "password": "correct-horse-1"},
               headers=HOST, follow_redirects=True)
    assert "Too many failed attempts" in r.get_data(as_text=True)


def test_idle_session_expires(tmp_path, monkeypatch):
    _, c = make(tmp_path)
    setup_account(c)
    assert c.get("/inbox", headers=HOST).status_code == 200
    real = webapp.time.time
    monkeypatch.setattr(webapp.time, "time", lambda: real() + 16 * 60)
    r = c.get("/inbox", headers=HOST)
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_lock_button_ends_session(tmp_path):
    _, c = make(tmp_path)
    setup_account(c)
    c.post("/logout", data={"csrf": csrf(c, "/inbox")}, headers=HOST)
    assert c.get("/inbox", headers=HOST).status_code == 302


def test_weak_password_and_mismatch_rejected(tmp_path):
    _, c = make(tmp_path)
    r = c.post("/setup", data={"csrf": csrf(c, "/setup"), "address": "a@b.co", "password": "short", "password2": "short",
                               "provider": "custom"}, headers=HOST, follow_redirects=True)
    assert "at least 8" in r.get_data(as_text=True)
    r = c.post("/setup", data={"csrf": csrf(c, "/setup"), "address": "a@b.co", "password": "longenough1", "password2": "different11",
                               "provider": "custom"}, headers=HOST, follow_redirects=True)
    assert "do not match" in r.get_data(as_text=True)


def test_private_keys_never_served(tmp_path):
    _, c = make(tmp_path)
    setup_account(c)
    body = c.get("/key.json", headers=HOST).get_data(as_text=True)
    assert "mlkem768" in body and "x25519" in body
    assert "_sk" not in body and "ciphertext" not in body
    for path in ("/identity.key", "/static/../accounts", "/static/identity.key"):
        assert c.get(path, headers=HOST).status_code in (302, 404)
