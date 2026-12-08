# System Architecture 🏗️

## Quantum Secure Email - Technical Architecture Document

---

## 1. High-Level Architecture 🏗️

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           USER'S COMPUTER                                    │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     QSE Application Process                          │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │   │
│  │  │   CLI    │  │   Web    │  │  Core    │  │ Transport│            │   │
│  │  │ Interface│  │  Server  │  │ Library  │  │  Layer   │            │   │
│  │  │ (cli.py) │  │(webapp.py)│  │(client.py)│ │(transport)│            │   │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘            │   │
│  │       │             │             │             │                   │   │
│  │       └─────────────┼─────────────┼─────────────┘                   │   │
│  │                     ▼             ▼                                  │   │
│  │            ┌──────────────────────────────────────┐                 │   │
│  │            │          Crypto Core                  │                 │   │
│  │            │  (crypto.py - pure functions)         │                 │   │
│  │            │  • Hybrid KEM (X25519+ML-KEM-768)     │                 │   │
│  │            │  • Hybrid Sig (Ed25519+ML-DSA-65)     │                 │   │
│  │            │  • AES-256-GCM / HKDF-SHA256          │                 │   │
│  │            └──────────────────────────────────────┘                 │   │
│  │                     │             ▲                                  │   │
│  │                     ▼             │                                  │   │
│  │            ┌──────────────────────────────────────┐                 │   │
│  │            │         Key Store                     │                 │   │
│  │            │  (keystore.py - file-based)           │                 │   │
│  │            │  • Encrypted private keys (scrypt)    │                 │   │
│  │            │  • Contact public bundles (pinned)    │                 │   │
│  │            │  • Sealed mail password               │                 │   │
│  │            └──────────────────────────────────────┘                 │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                    ┌───────────────┼───────────────┐                       │
│                    ▼               ▼               ▼                       │
│            ┌──────────────┐ ┌──────────────┐ ┌──────────────┐             │
│            │   SMTP       │ │   IMAP       │ │  File System │             │
│            │  (smtplib)   │ │  (imaplib)   │ │  (~/.qsemail)│             │
│            └──────────────┘ └──────────────┘ └──────────────┘             │
│                    │               │                                       │
│                    ▼               ▼                                       │
│            ┌──────────────────────────────────────┐                       │
│            │         MAIL PROVIDER                │                       │
│            │   (Gmail, Outlook, Yahoo, Custom)    │                       │
│            │   • Stores ONLY ciphertext           │                       │
│            │   • Never sees plaintext or keys     │                       │
│            └──────────────────────────────────────┘                       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Component Architecture 🧩

### 2.1 Module Dependency Graph 📊

```
qsemail/
├── __init__.py           # Version only
├── __main__.py           # Entry point → cli.main()
├── cli.py                # CLI commands (argparse)
├── webapp.py             # Flask web server
├── client.py             # High-level email client
├── crypto.py             # Pure cryptographic primitives
├── keystore.py           # Key storage & contact management
├── keyexchange.py        # Key offer email format
├── transport.py          # SMTP/IMAP transport abstraction
├── templates/            # Jinja2 HTML templates
└── static/               # CSS, JS
```

### 2.2 Layer Responsibilities 🏗️

| Layer | Modules | Responsibility |
|-------|---------|----------------|
| **Interface** | `cli.py`, `webapp.py` | User interaction, HTTP/CLI parsing, sessions |
| **Application** | `client.py` | Business logic: send, receive, key exchange |
| **Domain** | `crypto.py`, `keyexchange.py` | Pure crypto, envelope format, key offer format |
| **Infrastructure** | `keystore.py`, `transport.py` | Persistence, network protocols |
| **Platform** | `crypto`, `pqcrypto`, `flask`, `smtplib`, `imaplib` | External libraries |

---

## 3. Data Flow Diagrams 📊

### 3.1 Sending an Encrypted Message 📤

