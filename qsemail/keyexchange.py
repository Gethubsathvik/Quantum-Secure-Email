"""Public-key offers sent by e-mail, so two people can exchange keys without file swapping.

A key offer is NOT trusted automatically: anyone can send an e-mail claiming to be anyone.
The receiving user must compare the fingerprint with the sender over another channel
(phone call, in person, messaging app) before accepting it.
"""
from __future__ import annotations

import json
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import formatdate, make_msgid, parseaddr
from typing import Tuple

from .crypto import PublicBundle, QSEError, normalize_address

KEY_FILENAME = "publickey.qsk"
KEY_HEADER_VALUE = "key"


def build_key_offer_eml(bundle: PublicBundle, to_address: str) -> bytes:
    to_address = normalize_address(to_address)
    msg = EmailMessage()
    msg["From"] = bundle.address
    msg["To"] = to_address
    msg["Subject"] = f"[QSE] Public key from {bundle.address}"
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=bundle.address.split("@", 1)[1])
    msg["X-QS-Email"] = KEY_HEADER_VALUE
    msg.set_content(
        f"{bundle.address} wants to exchange keys for quantum-secure e-mail.\n\n"
        f"Fingerprint: {bundle.short_fingerprint()}\n\n"
        "Before you accept, confirm this fingerprint with the sender by phone or in person. "
        "Do not trust it just because this e-mail arrived.\n"
    )
    msg.add_attachment(
        json.dumps(bundle.to_dict()).encode("utf-8"),
        maintype="application", subtype="x-qsemail-key", filename=KEY_FILENAME,
    )
    return msg.as_bytes(policy=policy.SMTP)


def parse_key_offer(eml: bytes) -> Tuple[PublicBundle, str]:
    """Return (bundle, claimed sender address taken from the From header)."""
    parsed = BytesParser(policy=policy.default).parsebytes(eml)
    for part in parsed.walk():
        if part.get_filename() == KEY_FILENAME:
            bundle = PublicBundle.from_dict(json.loads(part.get_payload(decode=True)))
            return bundle, parseaddr(str(parsed.get("From", "")))[1].strip().lower()
    raise QSEError("no public key attachment found")
