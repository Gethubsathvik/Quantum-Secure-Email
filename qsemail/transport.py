"""Mail transports.

SmtpImapTransport - real e-mail through any SMTP + IMAP provider (Gmail, Outlook, Yahoo, your
                    own server). The provider only ever stores ciphertext.
LocalTransport    - folder-based mailbox used by the automated tests and for offline development.
"""
from __future__ import annotations

import imaplib
import json
import os
import re
import smtplib
import ssl
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .crypto import QSEError

PROVIDERS: Dict[str, dict] = {
    "gmail": dict(
        label="Gmail",
        smtp_host="smtp.gmail.com", smtp_port=587, smtp_security="starttls",
        imap_host="imap.gmail.com", imap_port=993, imap_security="ssl",
        help="Turn on 2-Step Verification, then create an App password at myaccount.google.com/apppasswords.",
    ),
    "outlook": dict(
        label="Outlook / Microsoft 365",
        smtp_host="smtp-mail.outlook.com", smtp_port=587, smtp_security="starttls",
        imap_host="outlook.office365.com", imap_port=993, imap_security="ssl",
        help="Use an app password. Some Microsoft accounts only allow OAuth sign-in and will not work here.",
    ),
    "yahoo": dict(
        label="Yahoo Mail",
        smtp_host="smtp.mail.yahoo.com", smtp_port=587, smtp_security="starttls",
        imap_host="imap.mail.yahoo.com", imap_port=993, imap_security="ssl",
        help="Generate an app password under Account security.",
    ),
    "custom": dict(
        label="Other (enter manually)",
        smtp_host="", smtp_port=587, smtp_security="starttls",
        imap_host="", imap_port=993, imap_security="ssl",
        help="Use your provider's SMTP and IMAP settings.",
    ),
}

_ID_RE = re.compile(r"^\d+-\d+$")


class Transport:
    def send(self, eml: bytes, sender: str, recipients: Sequence[str]) -> None:
        raise NotImplementedError

    def list_ids(self) -> List[str]:
        raise NotImplementedError

    def fetch(self, msg_id: str) -> bytes:
        raise NotImplementedError

    def fetch_many(self, ids: Sequence[str]) -> Dict[str, Union[bytes, Exception]]:
        out: Dict[str, Union[bytes, Exception]] = {}
        for i in ids:
            try:
                out[i] = self.fetch(i)
            except Exception as exc:
                out[i] = exc
        return out


class LocalTransport(Transport):
    """Each address gets <root>/<address>/inbox/*.eml (tests and offline development)."""

    def __init__(self, root: Path, owner: str):
        self.root = Path(root)
        self.owner = owner

    def _inbox(self, address: str) -> Path:
        return self.root / address / "inbox"

    def send(self, eml: bytes, sender: str, recipients: Sequence[str]) -> None:
        for rcpt in recipients:
            box = self._inbox(rcpt)
            box.mkdir(parents=True, exist_ok=True)
            (box / f"{time.time_ns()}-{os.urandom(4).hex()}.eml").write_bytes(eml)

    def list_ids(self) -> List[str]:
        box = self._inbox(self.owner)
        return sorted(p.name for p in box.glob("*.eml")) if box.exists() else []

    def fetch(self, msg_id: str) -> bytes:
        if Path(msg_id).name != msg_id:
            raise QSEError("invalid message id")
        path = self._inbox(self.owner) / msg_id
        if not path.exists():
            raise QSEError(f"no such message: {msg_id}")
        return path.read_bytes()


@dataclass
class MailConfig:
    smtp_host: str
    smtp_port: int = 587
    smtp_security: str = "starttls"  # ssl | starttls | none (none: localhost testing only)
    imap_host: str = ""
    imap_port: int = 993
    imap_security: str = "ssl"  # ssl | none
    username: str = ""

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, path: Path) -> "MailConfig":
        return cls(**json.loads(path.read_text()))

    @classmethod
    def from_provider(cls, provider: str, username: str) -> "MailConfig":
        p = PROVIDERS[provider]
        return cls(p["smtp_host"], p["smtp_port"], p["smtp_security"],
                   p["imap_host"], p["imap_port"], p["imap_security"], username)


