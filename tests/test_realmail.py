"""Integration tests over REAL protocols.

Two pymap IMAP servers (one mailbox each) and one aiosmtpd SMTP server that relays every
accepted message into the recipient's IMAP mailbox. Two web-app instances (Alice, Bob) talk
to them exactly as they would talk to Gmail: SMTP to send, IMAP to receive.
"""
import imaplib
import re
import shutil
import socket
import subprocess
import sys
import time

import pytest

pytest.importorskip("aiosmtpd")
from aiosmtpd.controller import Controller  # noqa: E402
from aiosmtpd.smtp import AuthResult, LoginPassword  # noqa: E402

from qsemail.client import QSEClient  # noqa: E402
from qsemail.crypto import normalize_address  # noqa: E402
from qsemail.keystore import Account  # noqa: E402
from qsemail.transport import MailConfig, SmtpImapTransport  # noqa: E402
from qsemail.webapp import create_app  # noqa: E402

PYMAP = shutil.which("pymap")
pytestmark = pytest.mark.skipif(PYMAP is None, reason="pymap not installed")
HOST = {"Host": "127.0.0.1"}


def dump(person, world):
    """Ground truth straight from IMAP, bypassing the web app and its cache."""
    acct = Account(person.home, person.address)
    cl = QSEClient(acct, acct.load(person.pw), SmtpImapTransport(world.config(person.address), person.mailpw))
    rows = [(e.msg_id, e.kind, e.error, e.message.status if e.message else None) for e in cl.inbox()]
    return {"contacts": [c.address for c in acct.list_contacts()], "inbox": rows}


def seen(html):
    """Badges and flashes on a page, for readable assertion failures."""
    return re.findall(r'class="(?:badge|flash) [a-z]+">[^<]+', html)
FAST = 2**10


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"port {port} never opened")


