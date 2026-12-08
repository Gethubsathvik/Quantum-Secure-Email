"""Password-protected key storage and a trust-on-first-use contact book.

Layout under <home>/accounts/<address>/ :

    identity.pub.json   public key bundle (safe to share)
    identity.key        private keys, encrypted with scrypt + AES-256-GCM, mode 0600
    contacts/<addr>.json  pinned public bundles of correspondents
    sent/               (reserved)
    transport.json      optional SMTP/IMAP settings (no passwords stored)
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .crypto import (
    Identity,
    PublicBundle,
    QSEError,
    b64d,
    b64e,
    generate_identity,
    normalize_address,
)

DEFAULT_SCRYPT_N = 2**15
_KEYFILE_AAD = b"qsemail-keystore-v1"


class KeystoreError(QSEError):
    pass


class KeyChangedError(QSEError):
    """A contact's stored key differs from the one being imported."""


def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o600)


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(password.encode("utf-8"))


class Account:
    def __init__(self, home: Path, address: str):
        self.home = Path(home)
        self.address = normalize_address(address)
        self.dir = self.home / "accounts" / self.address

    # paths
    @property
    def pub_path(self) -> Path:
        return self.dir / "identity.pub.json"

    @property
    def key_path(self) -> Path:
        return self.dir / "identity.key"

    @property
    def contacts_dir(self) -> Path:
        return self.dir / "contacts"

    @property
    def transport_path(self) -> Path:
        return self.dir / "transport.json"

    def exists(self) -> bool:
        return self.key_path.exists() and self.pub_path.exists()

    # lifecycle
    def create(self, password: str, scrypt_n: int = DEFAULT_SCRYPT_N) -> Identity:
        if self.exists():
            raise KeystoreError(f"account {self.address} already exists")
        if len(password) < 8:
            raise KeystoreError("password must be at least 8 characters")
        ident = generate_identity(self.address)
        self.dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dir, 0o700)
        self.contacts_dir.mkdir(exist_ok=True)

        secrets_blob = json.dumps(
            {
                "x25519": b64e(ident.x25519_sk),
                "ed25519": b64e(ident.ed25519_sk),
                "mlkem768": b64e(ident.mlkem_sk),
                "mldsa65": b64e(ident.mldsa_sk),
            }
        ).encode()
        salt, nonce = os.urandom(16), os.urandom(12)
        r, p = 8, 1
        key = _derive(password, salt, scrypt_n, r, p)
        ct = AESGCM(key).encrypt(nonce, secrets_blob, _KEYFILE_AAD + self.address.encode())
        keyfile = {
            "format": "qsemail-keystore",
            "v": 1,
            "kdf": {"name": "scrypt", "n": scrypt_n, "r": r, "p": p, "salt": b64e(salt)},
            "cipher": "AES-256-GCM",
            "nonce": b64e(nonce),
            "ciphertext": b64e(ct),
        }
        _write_private(self.key_path, json.dumps(keyfile, indent=2).encode())
        self.pub_path.write_text(json.dumps(ident.public.to_dict(), indent=2))
        return ident

    def load(self, password: str) -> Identity:
        if not self.exists():
            raise KeystoreError(f"no account {self.address} (run `init` first)")
        try:
            kf = json.loads(self.key_path.read_text())
            kdf = kf["kdf"]
            key = _derive(password, b64d(kdf["salt"]), kdf["n"], kdf["r"], kdf["p"])
            blob = AESGCM(key).decrypt(
                b64d(kf["nonce"]), b64d(kf["ciphertext"]), _KEYFILE_AAD + self.address.encode()
            )
            s = json.loads(blob)
            public = PublicBundle.from_dict(json.loads(self.pub_path.read_text()))
            if public.address != self.address:
                raise KeystoreError("public key file does not match account address")
            return Identity(public, b64d(s["x25519"]), b64d(s["ed25519"]), b64d(s["mlkem768"]), b64d(s["mldsa65"]))
        except InvalidTag as exc:
            raise KeystoreError("wrong password or corrupted key file") from exc
        except KeystoreError:
            raise
        except Exception as exc:
            raise KeystoreError(f"could not read key file: {exc}") from exc

    def public_bundle(self) -> PublicBundle:
        return PublicBundle.from_dict(json.loads(self.pub_path.read_text()))

    # small named secrets (e.g. the mail-provider app password), sealed under the account password
    def seal_secret(self, password: str, name: str, secret: str, scrypt_n: int = DEFAULT_SCRYPT_N) -> None:
        self.load(password)  # proves the password is right before anything is written
        salt, nonce = os.urandom(16), os.urandom(12)
        key = _derive(password, salt, scrypt_n, 8, 1)
        ct = AESGCM(key).encrypt(nonce, secret.encode("utf-8"), self._secret_aad(name))
        blob = {
            "kdf": {"name": "scrypt", "n": scrypt_n, "r": 8, "p": 1, "salt": b64e(salt)},
            "nonce": b64e(nonce),
            "ciphertext": b64e(ct),
        }
        _write_private(self.dir / f"{name}.enc", json.dumps(blob).encode())

    def open_secret(self, password: str, name: str) -> Optional[str]:
        path = self.dir / f"{name}.enc"
        if not path.exists():
            return None
        try:
            blob = json.loads(path.read_text())
            k = blob["kdf"]
            key = _derive(password, b64d(k["salt"]), k["n"], k["r"], k["p"])
            return AESGCM(key).decrypt(b64d(blob["nonce"]), b64d(blob["ciphertext"]), self._secret_aad(name)).decode("utf-8")
        except InvalidTag as exc:
            raise KeystoreError("wrong password or corrupted secret file") from exc

    def _secret_aad(self, name: str) -> bytes:
        return b"qsemail-secret-v1/" + name.encode() + b"/" + self.address.encode()

    # contacts (trust on first use, pinned by fingerprint)
    def _contact_path(self, address: str) -> Path:
        return self.contacts_dir / f"{normalize_address(address)}.json"

    def add_contact(self, bundle: PublicBundle, force: bool = False) -> str:
        bundle.validate()
        self.contacts_dir.mkdir(parents=True, exist_ok=True)
        path = self._contact_path(bundle.address)
        status = "added"
        if path.exists():
            old = PublicBundle.from_dict(json.loads(path.read_text())["bundle"])
            if old.fingerprint() == bundle.fingerprint():
                return "unchanged"
            if not force:
                raise KeyChangedError(
                    f"KEY CHANGED for {bundle.address}!\n"
                    f"  stored : {old.short_fingerprint()}\n"
                    f"  offered: {bundle.short_fingerprint()}\n"
                    "Verify with the contact over another channel; re-run with --force to replace."
                )
            status = "replaced"
        record = {
            "bundle": bundle.to_dict(),
            "fingerprint": bundle.fingerprint(),
            "added_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        path.write_text(json.dumps(record, indent=2))
        return status

    def get_contact(self, address: str) -> Optional[PublicBundle]:
        try:
            path = self._contact_path(address)
        except QSEError:
            return None
        if not path.exists():
            return None
        return PublicBundle.from_dict(json.loads(path.read_text())["bundle"])

    def list_contacts(self) -> List[PublicBundle]:
        if not self.contacts_dir.exists():
            return []
        return [
            PublicBundle.from_dict(json.loads(p.read_text())["bundle"])
            for p in sorted(self.contacts_dir.glob("*.json"))
        ]


def list_accounts(home: Path) -> List[str]:
    d = Path(home) / "accounts"
    return sorted(p.name for p in d.iterdir() if p.is_dir()) if d.exists() else []