```
User (Web/CLI)
    │
    ▼
QSEClient.send(to, subject, body, attachments)
    │
    ├─► For each recipient: account.get_contact(addr) → PublicBundle
    │       └─► FAIL if any missing (refuse unencrypted send)
    │
    ├─► encrypt_message(sender_identity, recipient_bundles, ...)
    │       │
    │       ├─► Build signed payload: {from, to[], subject, body, att, time, id}
    │       ├─► Sign with Ed25519 + ML-DSA-65 (BOTH)
    │       ├─► Generate random CEK (AES-256-GCM)
    │       ├─► Encrypt payload + sigs with CEK
    │       ├─► For each recipient:
    │       │     ├─► Ephemeral X25519 keypair
    │       │     ├─► ML-KEM-768 encapsulate to recipient's ML-KEM pk
    │       │     ├─► HKDF(SS_X25519 || SS_KEM, info=all_public_values) → KEK
    │       │     └─► AES-GCM wrap CEK with KEK
    │       └─► Output envelope JSON
    │
    ├─► build_eml(sender, recipients, envelope)
    │       └─► RFC 5322 message with application/x-qsemail attachment
    │
    └─► transport.send(eml, sender, recipients)
            │
            ├─► SMTP (STARTTLS/SSL) → Mail Provider
            └─► Mail Provider stores ciphertext only
```

### 3.2 Receiving & Decrypting Messages 📥

```
Mail Provider (IMAP)
    │
    ▼
transport.list_ids() → [UIDVALIDITY-UID, ...]
    │
    ▼
transport.fetch_many(ids) → {id: eml_bytes}
    │
    ▼
QSEClient.inbox()
    │
    ├─► For each message:
    │     ├─► extract_envelope(eml) → (envelope, from_header, date_header)
    │     ├─► decrypt_message(my_identity, envelope, lookup_contact)
    │     │     │
    │     │     ├─► Find my recipient entry in envelope.recipients[]
    │     │     ├─► X25519 shared secret (my_sk × their_eph_pk)
    │     │     ├─► ML-KEM decapsulate (my_sk, their_ct)
    │     │     ├─► HKDF(SS_X || SS_KEM, info=bound_values) → KEK
    │     │     ├─► AES-GCM unwrap CEK
    │     │     ├─► AES-GCM decrypt payload
    │     │     ├─► Parse signed + sigs
    │     │     ├─► Verify Ed25519 sig (sender_ed_pk)
    │     │     ├─► Verify ML-DSA-65 sig (sender_mldsa_pk)
    │     │     ├─► Check sender_fp matches envelope.sender_fp
    │     │     ├─► Check message_id matches
    │     │     └─► Return DecryptedMessage + status
    │     │
    │     └─► Build InboxEntry (message | key | other)
    │
    └─► Return List[InboxEntry] (newest first)
```

### 3.3 Key Exchange Flow 🔄

```
ALICE                                    BOB
  │                                        │
  ├─ send_key_offer(bob@) ──────────────► │
  │      (email with Alice's public bundle)│
  │                                        │
  │                                        ├─ Receives in inbox
  │                                        ├─ Sees "Key request" badge
  │                                        ├─ Clicks to view fingerprint
  │                                        ├─ Calls Alice, compares fingerprint
  │                                        ├─ ✅ Verified → Ticks checkbox
  │                                        ├─ [Accept] [Accept & Reply]
  │                                        │
  │ ◄──── accept_key(msg_id, verified) ───┤
  │      (stores Bob's public bundle)      │
  │                                        │
  │      (if Accept & Reply)               │
  ├─ send_key_offer(alice@) ◄─────────────┤
  │      (email with Bob's public bundle)  │
  │                                        │
  │      (Alice verifies, accepts)         │
  │                                        │
  ✅ Both now have each other's keys       ✅
  ✅ Can send encrypted messages           ✅
```

---

## 4. Security Architecture 🔒

### 4.1 Threat Model 🛡️

| Threat | Mitigation |
|--------|------------|
| **Passive network eavesdropper** | TLS (STARTTLS/SSL) for SMTP/IMAP; ciphertext-only on wire |
| **Mail provider compromise** | Only ciphertext stored; keys never leave client |
| **Harvest now, decrypt later** | Hybrid PQC: must break X25519 AND ML-KEM-768 |
| **Key substitution (MITM)** | Fingerprint verification out-of-band (phone/in-person) |
| **Message tampering** | AES-GCM auth tag + dual signatures (Ed25519 + ML-DSA-65) |
| **Replay attacks** | Message-ID bound in signature + envelope |
| **DNS rebinding (web UI)** | Bind 127.0.0.1 only; reject non-local Host headers |
| **CSRF** | Per-session token on all POST forms |
| **XSS** | Strict CSP (no inline scripts/styles); escaped message bodies |
| **Session hijacking** | HttpOnly, SameSite=Strict cookies; 15-min idle timeout |
| **Brute force password** | scrypt N=2^15; 5 attempts → 1 min lockout |
| **Key change without notice** | KeyChangedError on fingerprint mismatch; force flag required |

