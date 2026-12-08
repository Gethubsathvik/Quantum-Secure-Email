"""Local web interface for the Quantum Secure Email client.

Security model
  * Binds to 127.0.0.1 only; requests whose Host header is not local are rejected (DNS rebinding).
  * Private keys never leave the server process. They are decrypted at unlock time and held in
    memory for the lifetime of the session (idle timeout), then dropped.
  * HttpOnly + SameSite=Strict session cookie, per-session CSRF token on every POST,
    strict Content-Security-Policy (no inline scripts or styles), no caching.
  * Message bodies are rendered as escaped plain text only; attachments are download-only.
"""
from __future__ import annotations

import imaplib
import io
import json
import re
import secrets
import smtplib
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from flask import Flask, Response, abort, g, redirect, render_template, request, send_file, url_for

from .client import InboxEntry, QSEClient, safe_filename
from .crypto import Identity, PublicBundle, QSEError, normalize_address
from .keystore import DEFAULT_SCRYPT_N, Account, KeyChangedError, KeystoreError, list_accounts
from .transport import PROVIDERS, MailConfig, SmtpImapTransport, Transport

IDLE_TIMEOUT = 15 * 60
COOKIE = "qse_sid"
INBOX_LIMIT = 50
REFRESH_AFTER = 30  # seconds
NETWORK_ERRORS = (QSEError, OSError, imaplib.IMAP4.error, smtplib.SMTPException)
PUBLIC_ENDPOINTS = {"login", "setup", "static"}


@dataclass
class Session:
    sid: str
    csrf: str
    last_seen: float
    account: Optional[Account] = None
    identity: Optional[Identity] = None
    mailpw: str = ""
    client: Optional[QSEClient] = None
    entries: List[InboxEntry] = field(default_factory=list)
    fetched_at: float = 0.0
    flashes: List[tuple] = field(default_factory=list)

    @property
    def unlocked(self) -> bool:
        return self.identity is not None


def _new_session() -> Session:
    return Session(sid=secrets.token_urlsafe(32), csrf=secrets.token_urlsafe(24), last_seen=time.time())


def default_transport_factory(account: Account, mailpw: str) -> Transport:
    if not account.transport_path.exists():
        raise QSEError("Mail settings are not configured yet. Open Settings.")
    return SmtpImapTransport(MailConfig.load(account.transport_path), mailpw, cache_dir=account.dir / "cache")