class SmtpImapTransport(Transport):
    """The mail password comes from the caller and is never written to disk in the clear.

    Fetched messages (ciphertext only) are cached under `cache_dir`, keyed by IMAP
    UIDVALIDITY + UID, so each message crosses the network once.
    """

    def __init__(self, config: MailConfig, password: str, cache_dir: Optional[Path] = None):
        self.cfg = config
        self.password = password
        self.cache_dir = Path(cache_dir) if cache_dir else None

    # ---- SMTP
    def _smtp(self) -> smtplib.SMTP:
        c = self.cfg
        if not c.smtp_host:
            raise QSEError("SMTP is not configured")
        ctx = ssl.create_default_context()
        server = (smtplib.SMTP_SSL(c.smtp_host, c.smtp_port, context=ctx, timeout=30)
                  if c.smtp_security == "ssl" else smtplib.SMTP(c.smtp_host, c.smtp_port, timeout=30))
        try:
            server.ehlo()
            if c.smtp_security == "starttls":
                server.starttls(context=ctx)
                server.ehlo()
            if c.username:
                server.login(c.username, self.password)
        except Exception:
            server.close()
            raise
        return server

    def send(self, eml: bytes, sender: str, recipients: Sequence[str]) -> None:
        with self._smtp() as server:
            server.sendmail(sender, list(recipients), eml)

    # ---- IMAP
    def _imap(self) -> imaplib.IMAP4:
        c = self.cfg
        if not c.imap_host:
            raise QSEError("IMAP is not configured")
        conn = (imaplib.IMAP4_SSL(c.imap_host, c.imap_port, ssl_context=ssl.create_default_context(), timeout=30)
                if c.imap_security == "ssl" else imaplib.IMAP4(c.imap_host, c.imap_port, timeout=30))
        try:
            conn.login(c.username, self.password)
        except Exception:
            try:
                conn.logout()
            except Exception:
                pass
            raise
        return conn

    @staticmethod
    def _uidvalidity(conn: imaplib.IMAP4) -> str:
        _, dat = conn.response("UIDVALIDITY")
        return dat[0].decode() if dat and dat[0] else "0"

    @staticmethod
    def _close(conn: imaplib.IMAP4) -> None:
        try:
            conn.logout()
        except Exception:
            pass

    def list_ids(self) -> List[str]:
        conn = self._imap()
        try:
            conn.select("INBOX", readonly=True)
            uv = self._uidvalidity(conn)
            typ, data = conn.uid("SEARCH", None, "HEADER", "X-QS-Email", '""')
            if typ != "OK" or not data or not data[0]:
                return []
            uids = sorted(int(u) for u in data[0].split())
            return [f"{uv}-{u}" for u in uids]
        finally:
            self._close(conn)

    def _cache_file(self, msg_id: str) -> Optional[Path]:
        return self.cache_dir / f"{msg_id}.eml" if self.cache_dir else None

    def _cache_read(self, msg_id: str) -> Optional[bytes]:
        f = self._cache_file(msg_id)
        return f.read_bytes() if f and f.exists() else None

    def _cache_write(self, msg_id: str, data: bytes) -> None:
        f = self._cache_file(msg_id)
        if f:
            f.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)

    def _fetch_uncached(self, conn: imaplib.IMAP4, msg_id: str, server_uv: str) -> bytes:
        uv, uid = msg_id.split("-")
        if server_uv != uv:
            raise QSEError("mailbox was reset on the server; refresh the inbox")
        typ, data = conn.uid("FETCH", uid, "(BODY.PEEK[])")
        if typ != "OK" or not data or not isinstance(data[0], tuple):
            raise QSEError(f"no such message: {msg_id}")
        return data[0][1]

    def fetch(self, msg_id: str) -> bytes:
        res = self.fetch_many([msg_id])[msg_id]
        if isinstance(res, Exception):
            raise res
        return res

    def fetch_many(self, ids: Sequence[str]) -> Dict[str, Union[bytes, Exception]]:
        out: Dict[str, Union[bytes, Exception]] = {}
        todo = []
        for i in ids:
            if not _ID_RE.match(i):
                out[i] = QSEError("invalid message id")
                continue
            cached = self._cache_read(i)
            if cached is not None:
                out[i] = cached
            else:
                todo.append(i)
        if todo:
            conn = self._imap()
            try:
                conn.select("INBOX", readonly=True)
                # imaplib.response() consumes the value when read, so read it exactly once per connection.
                server_uv = self._uidvalidity(conn)
                for i in todo:
                    try:
                        data = self._fetch_uncached(conn, i, server_uv)
                        self._cache_write(i, data)
                        out[i] = data
                    except Exception as exc:
                        out[i] = exc
            finally:
                self._close(conn)
        return out

    # ---- settings page "Test connection"
    def check(self) -> Tuple[bool, str]:
        problems = []
        try:
            self._smtp().close()
        except Exception as exc:
            problems.append(f"SMTP: {type(exc).__name__}: {exc}")
        try:
            conn = self._imap()
            try:
                conn.select("INBOX", readonly=True)
            finally:
                self._close(conn)
        except Exception as exc:
            problems.append(f"IMAP: {type(exc).__name__}: {exc}")
        return (not problems, "Connected to SMTP and IMAP." if not problems else " | ".join(problems))
