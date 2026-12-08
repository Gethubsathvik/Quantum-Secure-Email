# API Documentation 📡

## Quantum Secure Email - Internal APIs, CLI & Web Endpoints

---

## 1. Overview 📋

QSE is a **local-first application** with no external REST API. It exposes three interfaces:

| Interface | Type | Audience |
|-----------|------|----------|
| **Python API** | Library (`import qsemail`) | Developers, integrations, tests |
| **CLI** | Command-line (`qse` / `python -m qsemail`) | Users, automation, scripts |
| **Web UI** | HTTP (Flask, 127.0.0.1:8765) | Interactive users (browser) |

> **No public HTTP API** - The web server binds to localhost only and has no token-based auth. It uses session cookies for browser UI only.

---

## 2. Python API (Library) 🐍

### 2.1 Core Classes 📦

#### `qsemail.crypto.Identity` 🆔
```python
@dataclass(frozen=True)
class Identity:
    public: PublicBundle
    x25519_sk: bytes      # 32 bytes
    ed25519_sk: bytes     # 32 bytes
    mlkem_sk: bytes       # 2400 bytes
    mldsa_sk: bytes       # 4032 bytes
```

#### `qsemail.crypto.PublicBundle` 📦
```python
@dataclass(frozen=True)
class PublicBundle:
    address: str
    x25519: bytes         # 32 bytes
    ed25519: bytes        # 32 bytes
    mlkem768: bytes       # 1184 bytes
    mldsa65: bytes        # 1952 bytes

    def validate(self) -> "PublicBundle"
    def to_dict(self) -> dict
    @classmethod
    def from_dict(cls, d: dict) -> "PublicBundle"
    def fingerprint(self) -> str          # 64-char hex
    def short_fingerprint(self) -> str    # "ABCD-EFGH-..."
```

#### `qsemail.crypto.DecryptedMessage` 📨
```python
@dataclass
class DecryptedMessage:
    message_id: str
    sender: str
    to: list[str]
    sent_at: str              # ISO8601 UTC
    subject: str
    body: str
    attachments: list[tuple[str, bytes]]  # (filename, data)
    status: str               # "valid" | "unknown-sender" | "sender-key-mismatch" | "invalid-signature" | "recipient-mismatch"
    detail: str               # Human-readable explanation

    @property
    def verified(self) -> bool:  # True if status == "valid"
```

### 2.2 Crypto Functions (`qsemail.crypto`) 🔐

#### `generate_identity(address: str) -> Identity` 🆕
Generate new hybrid identity for an email address.

```python
from qsemail.crypto import generate_identity

identity = generate_identity("alice@example.com")
print(identity.public.short_fingerprint())  # "ABCD-EFGH-..."
```

#### `encrypt_message(sender, recipients, subject, body, attachments=(), sent_at=None) -> dict` 🔒
Create encrypted envelope for recipients.

```python
from qsemail.crypto import encrypt_message, Identity, PublicBundle

envelope = encrypt_message(
    sender=my_identity,
    recipients=[alice_bundle, bob_bundle],  # List of PublicBundle
    subject="Hello",
    body="Message text",
    attachments=[("file.pdf", pdf_bytes)],
)
# envelope is JSON-serializable dict
```

**Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `sender` | `Identity` | Yes | Sender's full identity (with private keys) |
| `recipients` | `Sequence[PublicBundle]` | Yes | At least one recipient |
| `subject` | `str` | Yes | Message subject (encrypted) |
| `body` | `str` | Yes | Plain text body |
| `attachments` | `Sequence[Tuple[str, bytes]]` | No | Up to 9 MB total |
| `sent_at` | `str` | No | ISO8601 timestamp (default: now) |

