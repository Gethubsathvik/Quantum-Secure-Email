"""Hybrid post-quantum cryptography core for the Quantum Secure Email client.

Cipher suite (all free / open source primitives):

    Key exchange : X25519  +  ML-KEM-768 (FIPS 203)   -> combined with HKDF-SHA256
    Content AEAD : AES-256-GCM
    Signatures   : Ed25519 +  ML-DSA-65  (FIPS 204)   -> BOTH must verify

"Hybrid" means an attacker must break BOTH the classical and the post-quantum
algorithm to read or forge a message, so the client is safe even if one of
them turns out to be weak.

Message flow (sign-then-encrypt, one wrapped key per recipient):

    1. Build `signed` = {from, to[], subject, body, attachments, sent_at, message_id}
    2. Sign canonical(signed) with Ed25519 and ML-DSA-65.
    3. Encrypt {signed, sigs} under a random 256-bit content key (AES-256-GCM).
    4. For every recipient: ephemeral X25519 + ML-KEM-768 encapsulation ->
       HKDF -> key-encryption key -> AES-GCM wraps the content key.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional, Sequence, Tuple

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pqcrypto.kem.ml_kem_768 import (
    PUBLIC_KEY_SIZE as MLKEM_PK_LEN,
    decaps as kem_decaps,
    encaps as kem_encaps,
    keygen as kem_keygen,
)
from pqcrypto.sign.ml_dsa_65 import (
    PUBLIC_KEY_SIZE as MLDSA_PK_LEN,
    keygen as dsa_keygen,
    sign as dsa_sign,
    verify as dsa_verify,
)

VERSION = 1
SUITE = "X25519+ML-KEM-768/HKDF-SHA256/AES-256-GCM/Ed25519+ML-DSA-65"
SIG_CONTEXT = b"qsemail-v1"
KEK_INFO = b"qsemail-v1/kek"
MAX_ATTACHMENT_BYTES = 9 * 1024 * 1024  # total per message; encoding overhead (~2.4x) keeps it under 25 MB mail limits

_ADDR_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


class QSEError(Exception):
    """Base error for the client."""


class DecryptionError(QSEError):
    """Message could not be decrypted (wrong key, tampering, not a recipient)."""


def normalize_address(address: str) -> str:
    addr = address.strip().lower()
    if not _ADDR_RE.match(addr):
        raise QSEError(f"invalid e-mail address: {address!r}")
    return addr


def b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"), validate=True)


def canonical(obj) -> bytes:
    """Deterministic JSON encoding used for signing and AEAD associated data."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _x_pub(sk: X25519PrivateKey) -> bytes:
    return sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def _ed_pub(sk: Ed25519PrivateKey) -> bytes:
    return sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def _priv_raw(sk) -> bytes:
    return sk.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )


# --------------------------------------------------------------------------- keys


