"""High-level client: turn envelopes into real RFC 5322 e-mails and back."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import formatdate, make_msgid, parseaddr
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from .crypto import (
    DecryptedMessage,
    DecryptionError,
    Identity,
    PublicBundle,
    QSEError,
    decrypt_message,
    encrypt_message,
    normalize_address,
)
from .keyexchange import KEY_HEADER_VALUE, build_key_offer_eml, parse_key_offer
from .keystore import Account
from .transport import Transport

ENVELOPE_FILENAME = "message.qse"
ENVELOPE_MIME = ("application", "x-qsemail")
STUB_SUBJECT = "[QSE] Encrypted message"
STUB_BODY = (
    "This message is end-to-end encrypted with a hybrid post-quantum scheme "
    "(X25519 + ML-KEM-768, AES-256-GCM).\n"
    "Open the attached message.qse with a Quantum Secure Email client.\n"
)


@dataclass
class InboxEntry:
    msg_id: str
    kind: str  # "message" | "key" | "other"
    header_from: str = ""
    header_date: str = ""
    message: Optional[DecryptedMessage] = None
    offer: Optional[PublicBundle] = None
    error: str = ""


def build_eml(sender: str, recipients: Sequence[str], envelope: dict) -> bytes:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = STUB_SUBJECT  # real subject is inside the ciphertext
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=sender.split("@", 1)[1])
    msg["X-QS-Email"] = "1"
    msg.set_content(STUB_BODY)
    msg.add_attachment(
        json.dumps(envelope).encode("utf-8"),
        maintype=ENVELOPE_MIME[0],
        subtype=ENVELOPE_MIME[1],
        filename=ENVELOPE_FILENAME,
    )
    return msg.as_bytes(policy=policy.SMTP)  # CRLF line endings, required on the SMTP wire


def extract_envelope(eml: bytes) -> Tuple[dict, str, str]:
    """Return (envelope, From header, Date header)."""
    parsed = BytesParser(policy=policy.default).parsebytes(eml)
    for part in parsed.walk():
        if part.get_filename() == ENVELOPE_FILENAME:
            payload = part.get_payload(decode=True)
            return json.loads(payload), str(parsed.get("From", "")), str(parsed.get("Date", ""))
    raise QSEError("not a Quantum Secure Email message (no message.qse attachment)")


def _header_kind(eml: bytes) -> str:
    parsed = BytesParser(policy=policy.default).parsebytes(eml, headersonly=True)
    return "key" if str(parsed.get("X-QS-Email", "")).strip().lower() == KEY_HEADER_VALUE else "message"


def safe_filename(name: str) -> str:
    base = os.path.basename(name.replace("\\", "/")).strip().lstrip(".")
    return base or "attachment"


class QSEClient:
    def __init__(self, account: Account, identity: Identity, transport: Transport):
        self.account = account
        self.identity = identity
        self.transport = transport

    # ---- sending
    def send(
        self,
        to: Sequence[str],
        subject: str,
        body: str,
        attachments: Sequence[Tuple[str, bytes]] = (),
        include_self: bool = True,
    ) -> str:
        addrs = [normalize_address(a) for a in to]
        bundles = []
        for a in addrs:
            b = self.account.get_contact(a)
            if b is None:
                raise QSEError(
                    f"no public key for {a}. Exchange keys first (refusing to send unencrypted)."
                )
            bundles.append(b)
        if include_self:
            bundles.append(self.identity.public)
        envelope = encrypt_message(self.identity, bundles, subject, body, attachments)
        wire_rcpts = list(dict.fromkeys(addrs + ([self.identity.public.address] if include_self else [])))
        eml = build_eml(self.identity.public.address, wire_rcpts, envelope)
        self.transport.send(eml, self.identity.public.address, wire_rcpts)
        return envelope["message_id"]

    def send_key_offer(self, to: str) -> None:
        to = normalize_address(to)
        eml = build_key_offer_eml(self.identity.public, to)
        self.transport.send(eml, self.identity.public.address, [to])

    # ---- receiving
    def _lookup(self, address: str) -> Optional[PublicBundle]:
        """Contacts, plus ourselves: our own sent copies verify against our own keys, and a
        forged "from me" message signed by someone else is reported as a key mismatch."""
        if address == self.identity.public.address:
            return self.identity.public
        return self.account.get_contact(address)

    def read(self, msg_id: str) -> DecryptedMessage:
        envelope, _, _ = extract_envelope(self.transport.fetch(msg_id))
        return decrypt_message(self.identity, envelope, self._lookup)

    def inbox(self, limit: Optional[int] = None) -> List[InboxEntry]:
        """Oldest first. Includes encrypted messages and incoming key offers."""
        ids = self.transport.list_ids()
        if limit:
            ids = ids[-limit:]
        raw = self.transport.fetch_many(ids)
        entries: List[InboxEntry] = []
        for mid in ids:
            data = raw[mid]
            if isinstance(data, Exception):
                entries.append(InboxEntry(mid, "other", error=str(data)))
                continue
            try:
                if _header_kind(data) == "key":
                    bundle, claimed = parse_key_offer(data)
                    entries.append(InboxEntry(mid, "key", header_from=claimed, offer=bundle))
                    continue
                envelope, hfrom, hdate = extract_envelope(data)
            except QSEError as exc:
                entries.append(InboxEntry(mid, "other", error=str(exc)))
                continue
            try:
                msg = decrypt_message(self.identity, envelope, self._lookup)
                entries.append(InboxEntry(mid, "message", hfrom, hdate, message=msg))
            except DecryptionError as exc:
                entries.append(InboxEntry(mid, "message", hfrom, hdate, error=str(exc)))
        return entries

    def get_key_offer(self, msg_id: str) -> Tuple[PublicBundle, str]:
        return parse_key_offer(self.transport.fetch(msg_id))

    @staticmethod
    def save_attachments(msg: DecryptedMessage, directory: Path) -> List[Path]:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        saved = []
        for name, data in msg.attachments:
            target = directory / safe_filename(name)
            i = 1
            while target.exists():
                target = directory / f"{target.stem}_{i}{target.suffix}"
                i += 1
            target.write_bytes(data)
            saved.append(target)
        return saved