**Returns:** Envelope dict (see [Envelope Format](#envelope-format))

**Raises:** `QSEError` if no recipients, attachments too large

#### `decrypt_message(me, envelope, lookup_contact) -> DecryptedMessage` 🔓
Decrypt and verify an envelope.

```python
from qsemail.crypto import decrypt_message, DecryptionError

def lookup_contact(address: str) -> Optional[PublicBundle]:
    return my_contacts.get(address)

try:
    msg = decrypt_message(my_identity, envelope, lookup_contact)
    print(f"From: {msg.sender}, Status: {msg.status}")
except DecryptionError as e:
    print(f"Cannot decrypt: {e}")
```

**Parameters:**
| Parameter | Type | Description |
|-----------|------|-------------|
| `me` | `Identity` | Recipient's identity (private keys) |
| `envelope` | `dict` | Envelope from `extract_envelope()` |
| `lookup_contact` | `Callable[[str], Optional[PublicBundle]]` | Function to fetch sender's public bundle |

**Returns:** `DecryptedMessage` with status indicating verification result

**Raises:** `DecryptionError` if not a recipient, corrupted, wrong key

---

### 2.3 Keystore (`qsemail.keystore`) 🗝️

#### `Account(home: Path, address: str)` 👤
Manage one email account's keys and contacts.

```python
from qsemail.keystore import Account
from pathlib import Path

account = Account(Path.home() / ".qsemail", "alice@example.com")
```

**Methods:**
| Method | Description |
|--------|-------------|
| `exists() -> bool` | Check if account exists |
| `create(password: str, scrypt_n=32768) -> Identity` | Create new account, generate keys |
| `load(password: str) -> Identity` | Decrypt and load private keys |
| `public_bundle() -> PublicBundle` | Load public bundle (no password) |
| `seal_secret(password, name, secret, scrypt_n=32768)` | Encrypt secret (e.g., mail password) |
| `open_secret(password, name) -> Optional[str]` | Decrypt secret |
| `add_contact(bundle, force=False) -> str` | Add/replace contact ("added"\|"unchanged"\|"replaced") |
| `get_contact(address) -> Optional[PublicBundle]` | Get stored contact |
| `list_contacts() -> List[PublicBundle]` | All trusted contacts |
| `list_accounts(home) -> List[str]` | All account addresses in home |

**Exceptions:**
- `KeystoreError` - General errors (wrong password, corrupt file)
- `KeyChangedError` - Contact key fingerprint changed (subclass of `KeystoreError`)

---

### 2.4 Key Exchange (`qsemail.keyexchange`) 🔄

#### `build_key_offer_eml(bundle: PublicBundle, to_address: str) -> bytes`
Create RFC 5322 email with public key attachment.

```python
from qsemail.keyexchange import build_key_offer_eml

eml = build_key_offer_eml(my_bundle, "bob@example.com")
# Send via SMTP transport
```

#### `parse_key_offer(eml: bytes) -> Tuple[PublicBundle, str]`
Extract public bundle from key offer email.

```python
from qsemail.keyexchange import parse_key_offer

bundle, claimed_sender = parse_key_offer(eml_bytes)
# Verify claimed_sender matches bundle.address before accepting
```

---

### 2.5 Transport (`qsemail.transport`) 📮

#### `Transport` (Abstract Base Class) 🔌
```python
class Transport:
    def send(self, eml: bytes, sender: str, recipients: Sequence[str]) -> None
    def list_ids(self) -> List[str]
    def fetch(self, msg_id: str) -> bytes
    def fetch_many(self, ids: Sequence[str]) -> Dict[str, Union[bytes, Exception]]
```

#### `LocalTransport(root: Path, owner: str)` 🧪
File-based transport for testing.

```python
from qsemail.transport import LocalTransport
from pathlib import Path

transport = LocalTransport(Path.home() / ".qsemail" / "localmail", "alice@example.com")
```

#### `MailConfig` - SMTP/IMAP Configuration 📧
```python
from qsemail.transport import MailConfig

config = MailConfig(
    smtp_host="smtp.gmail.com", smtp_port=587, smtp_security="starttls",
    imap_host="imap.gmail.com", imap_port=993, imap_security="ssl",
    username="alice@gmail.com"
)
config.save(path)  # Write to transport.json
config = MailConfig.load(path)  # Read from transport.json

# From provider preset
config = MailConfig.from_provider("gmail", "alice@gmail.com")
```

#### `SmtpImapTransport(config, password, cache_dir=None)` 📤📥
Real email transport.

```python
from qsemail.transport import SmtpImapTransport, MailConfig

config = MailConfig.load(account.transport_path)
transport = SmtpImapTransport(config, mail_password, cache_dir=account.dir / "cache")

# Test connection
ok, msg = transport.check()  # Returns (True, "Connected...") or (False, "Error...")
```

---

### 2.6 Client (`qsemail.client`) 📦

#### `QSEClient(account, identity, transport)` 🤝
High-level email operations.

```python
from qsemail.client import QSEClient
from qsemail.keystore import Account
from qsemail.transport import SmtpImapTransport, MailConfig

account = Account(home, "alice@example.com")
identity = account.load(password)
config = MailConfig.load(account.transport_path)
transport = SmtpImapTransport(config, mail_password, cache_dir=account.dir / "cache")
client = QSEClient(account, identity, transport)
```

**Methods:**

| Method | Description |
|--------|-------------|
| `send(to, subject, body, attachments=(), include_self=True) -> str` | Send encrypted message, returns message_id |
| `send_key_offer(to: str)` | Email public key to address |
| `inbox(limit=None) -> List[InboxEntry]` | Fetch & decrypt inbox (newest last) |
| `read(msg_id: str) -> DecryptedMessage` | Decrypt single message |
| `get_key_offer(msg_id: str) -> Tuple[PublicBundle, str]` | Parse key offer from message |
| `save_attachments(msg, directory) -> List[Path]` | Save attachments to disk |

#### `InboxEntry` 📬
```python
@dataclass
class InboxEntry:
    msg_id: str
    kind: str              # "message" | "key" | "other"
    header_from: str = ""
    header_date: str = ""
    message: Optional[DecryptedMessage] = None
    offer: Optional[PublicBundle] = None
    error: str = ""
```

---

### 2.7 Exceptions ⚠️

```python
from qsemail.crypto import QSEError, DecryptionError
from qsemail.keystore import KeystoreError, KeyChangedError

# Base exception
class QSEError(Exception): pass

# Crypto
class DecryptionError(QSEError): pass  # Cannot decrypt message

# Keystore
class KeystoreError(QSEError): pass    # Wrong password, corrupt file
class KeyChangedError(KeystoreError): pass  # Contact key fingerprint changed
```

---

## 3. CLI Reference 💻

### 3.1 Global Options ⚙️
```bash
qse [GLOBAL_OPTIONS] <COMMAND> [ARGS...]

GLOBAL_OPTIONS:
  --home PATH          Data directory (default: ~/.qsemail or $QSE_HOME)
  -a, --account ADDR   Account address (default: only account)
  --transport MODE     auto|local|mail (default: auto)
```

### 3.2 Commands 📋

#### `qse init ADDRESS` 🆕
Create new account and generate keys.
```bash
qse init alice@example.com
# Prompts for password (min 8 chars) with confirmation
# Output: address, fingerprint, key location
```

#### `qse whoami` 👤
Show current account address and fingerprint.
```bash
qse whoami
# Output: address, fingerprint, cipher suite
```

#### `qse export-pub [-o FILE]` 📤
Export public key bundle to file or stdout.
```bash
qse export-pub -o alice.pub.json
# File contains identity.pub.json
```

#### `qse import-pub FILE [--yes] [--force]` 📥
Import contact from public key file.
```bash
qse import-pub bob.pub.json
# Prompts for fingerprint verification unless --yes
# Use --force to replace changed key
```

#### `qse contacts` 👥
List all trusted contacts.
```bash
qse contacts
# Output: address + short_fingerprint (aligned)
```

#### `qse send --to ADDR... --subject SUBJ [--body TEXT] [--body-file FILE] [--attach FILE...] [--no-self]` 📤
Encrypt and send message.
```bash
qse send --to bob@example.com --subject "Hello" --body "Hi Bob"
qse send --to bob@example.com,carol@example.com --subject "Meeting" --body-file msg.txt --attach agenda.pdf
```

#### `qse inbox` 📥
List and decrypt inbox messages.
```bash
qse inbox
# Output: msg_id + [STATUS] sender: subject
# Key requests shown as [KEY REQUEST]
```

#### `qse read ID [--save-attachments DIR]` 📨
Read single message by ID.
```bash
qse read 12345-67890
qse read 12345-67890 --save-attachments ~/Downloads
```

#### `qse configure-mail [OPTIONS]` 📮
Set up SMTP/IMAP for real email.
```bash
qse configure-mail \
  --smtp-host smtp.gmail.com --smtp-port 587 --smtp-security starttls \
  --imap-host imap.gmail.com --imap-port 993 --imap-security ssl \
  --username alice@gmail.com
```

#### `qse web [--port PORT]` 🌐
Start web interface.
```bash
qse web --port 8765
# Opens http://127.0.0.1:8765
```

### 3.3 Environment Variables 🔧
```bash
export QSE_HOME=~/.qsemail          # Data directory
export QSE_ACCOUNT=alice@example.com # Default account
export QSE_PASSWORD=secret           # Account password (automation)
export QSE_MAIL_PASSWORD=apppass     # Mail password (automation)
```

---

## 4. Web UI Endpoints (Flask) 🌐

**Base URL:** `http://127.0.0.1:8765` (configurable port)

### 4.1 Authentication 🔐
- Session cookie: `qse_sid` (HttpOnly, SameSite=Strict, path=/)
- CSRF token: Hidden field `csrf` in all POST forms
- All endpoints except `/login`, `/setup`, `/static` require unlocked session
- Idle timeout: 15 minutes (configurable)

### 4.2 Routes 🛣️

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | `/` | Redirect to inbox or login/setup | Optional |
| GET/POST | `/setup` | First-time account creation | Public |
| GET/POST | `/login` | Unlock existing account | Public |
| POST | `/logout` | Lock session, clear keys | Required |
| GET | `/inbox` | List messages (newest first) | Required |
| GET | `/message/<msg_id>` | View decrypted message | Required |
| GET | `/message/<msg_id>/attachment/<n>` | Download attachment | Required |
| GET/POST | `/compose` | Write & send encrypted message | Required |
| GET | `/contacts` | Manage contacts & key offers | Required |
| POST | `/contacts/send-key` | Email your public key | Required |
| POST | `/contacts/accept` | Accept incoming key offer | Required |
| POST | `/contacts/import` | Import key from JSON/file | Required |
| GET | `/key.json` | Download your public key | Required |
| GET/POST | `/settings` | Configure mail, test connection | Required |

### 4.3 Request/Response Examples 📝

#### `POST /setup` - Create Account
```http
POST /setup HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: qse_sid=...

csrf=<token>&address=alice%40example.com&password=secret123&password2=secret123&provider=gmail&smtp_host=&smtp_port=587&smtp_security=starttls&imap_host=&imap_port=993&imap_security=ssl&username=alice%40gmail.com&mailpw=app-password-here
```
**Response:** 302 Redirect → `/contacts` (with session cookie set)

#### `POST /login` - Unlock Account
```http
POST /login HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: qse_sid=...

csrf=<token>&address=alice%40example.com&password=secret123
```
**Response:** 302 Redirect → `/inbox` (session unlocked)

#### `GET /inbox` - List Messages
```http
GET /inbox?refresh=1 HTTP/1.1
Cookie: qse_sid=...
```
**Response:** HTML page with message list (rendered via `inbox.html` template)

#### `POST /compose` - Send Message
```http
POST /compose HTTP/1.1
Content-Type: multipart/form-data
Cookie: qse_sid=...

csrf=<token>&to=alice%40example.com&subject=Hello&body=Hi+there&files=@document.pdf
```
**Response:** 302 Redirect → `/inbox?refresh=1` with flash message

#### `POST /contacts/send-key` - Email Public Key
```http
POST /contacts/send-key HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: qse_sid=...

csrf=<token>&to=bob%40example.com
```
**Response:** 302 Redirect → `/contacts` with flash "Your public key was e-mailed..."

#### `POST /contacts/accept` - Accept Key Offer
```http
POST /contacts/accept HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: qse_sid=...

csrf=<token>&msg_id=12345-67890&verified=yes&force=no&reply=yes
```
**Response:** 302 Redirect → `/contacts` with flash

#### `POST /contacts/import` - Import Key
```http
POST /contacts/import HTTP/1.1
Content-Type: multipart/form-data
Cookie: qse_sid=...

csrf=<token>&verified=yes&force=no&file=@contact.json
# OR: &bundle={"format":"qsemail-public-bundle",...}
```
**Response:** 302 Redirect → `/contacts`

#### `GET /key.json` - Download Public Key
```http
GET /key.json HTTP/1.1
Cookie: qse_sid=...
```
**Response:** `application/json` with `Content-Disposition: attachment; filename="alice@example.com.qsk.json"`

#### `POST /settings` - Save Mail Config
```http
POST /settings HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: qse_sid=...

csrf=<token>&action=save&smtp_host=smtp.gmail.com&smtp_port=587&smtp_security=starttls&imap_host=imap.gmail.com&imap_port=993&imap_security=ssl&username=alice%40gmail.com&mailpw=new-app-password&account_password=secret123
```
**Response:** 302 Redirect → `/settings` with flash

#### `POST /settings` - Test Connection
```http
POST /settings HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: qse_sid=...

csrf=<token>&action=test
```
**Response:** 302 Redirect → `/settings` with flash (success/error)

---

## 5. Envelope Format (Wire Protocol) 📦

### 5.1 Envelope JSON Structure 📋
```json
{
  "v": 1,
  "suite": "X25519+ML-KEM-768/HKDF-SHA256/AES-256-GCM/Ed25519+ML-DSA-65",
  "message_id": "a1b2c3d4e5f6...",
  "sender_fp": "64-char-sha3-256-hex",
  "recipient_fps": ["fp1", "fp2", ...],
  "recipients": [
    {
      "fp": "recipient-fingerprint",
      "eph_x25519": "base64-32-bytes",
      "mlkem_ct": "base64-1088-bytes",
      "nonce": "base64-12-bytes",
      "wrapped_cek": "base64-44-bytes"
    }
  ],
  "nonce": "base64-12-bytes",
  "ciphertext": "base64-variable"
}
```

### 5.2 Decrypted Payload (Inside Ciphertext) 🔓
```json
{
  "signed": {
    "v": 1,
    "message_id": "a1b2c3d4e5f6...",
    "from": "sender@example.com",
    "to": ["rcpt1@example.com", "rcpt2@example.com"],
    "sent_at": "2024-01-15T14:30:22+00:00",
    "subject": "Hello",
    "body": "Message text",
    "attachments": [
      {"name": "file.pdf", "data": "base64-encoded-bytes"}
    ]
  },
  "sigs": {
    "ed25519": "base64-64-bytes",
    "mldsa65": "base64-3309-bytes"
  }
}
```

### 5.3 Email Wire Format (RFC 5322) 📧
```
From: sender@example.com
To: recipient@example.com
Subject: [QSE] Encrypted message
Date: Mon, 15 Jan 2024 14:30:22 +0000
Message-ID: <msgid@sender.example.com>
X-QS-Email: 1
Content-Type: multipart/mixed; boundary="==="

--===
Content-Type: text/plain; charset="utf-8"
Content-Transfer-Encoding: 7bit

This message is end-to-end encrypted with a hybrid post-quantum scheme
(X25519 + ML-KEM-768, AES-256-GCM).
Open the attached message.qse with a Quantum Secure Email client.

--===
Content-Type: application/x-qsemail
Content-Transfer-Encoding: base64
Content-Disposition: attachment; filename="message.qse"

<base64-encoded-envelope-json>
--===--
```

### 5.4 Key Offer Email Format 🔑
```
From: sender@example.com
To: recipient@example.com
Subject: [QSE] Public key from sender@example.com
Date: ...
Message-ID: ...
X-QS-Email: key
Content-Type: multipart/mixed; boundary="==="

--===
Content-Type: text/plain; charset="utf-8"

sender@example.com wants to exchange keys for quantum-secure e-mail.

Fingerprint: ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456

Before you accept, confirm this fingerprint with the sender by phone or in person.
Do not trust it just because this e-mail arrived.

--===
Content-Type: application/x-qsemail-key
Content-Transfer-Encoding: base64
Content-Disposition: attachment; filename="publickey.qsk"

<base64-encoded-public-bundle-json>
--===--
```

---

## 6. Verification Status Codes ✅

| Status | Constant | Meaning | UI Badge |
|--------|----------|---------|----------|
| `valid` | ✅ Verified | Both signatures match stored sender key | Green "Verified" |
| `unknown-sender` | ⚠️ Unverified sender | Decrypted but no stored key for sender | Yellow "Unverified sender" |
| `sender-key-mismatch` | ❌ Key mismatch | Signed with different key than stored | Red "Key mismatch" |
| `invalid-signature` | ❌ Bad signature | Signature verification failed | Red "Bad signature" |
| `recipient-mismatch` | ⚠️ Addressed to someone else | Valid sig but not addressed to you | Red "Addressed to someone else" |

**Decision Logic (in `crypto.py:_verify`):**
```python
if sender_not_in_contacts:
    return "unknown-sender"
if sender_fingerprint != envelope.sender_fp:
    return "sender-key-mismatch"
if message_id_mismatch:
    return "invalid-signature"
if not ed25519_verify() or not mldsa65_verify():
    return "invalid-signature"
if my_address not in signed.to:
    return "recipient-mismatch"
return "valid"
```

---

## 7. Error Responses ⚠️

### 7.1 Web UI Errors (Flash Messages) 🌐
| Scenario | Flash Kind | Message |
|----------|------------|---------|
| Wrong password | `error` | "Wrong password." |
| 5 failed attempts | `error` | "Too many failed attempts. Wait a minute and try again." |
| CSRF failure | 400 page | "Bad request (expired form or wrong host)." |
| Host header invalid | 400 page | "Bad request (expired form or wrong host)." |
| Network error | `error` | "Could not fetch mail: {exception}" |
| Missing recipient key | `error` | "No public key yet for: {addresses}. Open Contacts..." |
| Key changed | `error` | "KEY CHANGED for {addr}! ... Tick 'replace' only if verified." |
| Invalid key file | `error` | "That is not a valid key file." |

### 7.2 CLI Errors (stderr) 💻
```bash
$ qse send --to bob@example.com --subject "Hi" --body "Test"
error: no public key for bob@example.com. Exchange keys first (refusing to send unencrypted).

$ qse read 12345-67890
error: message could not be decrypted (corrupted, tampered, or wrong key)
```

### 7.3 Python Exceptions 🐍
```python
try:
    msg = decrypt_message(me, envelope, lookup)
except DecryptionError as e:
    # e.args[0] = "message could not be decrypted..."
    # Not a recipient, wrong key, or tampered
except QSEError as e:
    # Other crypto errors
```

---

## 8. Rate Limits & Quotas 📊

| Resource | Limit | Enforcement |
|----------|-------|-------------|
| Attachment total | 9 MB | `encrypt_message()` raises `QSEError` |
| Login attempts | 5 → 60s lockout | In-memory per address |
| Session idle | 15 minutes | Auto-destroy session |
| Inbox fetch cache | 30 seconds | `REFRESH_AFTER` constant |
| Max upload (web) | 20 MB | Flask `MAX_CONTENT_LENGTH` |

---

## 9. Version Compatibility 🔢

| Component | Version | Compatibility |
|-----------|---------|---------------|
| Envelope format | v1 | Current, frozen for M0 |
| Public bundle | v1 | Current, frozen for M0 |
| Keystore format | v1 | Current, frozen for M0 |
| Transport config | v1 | Current, frozen for M0 |

**Future versions** will include `v` field and migration logic.

---

## 10. Integration Examples 🔗

### 10.1 Python Script: Send Automated Report 📤
```python
#!/usr/bin/env python3
import os
from pathlib import Path
from qsemail.keystore import Account
from qsemail.client import QSEClient
from qsemail.transport import SmtpImapTransport, MailConfig

# Load from env (for automation)
home = Path(os.environ.get("QSE_HOME", Path.home() / ".qsemail"))
account = Account(home, os.environ["QSE_ACCOUNT"])
identity = account.load(os.environ["QSE_PASSWORD"])

config = MailConfig.load(account.transport_path)
transport = SmtpImapTransport(config, os.environ["QSE_MAIL_PASSWORD"], cache_dir=account.dir / "cache")

client = QSEClient(account, identity, transport)

# Send report
report = Path("daily_report.pdf").read_bytes()
msg_id = client.send(
    to=["boss@example.com"],
    subject="Daily Report",
    body="Please find attached the daily report.",
    attachments=[("daily_report.pdf", report)]
)
print(f"Sent: {msg_id}")
```

### 10.2 Python Script: Check Inbox 📥
```python
#!/usr/bin/env python3
from qsemail.keystore import Account
from qsemail.client import QSEClient
from qsemail.transport import LocalTransport
from pathlib import Path

home = Path.home() / ".qsemail"
account = Account(home, "alice@example.com")
identity = account.load("mypassword")

# Use local transport for testing
transport = LocalTransport(home / "localmail", "alice@example.com")
client = QSEClient(account, identity, transport)

for entry in client.inbox():
    if entry.kind == "message" and entry.message:
        m = entry.message
        print(f"[{m.status.upper()}] {m.sender}: {m.subject}")
        if m.verified:
            print(f"  Body: {m.body[:80]}...")
```

---

## 11. Testing API 🧪

### 11.1 Test Fixtures (pytest) 🧪
```python
# tests/conftest.py
import pytest
from qsemail.crypto import generate_identity
from qsemail.keystore import Account
from qsemail.transport import LocalTransport
from pathlib import Path

@pytest.fixture
def temp_home(tmp_path):
    return tmp_path / ".qsemail"

@pytest.fixture
def alice_identity(temp_home):
    account = Account(temp_home, "alice@test.com")
    return account.create("password123")

@pytest.fixture
def bob_identity(temp_home):
    account = Account(temp_home, "bob@test.com")
    return account.create("password123")

@pytest.fixture
def local_transport(temp_home, alice_identity):
    return LocalTransport(temp_home / "localmail", alice_identity.public.address)
```

### 11.2 Test Helpers 🛠️
```python
# In test files
def test_send_receive(alice_identity, bob_identity, local_transport):
    from qsemail.client import QSEClient
    from qsemail.keystore import Account
    
    alice_account = Account(temp_home, "alice@test.com")
    alice_account.add_contact(bob_identity.public)
    
    client = QSEClient(alice_account, alice_identity, local_transport)
    msg_id = client.send(["bob@test.com"], "Test", "Hello Bob")
    
    # Bob receives
    bob_account = Account(temp_home, "bob@test.com")
    bob_account.add_contact(alice_identity.public)
    bob_client = QSEClient(bob_account, bob_identity, local_transport)
    
    entries = bob_client.inbox()
    assert len(entries) == 1
    assert entries[0].message.verified
```

---

## 12. OpenAPI / Swagger (Not Applicable) 📄

QSE does not expose a REST API. The web interface is server-rendered HTML with form submissions. For programmatic access, use the **Python API** or **CLI**.