@dataclass(frozen=True)
class PublicBundle:
    """Everything a correspondent needs to write to / verify a user."""

    address: str
    x25519: bytes
    ed25519: bytes
    mlkem768: bytes
    mldsa65: bytes

    def validate(self) -> "PublicBundle":
        if len(self.x25519) != 32 or len(self.ed25519) != 32:
            raise QSEError("bad classical public key length")
        if len(self.mlkem768) != MLKEM_PK_LEN or len(self.mldsa65) != MLDSA_PK_LEN:
            raise QSEError("bad post-quantum public key length")
        normalize_address(self.address)
        return self

    def to_dict(self) -> dict:
        return {
            "format": "qsemail-public-bundle",
            "v": VERSION,
            "suite": SUITE,
            "address": self.address,
            "x25519": b64e(self.x25519),
            "ed25519": b64e(self.ed25519),
            "mlkem768": b64e(self.mlkem768),
            "mldsa65": b64e(self.mldsa65),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PublicBundle":
        try:
            if d.get("format") != "qsemail-public-bundle" or d.get("v") != VERSION:
                raise QSEError("not a qsemail public key bundle")
            return cls(
                address=normalize_address(d["address"]),
                x25519=b64d(d["x25519"]),
                ed25519=b64d(d["ed25519"]),
                mlkem768=b64d(d["mlkem768"]),
                mldsa65=b64d(d["mldsa65"]),
            ).validate()
        except QSEError:
            raise
        except Exception as exc:  # malformed input
            raise QSEError(f"malformed public key bundle: {exc}") from exc

    def fingerprint(self) -> str:
        """SHA3-256 over address + all four public keys (hex, 64 chars)."""
        h = hashlib.sha3_256()
        for part in (self.address.encode(), self.x25519, self.ed25519, self.mlkem768, self.mldsa65):
            h.update(len(part).to_bytes(4, "big"))
            h.update(part)
        return h.hexdigest()

    def short_fingerprint(self) -> str:
        """Human-friendly form for reading aloud / comparing out-of-band."""
        fp = self.fingerprint().upper()[:32]
        return "-".join(fp[i : i + 4] for i in range(0, 32, 4))


@dataclass(frozen=True)
class Identity:
    public: PublicBundle
    x25519_sk: bytes
    ed25519_sk: bytes
    mlkem_sk: bytes
    mldsa_sk: bytes


def generate_identity(address: str) -> Identity:
    address = normalize_address(address)
    x = X25519PrivateKey.generate()
    e = Ed25519PrivateKey.generate()
    kem_pk, kem_sk = kem_keygen()
    dsa_pk, dsa_sk = dsa_keygen()
    pub = PublicBundle(address, _x_pub(x), _ed_pub(e), bytes(kem_pk), bytes(dsa_pk)).validate()
    return Identity(pub, _priv_raw(x), _priv_raw(e), bytes(kem_sk), bytes(dsa_sk))


# ------------------------------------------------------------------ envelope helpers


def _derive_kek(ss_x: bytes, ss_k: bytes, eph_pub: bytes, kem_ct: bytes, r_x: bytes, r_k: bytes) -> bytes:
    """Hybrid combiner: both shared secrets feed HKDF, bound to every public value."""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=KEK_INFO + eph_pub + kem_ct + r_x + r_k,
    ).derive(ss_x + ss_k)


def _wrap_key(cek: bytes, recipient: PublicBundle, aad: bytes) -> dict:
    eph = X25519PrivateKey.generate()
    eph_pub = _x_pub(eph)
    ss_x = eph.exchange(X25519PublicKey.from_public_bytes(recipient.x25519))
    kem_ct, ss_k = kem_encaps(recipient.mlkem768)
    kek = _derive_kek(ss_x, ss_k, eph_pub, kem_ct, recipient.x25519, recipient.mlkem768)
    nonce = os.urandom(12)
    fp = recipient.fingerprint()
    wrapped = AESGCM(kek).encrypt(nonce, cek, aad + fp.encode())
    return {
        "fp": fp,
        "eph_x25519": b64e(eph_pub),
        "mlkem_ct": b64e(kem_ct),
        "nonce": b64e(nonce),
        "wrapped_cek": b64e(wrapped),
    }


def _sign(sender: Identity, signed_bytes: bytes) -> dict:
    ed = Ed25519PrivateKey.from_private_bytes(sender.ed25519_sk).sign(SIG_CONTEXT + b"\x00" + signed_bytes)
    pq = dsa_sign(sender.mldsa_sk, signed_bytes, context=SIG_CONTEXT)
    return {"ed25519": b64e(ed), "mldsa65": b64e(bytes(pq))}


# ------------------------------------------------------------------- public API


@dataclass
class DecryptedMessage:
    message_id: str
    sender: str
    to: list
    sent_at: str
    subject: str
    body: str
    attachments: list  # list of (filename, bytes)
    status: str  # valid | unknown-sender | sender-key-mismatch | invalid-signature | recipient-mismatch
    detail: str

    @property
    def verified(self) -> bool:
        return self.status == "valid"


def encrypt_message(
    sender: Identity,
    recipients: Sequence[PublicBundle],
    subject: str,
    body: str,
    attachments: Sequence[Tuple[str, bytes]] = (),
    sent_at: Optional[str] = None,
) -> dict:
    """Return a JSON-serialisable envelope that only `recipients` can open."""
    unique = {r.fingerprint(): r for r in recipients}
    if not unique:
        raise QSEError("at least one recipient is required")
    recips = list(unique.values())

    if sum(len(d) for _, d in attachments) > MAX_ATTACHMENT_BYTES:
        raise QSEError(f"attachments exceed the {MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB per-message limit")
    att = [{"name": name, "data": b64e(data)} for name, data in attachments]

    message_id = os.urandom(16).hex()
    signed = {
        "v": VERSION,
        "message_id": message_id,
        "from": sender.public.address,
        "to": sorted(r.address for r in recips),
        "sent_at": sent_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "subject": subject,
        "body": body,
        "attachments": att,
    }
    sigs = _sign(sender, canonical(signed))
    plaintext = canonical({"signed": signed, "sigs": sigs})

    header = {
        "v": VERSION,
        "suite": SUITE,
        "message_id": message_id,
        "sender_fp": sender.public.fingerprint(),
        "recipient_fps": sorted(unique.keys()),
    }
    aad = canonical(header)
    cek = os.urandom(32)
    body_nonce = os.urandom(12)
    ciphertext = AESGCM(cek).encrypt(body_nonce, plaintext, aad)

    return {
        **header,
        "recipients": [_wrap_key(cek, r, aad) for r in recips],
        "nonce": b64e(body_nonce),
        "ciphertext": b64e(ciphertext),
    }