### 4.2 Trust Boundaries 🔐

```
┌────────────────────────────────────────────────────────────┐
│                    TRUSTED: User's Computer                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Private Keys │  │ Plaintext    │  │ Session Keys │     │
│  │ (encrypted)  │  │ Messages     │  │ (in memory)  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└────────────────────────────────────────────────────────────┘
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
         ┌─────────────────┐   ┌─────────────────┐
         │ Mail Provider   │   │ Correspondent   │
         │ (UNTRUSTED)     │   │ (TRUSTED after  │
         │ • Ciphertext    │   │  verification)  │
         │ • Metadata      │   │ • Public keys   │
         └─────────────────┘   └─────────────────┘
```

### 4.3 Key Hierarchy 🗝️

```
Master Password (user-chosen)
    │
    ├─► scrypt(N=32768, r=8, p=1, salt) → 32-byte KEK
    │       │
    │       ├─► AES-GCM encrypts: Identity Private Keys
    │       │     • X25519 private (32B)
    │       │     • Ed25519 private (32B)
    │       │     • ML-KEM-768 private (2400B)
    │       │     • ML-DSA-65 private (4032B)
    │       │
    │       └─► AES-GCM encrypts: Mail Password (app password)
    │
    └─► Identity Public Keys (stored plaintext, shareable)
          • X25519 public (32B)
          • Ed25519 public (32B)
          • ML-KEM-768 public (1184B)
          • ML-DSA-65 public (1952B)
          • Fingerprint = SHA3-256(addr || all_4_pks)
```

### 4.4 Message Encryption Details 📨

```
ENVELOPE STRUCTURE (v1):
{
  "v": 1,
  "suite": "X25519+ML-KEM-768/HKDF-SHA256/AES-256-GCM/Ed25519+ML-DSA-65",
  "message_id": "16-byte-hex",
  "sender_fp": "64-char-sha3-256",
  "recipient_fps": ["fp1", "fp2", ...],
  "recipients": [
    {
      "fp": "recipient-fingerprint",
      "eph_x25519": "base64-32B",
      "mlkem_ct": "base64-1088B",
      "nonce": "base64-12B",
      "wrapped_cek": "base64-44B"  // CEK (32B) + tag (16B)
    },
    ...
  ],
  "nonce": "base64-12B",
  "ciphertext": "base64-variable"  // AES-GCM(payload + sigs)
}

PAYLOAD (decrypted):
{
  "signed": {
    "v": 1,
    "message_id": "...",
    "from": "sender@domain",
    "to": ["rcpt1@", "rcpt2@"],
    "sent_at": "2024-01-15T14:30:22+00:00",
    "subject": "Hello",
    "body": "Message text",
    "attachments": [{"name": "file.pdf", "data": "base64..."}]
  },
  "sigs": {
    "ed25519": "base64-64B",
    "mldsa65": "base64-3309B"
  }
}
```

---

## 5. Web Server Architecture 🌐

### 5.1 Request Lifecycle 🔄

```
HTTP Request
    │
    ▼
Flask before_request (guard())
    ├─► Host header validation (127.0.0.1, localhost, [::1])
    ├─► Session cleanup (idle > 15min)
    ├─► Load session from cookie (qse_sid)
    ├─► CSRF check (POST only)
    └─► Auth check (redirect to /login if locked)
    │
    ▼
Route Handler (index, inbox, compose, etc.)
    │
    ├─► Access g.sess (Session dataclass)
    │     ├─► account: Account
    │     ├─► identity: Identity (unlocked keys in memory)
    │     ├─► mailpw: str (sealed mail password)
    │     └─► client: QSEClient (lazy init)
    │
    ├─► Business logic (client.send, client.inbox, etc.)
    │
    └─► Render template / redirect
    │
    ▼
Flask after_request (secure())
    ├─► Set session cookie (HttpOnly, SameSite=Strict)
    ├─► CSP, HSTS, X-Frame-Options, etc.
    └─► Cache-Control: no-store
    │
    ▼
HTTP Response
```