def create_app(
    home,
    transport_factory: Optional[Callable[[Account, str], Transport]] = None,
    scrypt_n: int = DEFAULT_SCRYPT_N,
    idle_timeout: int = IDLE_TIMEOUT,
    allowed_hosts=("127.0.0.1", "localhost", "[::1]"),
) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
    home = Path(home)
    sessions: Dict[str, Session] = {}
    failures: Dict[str, tuple] = {}  # address -> (count, locked_until)
    factory = transport_factory or default_transport_factory

    # ------------------------------------------------------------------ helpers
    def flash(kind: str, text: str) -> None:
        g.sess.flashes.append((kind, text))

    def start_unlocked_session(account: Account, identity: Identity, mailpw: str) -> None:
        sessions.pop(g.sess.sid, None)
        s = _new_session()
        s.account, s.identity, s.mailpw = account, identity, mailpw
        sessions[s.sid] = s
        g.sess = s
        g.set_cookie = True

    def client_for(s: Session) -> QSEClient:
        if s.client is None:
            s.client = QSEClient(s.account, s.identity, factory(s.account, s.mailpw))
        return s.client

    def refresh(s: Session, force: bool = False) -> Optional[str]:
        if not force and s.fetched_at and time.time() - s.fetched_at < REFRESH_AFTER:
            return None
        try:
            s.entries = list(reversed(client_for(s).inbox(limit=INBOX_LIMIT)))
            s.fetched_at = time.time()
            return None
        except NETWORK_ERRORS as exc:
            return f"Could not fetch mail: {exc}"

    def pending_offers(s: Session):
        out = []
        for e in s.entries:
            if e.kind != "key" or e.offer is None or e.offer.address == s.account.address:
                continue
            existing = s.account.get_contact(e.offer.address)
            if existing is None:
                state = "new"
            elif existing.fingerprint() == e.offer.fingerprint():
                continue
            else:
                state = "changed"
            out.append({"entry": e, "state": state, "claimed_matches": e.header_from == e.offer.address})
        return out

    # ------------------------------------------------------------ request hooks
    @app.before_request
    def guard():
        host = request.host
        host = host.split("]")[0] + "]" if host.startswith("[") else host.rsplit(":", 1)[0]
        if host not in allowed_hosts:
            abort(400)
        now = time.time()
        for sid in [k for k, v in sessions.items() if now - v.last_seen > idle_timeout]:
            del sessions[sid]
        s = sessions.get(request.cookies.get(COOKIE, ""))
        g.set_cookie = False
        if s is None:
            s = _new_session()
            sessions[s.sid] = s
            g.set_cookie = True
        s.last_seen = now
        g.sess = s
        if request.endpoint == "static":
            return None
        if request.method == "POST" and not secrets.compare_digest(request.form.get("csrf", ""), s.csrf):
            abort(400)
        if request.endpoint not in PUBLIC_ENDPOINTS and not s.unlocked:
            return redirect(url_for("login"))
        return None

    @app.after_request
    def secure(resp: Response):
        s = getattr(g, "sess", None)
        if s is not None and getattr(g, "set_cookie", False):
            resp.set_cookie(COOKIE, s.sid, httponly=True, samesite="Strict", path="/")
        resp.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.context_processor
    def inject():
        s = g.sess
        flashes, s.flashes = s.flashes, []
        return {
            "sess": s,
            "csrf": s.csrf,
            "flashes": flashes,
            "pending_count": len(pending_offers(s)) if s.unlocked else 0,
            "providers": PROVIDERS,
        }

    @app.errorhandler(400)
    def bad_request(_):
        return Response("Bad request (expired form or wrong host). Go back and reload the page.", status=400)

    # ------------------------------------------------------------------- pages
    @app.route("/")
    def index():
        if g.sess.unlocked:
            return redirect(url_for("inbox"))
        return redirect(url_for("login") if list_accounts(home) else url_for("setup"))

    @app.route("/setup", methods=["GET", "POST"])
    def setup():
        form = request.form
        if request.method == "POST":
            try:
                address = normalize_address(form.get("address", ""))
                pw = form.get("password", "")
                if pw != form.get("password2", ""):
                    raise QSEError("Passwords do not match.")
                provider = form.get("provider", "custom")
                if provider not in PROVIDERS:
                    raise QSEError("Unknown mail provider.")
                mailpw = form.get("mailpw", "")
                account = Account(home, address)
                identity = account.create(pw, scrypt_n=scrypt_n)
                cfg = MailConfig(
                    smtp_host=form.get("smtp_host", "").strip(),
                    smtp_port=int(form.get("smtp_port") or 587),
                    smtp_security=form.get("smtp_security", "starttls"),
                    imap_host=form.get("imap_host", "").strip(),
                    imap_port=int(form.get("imap_port") or 993),
                    imap_security=form.get("imap_security", "ssl"),
                    username=form.get("username", "").strip() or address,
                )
                cfg.save(account.transport_path)
                if mailpw:
                    account.seal_secret(pw, "mailpw", mailpw, scrypt_n=scrypt_n)
                start_unlocked_session(account, identity, mailpw)
                flash("ok", "Account created. Your keys were generated on this computer.")
                return redirect(url_for("contacts"))
            except (QSEError, ValueError) as exc:
                flash("error", str(exc))
        return render_template("setup.html", form=form)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        accounts = list_accounts(home)
        if not accounts:
            return redirect(url_for("setup"))
        if request.method == "POST":
            address = request.form.get("address", "")
            count, until = failures.get(address, (0, 0))
            if time.time() < until:
                flash("error", "Too many failed attempts. Wait a minute and try again.")
            else:
                try:
                    account = Account(home, address)
                    pw = request.form.get("password", "")
                    identity = account.load(pw)
                    mailpw = account.open_secret(pw, "mailpw") or ""
                    failures.pop(address, None)
                    start_unlocked_session(account, identity, mailpw)
                    return redirect(url_for("inbox"))
                except KeystoreError:
                    count += 1
                    failures[address] = (count, time.time() + 60 if count >= 5 else 0)
                    flash("error", "Wrong password.")
                except QSEError as exc:
                    flash("error", str(exc))
        return render_template("login.html", accounts=accounts)

    @app.route("/logout", methods=["POST"])
    def logout():
        sessions.pop(g.sess.sid, None)
        s = _new_session()
        sessions[s.sid] = s
        g.sess, g.set_cookie = s, True
        return redirect(url_for("login"))

    @app.route("/inbox")
    def inbox():
        s = g.sess
        err = refresh(s, force=request.args.get("refresh") == "1")
        if err:
            flash("error", err)
        return render_template("inbox.html", entries=s.entries, me=s.account.address)

    @app.route("/message/<msg_id>")
    def message(msg_id):
        s = g.sess
        try:
            msg = client_for(s).read(msg_id)
        except NETWORK_ERRORS as exc:
            flash("error", f"Could not open message: {exc}")
            return redirect(url_for("inbox"))
        return render_template("message.html", m=msg, msg_id=msg_id)

    @app.route("/message/<msg_id>/attachment/<int:n>")
    def attachment(msg_id, n):
        try:
            msg = client_for(g.sess).read(msg_id)
        except NETWORK_ERRORS:
            abort(404)
        if not 0 <= n < len(msg.attachments):
            abort(404)
        name, data = msg.attachments[n]
        return send_file(io.BytesIO(data), as_attachment=True, download_name=safe_filename(name),
                         mimetype="application/octet-stream")

    @app.route("/compose", methods=["GET", "POST"])
    def compose():
        s = g.sess
        form = request.form
        if request.method == "POST":
            try:
                to = [x for x in re.split(r"[,\s;]+", form.get("to", "")) if x]
                if not to:
                    raise QSEError("Enter at least one recipient.")
                addrs = [normalize_address(a) for a in to]
                missing = [a for a in addrs if s.account.get_contact(a) is None]
                if missing:
                    raise QSEError(
                        "No public key yet for: " + ", ".join(missing) +
                        ". Open Contacts and send them your key; you can write to them once they accept and reply."
                    )
                files = [(safe_filename(f.filename), f.read()) for f in request.files.getlist("files") if f and f.filename]
                client_for(s).send(addrs, form.get("subject", "").strip() or "(no subject)", form.get("body", ""), files)
                s.fetched_at = 0
                flash("ok", "Encrypted message sent to " + ", ".join(addrs) + ".")
                return redirect(url_for("inbox", refresh=1))
            except NETWORK_ERRORS as exc:
                flash("error", f"Not sent: {exc}")
        return render_template("compose.html", form=form)

    @app.route("/contacts")
    def contacts():
        s = g.sess
        err = refresh(s, force=request.args.get("refresh") == "1")
        if err:
            flash("error", err)
        return render_template(
            "contacts.html", contacts=s.account.list_contacts(), offers=pending_offers(s),
            mine=s.identity.public,
        )

    @app.route("/contacts/send-key", methods=["POST"])
    def send_key():
        try:
            to = normalize_address(request.form.get("to", ""))
            client_for(g.sess).send_key_offer(to)
            flash("ok", f"Your public key was e-mailed to {to}. Confirm your fingerprint with them by phone.")
        except NETWORK_ERRORS as exc:
            flash("error", f"Not sent: {exc}")
        return redirect(url_for("contacts"))

    @app.route("/contacts/accept", methods=["POST"])
    def accept_key():
        s = g.sess
        try:
            if request.form.get("verified") != "yes":
                raise QSEError("Tick the box to confirm you checked the fingerprint with the sender.")
            bundle, claimed = client_for(s).get_key_offer(request.form.get("msg_id", ""))
            if claimed != bundle.address:
                raise QSEError("The From address does not match the key's address. Not accepted.")
            force = request.form.get("force") == "yes"
            status = s.account.add_contact(bundle, force=force)
            flash("ok", f"{bundle.address}: key {status}.")
            if status == "added" and request.form.get("reply") == "yes":
                client_for(s).send_key_offer(bundle.address)
                flash("ok", "Your key was sent back to them.")
        except KeyChangedError as exc:
            flash("error", str(exc).splitlines()[0] + " Tick 'replace' only if you verified the new fingerprint.")
        except NETWORK_ERRORS as exc:
            flash("error", str(exc))
        return redirect(url_for("contacts"))

    @app.route("/contacts/import", methods=["POST"])
    def import_key():
        try:
            raw = request.form.get("bundle", "").strip()
            f = request.files.get("file")
            if f and f.filename:
                raw = f.read().decode("utf-8", "replace")
            if request.form.get("verified") != "yes":
                raise QSEError("Tick the box to confirm you verified the fingerprint.")
            bundle = PublicBundle.from_dict(json.loads(raw))
            status = g.sess.account.add_contact(bundle, force=request.form.get("force") == "yes")
            flash("ok", f"{bundle.address}: key {status}.")
        except json.JSONDecodeError:
            flash("error", "That is not a valid key file.")
        except KeyChangedError as exc:
            flash("error", str(exc).splitlines()[0])
        except QSEError as exc:
            flash("error", str(exc))
        return redirect(url_for("contacts"))

    @app.route("/key.json")
    def my_key():
        s = g.sess
        body = json.dumps(s.identity.public.to_dict(), indent=2)
        return Response(body, mimetype="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{s.account.address}.qsk.json"'})

    @app.route("/settings", methods=["GET", "POST"])
    def settings():
        s = g.sess
        acct = s.account
        if request.method == "POST":
            action = request.form.get("action")
            try:
                if action == "test":
                    ok, text = client_for(s).transport.check()  # type: ignore[attr-defined]
                    flash("ok" if ok else "error", text)
                elif action == "save":
                    f = request.form
                    cfg = MailConfig(
                        smtp_host=f.get("smtp_host", "").strip(), smtp_port=int(f.get("smtp_port") or 587),
                        smtp_security=f.get("smtp_security", "starttls"),
                        imap_host=f.get("imap_host", "").strip(), imap_port=int(f.get("imap_port") or 993),
                        imap_security=f.get("imap_security", "ssl"),
                        username=f.get("username", "").strip() or acct.address,
                    )
                    new_mailpw = f.get("mailpw", "")
                    if new_mailpw:
                        acct.seal_secret(f.get("account_password", ""), "mailpw", new_mailpw, scrypt_n=scrypt_n)
                        s.mailpw = new_mailpw
                    cfg.save(acct.transport_path)
                    s.client, s.fetched_at = None, 0
                    flash("ok", "Mail settings saved.")
            except (QSEError, ValueError, AttributeError) as exc:
                flash("error", f"Not saved: {exc}")
        cfg = MailConfig.load(acct.transport_path) if acct.transport_path.exists() else MailConfig(smtp_host="")
        return render_template("settings.html", cfg=cfg, mine=s.identity.public, has_mailpw=bool(s.mailpw))

    return app