def decrypt_message(
    me: Identity,
    envelope: dict,
    lookup_contact: Callable[[str], Optional[PublicBundle]],
) -> DecryptedMessage:
    """Decrypt and verify an envelope.

    Raises DecryptionError if the message cannot be opened. If it opens but the
    signature checks fail, the message is returned with a non-"valid" status so the
    caller can warn the user loudly.
    """
    try:
        if envelope.get("v") != VERSION or envelope.get("suite") != SUITE:
            raise DecryptionError("unsupported message version or cipher suite")
        header = {k: envelope[k] for k in ("v", "suite", "message_id", "sender_fp", "recipient_fps")}
        aad = canonical(header)
        my_fp = me.public.fingerprint()
        entry = next((e for e in envelope["recipients"] if e["fp"] == my_fp), None)
        if entry is None:
            raise DecryptionError("this message was not encrypted for you")
        eph_pub = b64d(entry["eph_x25519"])
        kem_ct = b64d(entry["mlkem_ct"])
        ss_x = X25519PrivateKey.from_private_bytes(me.x25519_sk).exchange(X25519PublicKey.from_public_bytes(eph_pub))
        ss_k = kem_decaps(me.mlkem_sk, kem_ct)
        kek = _derive_kek(ss_x, bytes(ss_k), eph_pub, kem_ct, me.public.x25519, me.public.mlkem768)
        cek = AESGCM(kek).decrypt(b64d(entry["nonce"]), b64d(entry["wrapped_cek"]), aad + my_fp.encode())
        plaintext = AESGCM(cek).decrypt(b64d(envelope["nonce"]), b64d(envelope["ciphertext"]), aad)
        inner = json.loads(plaintext.decode("utf-8"))
        signed, sigs = inner["signed"], inner["sigs"]
        attachments = [(a["name"], b64d(a["data"])) for a in signed["attachments"]]
        msg = DecryptedMessage(
            message_id=signed["message_id"],
            sender=signed["from"],
            to=list(signed["to"]),
            sent_at=signed["sent_at"],
            subject=signed["subject"],
            body=signed["body"],
            attachments=attachments,
            status="invalid-signature",
            detail="",
        )
    except DecryptionError:
        raise
    except Exception as exc:  # InvalidTag, KeyError, ValueError, ... -> no detail leaked
        raise DecryptionError("message could not be decrypted (corrupted, tampered, or wrong key)") from exc

    msg.status, msg.detail = _verify(me, envelope, signed, sigs, lookup_contact)
    return msg


def _verify(me: Identity, envelope: dict, signed: dict, sigs: dict, lookup) -> Tuple[str, str]:
    sender = lookup(signed["from"])
    if sender is None:
        return "unknown-sender", f"no stored public key for {signed['from']}; signature NOT checked"
    if sender.fingerprint() != envelope["sender_fp"]:
        return "sender-key-mismatch", "message was signed by a different key than the one you have stored"
    if signed["message_id"] != envelope["message_id"]:
        return "invalid-signature", "message id mismatch between envelope and signed content"
    sb = canonical(signed)
    try:
        Ed25519PublicKey.from_public_bytes(sender.ed25519).verify(
            b64d(sigs["ed25519"]), SIG_CONTEXT + b"\x00" + sb
        )
        dsa_verify(sender.mldsa65, sb, b64d(sigs["mldsa65"]), context=SIG_CONTEXT)
    except Exception:
        return "invalid-signature", "signature verification FAILED - message may be forged or altered"
    if me.public.address not in signed["to"]:
        return (
            "recipient-mismatch",
            "valid signature, but this message was originally addressed to someone else (possible re-send)",
        )
    return "valid", "Ed25519 and ML-DSA-65 signatures both verified"