### 5.2 Session Management 🔐

```
Session = {
  sid: "urlsafe-32-bytes",
  csrf: "urlsafe-24-bytes",
  last_seen: timestamp,
  account: Account,           # Path to ~/.qsemail/accounts/addr/
  identity: Identity,         # DECRYPTED private keys (in memory)
  mailpw: "app-password",     # Plaintext mail password (in memory)
  client: QSEClient,          # Lazy, cached
  entries: [InboxEntry],      # Cached inbox
  fetched_at: timestamp,      # Cache timestamp
  flashes: [(kind, text)]     # Flash messages for next render
}
```

**Security Properties:**
- Private keys ONLY in memory during unlocked session
- Destroyed on: logout, idle timeout (15 min), server restart
- Never written to disk, never in cookies, never in logs

### 5.3 Concurrency Model ⚙️

```
Flask (threaded=True) → One thread per request
    │
    ├─► Sessions: Dict[str, Session] (in-memory, process-global)
    │     └─► Protected by GIL (dict ops atomic)
    │
    ├─► Crypto: Stateless pure functions (thread-safe)
    │
    ├─► Keystore: File I/O with 0600 perms (atomic writes via os.open)
    │
    └─► Transport: New SMTP/IMAP connection per operation
          └─► No connection pooling (simple, safe)
```

---

## 6. Transport Layer 📮

### 6.1 Transport Abstraction 🔌

```python
class Transport(ABC):
    @abstractmethod
    def send(self, eml: bytes, sender: str, recipients: Sequence[str]) -> None:
        """Send raw RFC 5322 message."""
    
    @abstractmethod
    def list_ids(self) -> List[str]:
        """Return message IDs (newest last)."""
    
    @abstractmethod
    def fetch(self, msg_id: str) -> bytes:
        """Fetch single message by ID."""
    
    def fetch_many(self, ids: Sequence[str]) -> Dict[str, Union[bytes, Exception]]:
        """Batch fetch with error per ID (default: sequential)."""
```

### 6.2 SmtpImapTransport Implementation 📤📥

```
┌─────────────────────────────────────────────────────────────┐
│                    SmtpImapTransport                        │
├─────────────────────────────────────────────────────────────┤
│  Config: MailConfig (host, port, security, username)       │
│  Password: Provided at runtime (never stored)              │
│  Cache: ~/.qsemail/accounts/addr/cache/                    │
├─────────────────────────────────────────────────────────────┤
│  SMTP:                                                      │
│  • smtplib.SMTP / SMTP_SSL                                 │
│  • STARTTLS upgrade if configured                          │
│  • sendmail(sender, recipients, eml_bytes)                 │
│                                                             │
│  IMAP:                                                      │
│  • imaplib.IMAP4 / IMAP4_SSL                               │
│  • UID-based operations                                    │
│  • SEARCH HEADER X-QS-Email "" (only QSE messages)         │
│  • UIDVALIDITY tracking for cache invalidation             │
│  • Cache: {UIDVALIDITY}-{UID}.eml (mode 0600)              │
│  • fetch_many: single connection, batch FETCH              │
└─────────────────────────────────────────────────────────────┘
```

### 6.3 LocalTransport (Testing) 🧪

```
┌─────────────────────────────────────────────────────────────┐
│                      LocalTransport                         │
├─────────────────────────────────────────────────────────────┤
│  Root: ~/.qsemail/localmail/                               │
│  Structure: {root}/{address}/inbox/{timestamp}-{rand}.eml  │
│                                                             │
│  send(): Write to each recipient's inbox                   │
│  list_ids(): List files in owner's inbox                   │
│  fetch(): Read file by name                                │
│                                                             │
│  Used by: pytest integration tests, offline development    │
└─────────────────────────────────────────────────────────────┘
```

---

## 7. Deployment Architecture 🚀

### 7.1 Single-User Local Deployment (Current) 💻

```
User's Laptop/Desktop
┌────────────────────────────────────────────┐
│  Process: python -m qsemail web            │
│  Bind: 127.0.0.1:8765                      │
│  Data: ~/.qsemail/                         │
│  Browser: http://127.0.0.1:8765            │
└────────────────────────────────────────────┘
```

**Properties:**
- No installation required beyond `pip install qsemail`
- Runs as user process, no privileges
- Data isolated per user (~/.qsemail)
- Multiple accounts supported