class MailWorld:
    """Two IMAP mailboxes + an SMTP relay that delivers into them."""

    def __init__(self):
        self.imap_ports = {}
        self.procs = []
        for who in ("alice", "bob"):
            port = free_port()
            p = subprocess.Popen(
                [PYMAP, "--no-tls", "--host", "127.0.0.1", "--port", str(port), "dict",
                 "--demo-data", "--demo-user", who, "--demo-password", f"{who}-mail-pw"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            self.procs.append(p)
            self.imap_ports[f"{who}@qse.test"] = port
        for port in self.imap_ports.values():
            wait_port(port)
        self.smtp_port = free_port()
        world = self

        class Relay:
            async def handle_DATA(self, server, session, envelope):
                for rcpt in envelope.rcpt_tos:
                    world.deliver(rcpt, envelope.content)
                return "250 OK"

        def authenticate(server, session, envelope, mechanism, auth_data):
            if isinstance(auth_data, LoginPassword):
                user, pw = auth_data.login.decode(), auth_data.password.decode()
                if pw == f"{user}-mail-pw":
                    return AuthResult(success=True)
            return AuthResult(success=False, handled=False)

        self.smtp = Controller(
            Relay(), hostname="127.0.0.1", port=self.smtp_port,
            authenticator=authenticate, auth_required=True, auth_require_tls=False,
        )
        self.smtp.start()
        self.delivered = []

    def deliver(self, rcpt, content):
        port = self.imap_ports.get(rcpt.lower())
        if port is None:
            return
        who = rcpt.split("@")[0]
        c = imaplib.IMAP4("127.0.0.1", port)
        c.login(who, f"{who}-mail-pw")
        c.append("INBOX", None, imaplib.Time2Internaldate(time.time()), content)
        c.logout()
        self.delivered.append((rcpt, content))

    def config(self, address):
        return MailConfig(
            smtp_host="127.0.0.1", smtp_port=self.smtp_port, smtp_security="none",
            imap_host="127.0.0.1", imap_port=self.imap_ports[address], imap_security="none",
            username=address.split("@")[0],
        )

    def close(self):
        self.smtp.stop()
        for p in self.procs:
            p.terminate()
            p.wait(timeout=5)


@pytest.fixture(scope="module")
def world():
    w = MailWorld()
    yield w
    w.close()


class Person:
    """A web-app instance with its own data folder, logged in and ready."""

    def __init__(self, tmp, world, address):
        self.world, self.address = world, address
        self.home = tmp / address.split("@")[0]
        self.home.mkdir()

        def factory(account, mailpw):
            return SmtpImapTransport(world.config(account.address), mailpw, cache_dir=account.dir / "cache")

        self.app = create_app(self.home, transport_factory=factory, scrypt_n=FAST)
        self.c = self.app.test_client()
        self.pw = f"{address.split('@')[0]}-account-pw"
        self.mailpw = f"{address.split('@')[0]}-mail-pw"

    def csrf(self, path="/setup"):
        html = self.c.get(path, headers=HOST).get_data(as_text=True)
        return re.search(r'name="csrf" value="([^"]+)"', html).group(1)

    def post(self, path, data, csrf_from=None, **kw):
        data = dict(data)
        data["csrf"] = self.csrf(csrf_from or path)
        return self.c.post(path, data=data, headers=HOST, follow_redirects=True, **kw)

    def get(self, path):
        return self.c.get(path, headers=HOST, follow_redirects=True)

    def setup(self):
        r = self.post("/setup", {
            "address": self.address, "password": self.pw, "password2": self.pw, "provider": "custom",
            "smtp_host": "127.0.0.1", "smtp_port": self.world.smtp_port, "smtp_security": "none",
            "imap_host": "127.0.0.1", "imap_port": self.world.imap_ports[self.address], "imap_security": "none",
            "username": self.address.split("@")[0], "mailpw": self.mailpw,
        })
        assert r.status_code == 200 and "Account created" in r.get_data(as_text=True), r.get_data(as_text=True)[:500]
        return self

    def fingerprint(self):
        return Account(self.home, self.address).public_bundle().short_fingerprint()


@pytest.fixture(scope="module")
def people(world, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("people")
    return Person(tmp, world, "alice@qse.test").setup(), Person(tmp, world, "bob@qse.test").setup()


# ------------------------------------------------------------ the full journey


def test_01_connection_test_passes(people):
    alice, _ = people
    html = alice.post("/settings", {"action": "test"}, csrf_from="/settings").get_data(as_text=True)
    assert "Connected to SMTP and IMAP" in html


def test_02_cannot_write_before_keys_exchanged(people):
    alice, _ = people
    html = alice.post("/compose", {"to": "bob@qse.test", "subject": "x", "body": "y"}, csrf_from="/compose").get_data(as_text=True)
    assert "No public key yet" in html


def test_03_key_offer_travels_by_real_email(people, world):
    alice, bob = people
    before = len(world.delivered)
    html = alice.post("/contacts/send-key", {"to": "bob@qse.test"}, csrf_from="/contacts").get_data(as_text=True)
    assert "was e-mailed to bob@qse.test" in html
    assert len(world.delivered) == before + 1
    contacts = bob.get("/contacts?refresh=1").get_data(as_text=True)
    assert "Key requests" in contacts and alice.fingerprint() in contacts
    assert "New contact" in contacts


def test_04_accept_requires_fingerprint_confirmation(people):
    _, bob = people
    msg_id = re.search(r'name="msg_id" value="([^"]+)"', bob.get("/contacts?refresh=1").get_data(as_text=True)).group(1)
    html = bob.post("/contacts/accept", {"msg_id": msg_id}, csrf_from="/contacts").get_data(as_text=True)
    assert "Tick the box" in html
    assert Account(bob.home, bob.address).get_contact("alice@qse.test") is None


def test_05_accept_and_reply_with_own_key(people):
    alice, bob = people
    msg_id = re.search(r'name="msg_id" value="([^"]+)"', bob.get("/contacts?refresh=1").get_data(as_text=True)).group(1)
    html = bob.post("/contacts/accept", {"msg_id": msg_id, "verified": "yes", "reply": "yes"}, csrf_from="/contacts").get_data(as_text=True)
    assert "key added" in html and "sent back" in html
    assert Account(bob.home, bob.address).get_contact("alice@qse.test") is not None
    # Alice now has Bob's request and accepts it (no reply needed).
    alice.get("/contacts?refresh=1")
    alice_html = alice.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Key request" in alice_html
    mid = re.search(r'name="msg_id" value="([^"]+)"', alice.get("/contacts?refresh=1").get_data(as_text=True)).group(1)
    assert "key added" in alice.post("/contacts/accept", {"msg_id": mid, "verified": "yes"}, csrf_from="/contacts").get_data(as_text=True)


def test_06_encrypted_message_with_attachment_end_to_end(people, world):
    alice, bob = people
    secret = "FINAL-YEAR-SECRET-BODY"
    r = alice.post(
        "/compose",
        {"to": "bob@qse.test", "subject": "Thesis draft", "body": secret,
         "files": (__import__("io").BytesIO(b"PDF-BYTES-123"), "draft.pdf")},
        csrf_from="/compose", content_type="multipart/form-data",
    )
    assert "Encrypted message sent" in r.get_data(as_text=True)
    # What the SMTP server / mail provider actually saw: ciphertext only.
    wire = world.delivered[-1][1]
    for needle in (b"Thesis draft", secret.encode(), b"draft.pdf", b"PDF-BYTES-123"):
        assert needle not in wire
    # Bob reads it from his real IMAP inbox.
    inbox = bob.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Thesis draft" in inbox and "Verified" in inbox
    mid = re.search(r'/message/([0-9]+-[0-9]+)"', inbox).group(1)
    page = bob.get(f"/message/{mid}").get_data(as_text=True)
    assert secret in page and "Verified" in page and "draft.pdf" in page
    dl = bob.get(f"/message/{mid}/attachment/0")
    assert dl.data == b"PDF-BYTES-123"
    assert "attachment" in dl.headers["Content-Disposition"]


def test_07_sender_keeps_readable_sent_copy(people):
    alice, _ = people
    inbox = alice.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Thesis draft" in inbox and ">Me<" in inbox


def test_08_replies_work_both_ways(people):
    alice, bob = people
    bob.post("/compose", {"to": "alice@qse.test", "subject": "Re: Thesis draft", "body": "Looks great"}, csrf_from="/compose")
    html = alice.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Re: Thesis draft" in html


def test_09_non_qse_mail_in_inbox_is_ignored(people, world):
    """pymap's demo mailbox already contains ordinary mail; none of it may break or appear."""
    _, bob = people
    html = bob.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Could not" not in html and "Unreadable" not in html


def test_10_tampered_mail_on_the_server_is_flagged(people, world):
    alice, bob = people
    alice.post("/compose", {"to": "bob@qse.test", "subject": "Wire plan", "body": "ok"}, csrf_from="/compose")
    # An attacker with access to Bob's mailbox flips a byte of the stored ciphertext.
    from qsemail.client import build_eml, extract_envelope
    from qsemail.crypto import b64d, b64e

    content = world.delivered[-1][1]
    env, _, _ = extract_envelope(content)
    raw = bytearray(b64d(env["ciphertext"])); raw[5] ^= 1; env["ciphertext"] = b64e(bytes(raw))
    world.deliver("bob@qse.test", build_eml("alice@qse.test", ["bob@qse.test"], env))
    html = bob.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Unreadable" in html  # tampered copy flagged, not silently shown
    assert html.count("Wire plan") >= 1  # the genuine copy still opens


def test_11_impersonation_shows_key_mismatch(people, world):
    from qsemail import crypto
    from qsemail.client import build_eml

    alice, bob = people
    mallory = crypto.generate_identity("mallory@qse.test")
    fake = crypto.Identity(
        crypto.PublicBundle("alice@qse.test", mallory.public.x25519, mallory.public.ed25519,
                            mallory.public.mlkem768, mallory.public.mldsa65),
        mallory.x25519_sk, mallory.ed25519_sk, mallory.mlkem_sk, mallory.mldsa_sk)
    bob_pub = Account(bob.home, bob.address).public_bundle()
    env = crypto.encrypt_message(fake, [bob_pub], "URGENT wire funds", "send money")
    world.deliver("bob@qse.test", build_eml("alice@qse.test", ["bob@qse.test"], env))
    html = bob.get("/inbox?refresh=1").get_data(as_text=True)
    assert "Key mismatch" in html, (seen(html), dump(bob, world))


def test_12_key_offer_with_mismatched_from_is_refused(people, world):
    from qsemail.keyexchange import build_key_offer_eml

    _, bob = people
    from qsemail import crypto

    mallory = crypto.generate_identity("mallory@qse.test")
    eml = build_key_offer_eml(mallory.public, "bob@qse.test").replace(b"From: mallory@qse.test", b"From: carol@qse.test")
    world.deliver("bob@qse.test", eml)
    html = bob.get("/contacts?refresh=1").get_data(as_text=True)
    assert "does not match the key" in html, seen(html)


def test_13_changed_key_for_known_contact_is_flagged(people, world):
    from qsemail import crypto
    from qsemail.keyexchange import build_key_offer_eml

    _, bob = people
    imposter = crypto.generate_identity("alice@qse.test")  # fresh keys, same address
    world.deliver("bob@qse.test", build_key_offer_eml(imposter.public, "bob@qse.test"))
    html = bob.get("/contacts?refresh=1").get_data(as_text=True)
    assert "Key changed" in html and "could be an attack" in html, seen(html)
    mid = re.findall(r'name="msg_id" value="([^"]+)"', html)[-1]
    out = bob.post("/contacts/accept", {"msg_id": mid, "verified": "yes"}, csrf_from="/contacts").get_data(as_text=True)
    assert "KEY CHANGED" in out
    assert Account(bob.home, bob.address).get_contact("alice@qse.test").fingerprint() != imposter.public.fingerprint()


def test_14_inbox_is_cached_after_first_fetch(people):
    _, bob = people
    cache = Account(bob.home, bob.address).dir / "cache"
    assert cache.exists() and any(cache.glob("*.eml"))
    assert all((f.stat().st_mode & 0o777) == 0o600 for f in cache.glob("*.eml"))


def test_15_mail_password_is_encrypted_on_disk(people):
    alice, _ = people
    acct = Account(alice.home, alice.address)
    blob = (acct.dir / "mailpw.enc").read_bytes()
    assert alice.mailpw.encode() not in blob
    assert acct.open_secret(alice.pw, "mailpw") == alice.mailpw
    assert alice.mailpw.encode() not in (acct.dir / "transport.json").read_bytes()
    assert ((acct.dir / "mailpw.enc").stat().st_mode & 0o777) == 0o600


def test_16_wrong_mail_password_gives_clear_error(people, world, tmp_path):
    t = SmtpImapTransport(world.config("bob@qse.test"), "definitely-wrong")
    ok, text = t.check()
    assert not ok and "IMAP" in text and "SMTP" in text


def test_17_lock_and_unlock_round_trip(people):
    alice, _ = people
    alice.post("/logout", {}, csrf_from="/inbox")
    assert "Unlock" in alice.get("/inbox").get_data(as_text=True)
    bad = alice.post("/login", {"address": alice.address, "password": "nope-nope-1"}, csrf_from="/login").get_data(as_text=True)
    assert "Wrong password" in bad
    good = alice.post("/login", {"address": alice.address, "password": alice.pw}, csrf_from="/login").get_data(as_text=True)
    assert "Inbox" in good


def test_18_regression_batch_fetch_of_many_uncached_messages(world):
    """imaplib consumes UIDVALIDITY when read; a fresh transport must still fetch ALL new messages."""
    from qsemail.client import build_eml
    from qsemail import crypto

    ident = crypto.generate_identity("alice@qse.test")
    bob_ident = crypto.generate_identity("bob@qse.test")
    for i in range(4):
        env = crypto.encrypt_message(ident, [bob_ident.public], f"batch {i}", "x")
        world.deliver("bob@qse.test", build_eml("alice@qse.test", ["bob@qse.test"], env))
    t = SmtpImapTransport(world.config("bob@qse.test"), "bob-mail-pw")  # no cache: everything is uncached
    ids = t.list_ids()
    got = t.fetch_many(ids)
    errors = {k: v for k, v in got.items() if isinstance(v, Exception)}
    assert len(ids) >= 4 and not errors, errors


def test_19_wrong_smtp_login_is_rejected(world):
    cfg = world.config("alice@qse.test")
    ok, text = SmtpImapTransport(cfg, "wrong-password").check()
    assert not ok and "SMTP" in text