### 7.2 Future: Multi-User Server (Not in Scope) ☁️

```
┌────────────────────────────────────────────┐
│  Server: Docker/K8s                        │
│  ┌─────────────┐  ┌─────────────┐          │
│  │ QSE API     │  │ QSE Web     │          │
│  │ (REST/gRPC) │  │ (SPA)       │          │
│  └──────┬──────┘  └──────┬──────┘          │
│         │                │                 │
│         ▼                ▼                 │
│  ┌─────────────────────────────┐          │
│  │ Encrypted User Data Store   │          │
│  │ (per-user keys, sharded)    │          │
│  └─────────────────────────────┘          │
└────────────────────────────────────────────┘
```

---

## 8. Scalability & Performance 📈

### 8.1 Current Limits 📊

| Resource | Limit | Reason |
|----------|-------|--------|
| **Concurrent users** | 1 (local) | Single-process Flask |
| **Message size** | ~25 MB | 9 MB attachments × 2.4 base64 + envelope |
| **Inbox size** | Unlimited | IMAP server limit; client caches 50 |
| **Contacts** | Unlimited | File per contact |
| **Crypto operations** | ~100 msg/sec | CPU-bound, single-threaded |

### 8.2 Optimization Opportunities ⚡

| Area | Current | Potential |
|------|---------|-----------|
| **IMAP fetch** | Sequential | Parallel (already in fetch_many) |
| **Crypto** | Pure Python + C extensions | Hardware acceleration (AES-NI) |
| **Key derivation** | scrypt N=32768 | Argon2id (future) |
| **Web UI** | Server-rendered | SPA + API (if multi-user) |

---

## 9. Failure Modes & Recovery 🔧

| Failure | Detection | Recovery |
|---------|-----------|----------|
| **Wrong password** | KeystoreError on load | Retry (5 attempts → lockout) |
| **Corrupted key file** | InvalidTag on decrypt | Restore from backup (export-key) |
| **IMAP UIDVALIDITY change** | QSEError on fetch | Auto-refresh (re-list IDs) |
| **SMTP auth failure** | SMTPException | Check app password in Settings |
| **Network timeout** | OSError/Timeout | Retry with backoff (manual refresh) |
| **Disk full** | OSError on write | Free space, retry |
| **pqcrypto unavailable** | ImportError | Install pqcrypto, restart |

---

## 10. Monitoring & Observability 📊

### 10.1 Current (Minimal) 📝
- Structured logging: `print()` to stderr (errors only)
- No metrics, no tracing

### 10.2 Planned (M4) 🔮
```python
# Structured logging
import structlog
logger = structlog.get_logger()
logger.info("message_sent", msg_id=mid, recipients=len(to), duration_ms=dt)

# Metrics (Prometheus)
from prometheus_client import Counter, Histogram
messages_sent = Counter('qse_messages_sent_total', 'Total messages sent')
message_latency = Histogram('qse_send_latency_seconds', 'Send latency')

# Health endpoint
@app.route("/health")
def health():
    return {"status": "ok", "version": __version__}
```

---

## 11. Security Review Checklist ✅

### 11.1 Crypto Implementation 🔐
- [ ] No custom crypto primitives (only composition)
- [ ] Constant-time comparisons where needed
- [ ] Proper nonce handling (never reuse)
- [ ] Domain separation (SIG_CONTEXT, KEK_INFO, AAD)
- [ ] Key erasure best effort (Python limitation documented)

### 11.2 Web Security 🌐
- [ ] CSP: no inline scripts/styles, no eval
- [ ] CSRF: per-session token, SameSite=Strict
- [ ] Host validation: DNS rebinding protection
- [ ] Session: HttpOnly, secure flags, idle timeout
- [ ] Password: scrypt N=32768, min 8 chars
- [ ] Rate limiting: 5 attempts → 60s lockout

### 11.3 Transport Security 📮
- [ ] TLS verification (default context)
- [ ] Certificate validation (no disable)
- [ ] No plaintext fallback
- [ ] App password sealed at rest

### 11.4 Supply Chain 🔗
- [ ] Dependency hashes pinned (requirements.txt)
- [ ] `pip audit` in CI
- [ ] Minimal dependencies (3 runtime)
- [ ] Permissive licenses only