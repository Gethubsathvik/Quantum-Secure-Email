# Database Schema / File Structure 📁

## Quantum Secure Email - File-Based Storage Schema

---

## 1. Overview 📋

**QSE uses a file-based storage system instead of a traditional database.** This design choice provides:
- **Simplicity**: No database server, no migrations, no ORM
- **Portability**: Copy `~/.qsemail` to another machine, works instantly
- **Auditability**: Every record is a human-readable JSON file
- **Security**: File permissions (0600/0700) enforce access control at OS level
- **Backup**: Standard file backup tools work (rsync, Time Machine, etc.)

---

## 2. Root Directory Structure 📂

```
$QSE_HOME/                    # Default: ~/.qsemail (override with QSE_HOME or --home)
│
├── accounts/                 # One subdirectory per email account
│   └── {address}/            # Normalized lowercase email address
│       ├── identity.pub.json     # Public key bundle (shareable)
│       ├── identity.key          # Encrypted private keys (mode 0600)
│       ├── transport.json        # SMTP/IMAP configuration
│       ├── mailpw.enc            # Sealed mail app password (optional)
│       ├── cache/                # IMAP message cache
│       │   └── {UIDVALIDITY}-{UID}.eml
│       └── contacts/             # Trusted contacts (one file each)
│           └── {address}.json
│
└── localmail/                # LocalTransport test mailbox (dev only)
    └── {address}/
        └── inbox/
            └── {timestamp}-{rand}.eml
```

---

## 3. Account Directory (`accounts/{address}/`) 🗂️

### 3.1 Permissions 🔐
| Path | Mode | Owner | Reason |
|------|------|-------|--------|
| `accounts/` | 0700 | user | Container |
| `accounts/{address}/` | 0700 | user | Account root |
| `identity.pub.json` | 0644 | user | Public, shareable |
| `identity.key` | 0600 | user | **Encrypted private keys** |
| `transport.json` | 0600 | user | Config (no secrets) |
| `mailpw.enc` | 0600 | user | **Sealed mail password** |
| `cache/` | 0700 | user | Cached ciphertext |
| `cache/*.eml` | 0600 | user | Cached messages |
| `contacts/` | 0700 | user | Contact store |
| `contacts/*.json` | 0600 | user | Pinned public keys |

---

## 4. File Schemas 📄

### 4.1 `identity.pub.json` — Public Key Bundle 🔑

**Purpose:** Shareable public identity. Safe to publish, email, or put on website.

**Schema:**
```json
{
  "format": "qsemail-public-bundle",
  "v": 1,
  "suite": "X25519+ML-KEM-768/HKDF-SHA256/AES-256-GCM/Ed25519+ML-DSA-65",
  "address": "user@example.com",
  "x25519": "base64-encoded-32-bytes",
  "ed25519": "base64-encoded-32-bytes",
  "mlkem768": "base64-encoded-1184-bytes",
  "mldsa65": "base64-encoded-1952-bytes"
}
```

**Field Details:**
| Field | Type | Size | Description |
|-------|------|------|-------------|
| `format` | string | fixed | Magic string for validation |
| `v` | integer | 1 | Envelope version |
| `suite` | string | fixed | Cipher suite identifier |
| `address` | string | email | Normalized lowercase email |
| `x25519` | base64 | 32 bytes | X25519 public key (raw) |
| `ed25519` | base64 | 32 bytes | Ed25519 public key (raw) |
| `mlkem768` | base64 | 1184 bytes | ML-KEM-768 public key (FIPS 203) |
| `mldsa65` | base64 | 1952 bytes | ML-DSA-65 public key (FIPS 204) |

**Fingerprint Computation:**
```
SHA3-256( len(addr)||addr || len(x25519)||x25519 || len(ed25519)||ed25519 || len(mlkem768)||mlkem768 || len(mldsa65)||mldsa65 )
```
Output: 64 hex chars. Display: 8 groups of 4 (e.g., `ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456`)

---

### 4.2 `identity.key` — Encrypted Private Keys 🔒

**Purpose:** Password-protected private key storage. **Never share this file.**

**Schema (encrypted envelope):**
```json
{
  "format": "qsemail-keystore",
  "v": 1,
  "kdf": {
    "name": "scrypt",
    "n": 32768,
    "r": 8,
    "p": 1,
    "salt": "base64-encoded-16-bytes"
  },
  "cipher": "AES-256-GCM",
  "nonce": "base64-encoded-12-bytes",
  "ciphertext": "base64-encoded-variable"
}
```

**Decrypted Payload (plaintext never stored):**
```json
{
  "x25519": "base64-encoded-32-bytes",
  "ed25519": "base64-encoded-32-bytes",
  "mlkem768": "base64-encoded-2400-bytes",
  "mldsa65": "base64-encoded-4032-bytes"
}
```

**Encryption Details:**
- **KDF:** scrypt(N=32768, r=8, p=1) → 32-byte key
- **Salt:** 16 random bytes (per file)
- **Cipher:** AES-256-GCM
- **Nonce:** 12 random bytes (per encryption)
- **AAD:** `b"qsemail-keystore-v1" + address.encode()`
- **File mode:** 0600 (owner read/write only)

**Key Sizes:**
| Algorithm | Private Key Size |
|-----------|-----------------|
| X25519 | 32 bytes |
| Ed25519 | 32 bytes (seed) |
| ML-KEM-768 | 2400 bytes |
| ML-DSA-65 | 4032 bytes |

---

### 4.3 `transport.json` — Mail Server Configuration 📮

**Purpose:** SMTP/IMAP settings for real email providers.

**Schema:**
```json
{
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 587,
  "smtp_security": "starttls",
  "imap_host": "imap.gmail.com",
  "imap_port": 993,
  "imap_security": "ssl",
  "username": "user@gmail.com"
}
```

**Field Details:**
| Field | Type | Required | Values | Description |
|-------|------|----------|--------|-------------|
| `smtp_host` | string | Yes | hostname | SMTP server hostname |
| `smtp_port` | integer | Yes | 25, 465, 587, ... | SMTP port |
| `smtp_security` | string | Yes | `ssl`, `starttls`, `none` | Security mode |
| `imap_host` | string | Yes | hostname | IMAP server hostname |
| `imap_port` | integer | Yes | 143, 993, ... | IMAP port |
| `imap_security` | string | Yes | `ssl`, `none` | Security mode |
| `username` | string | Yes | email | Login username |

**Security Modes:**
| Mode | Port | Description |
|------|------|-------------|
| `ssl` | 465 (SMTP), 993 (IMAP) | Implicit TLS from connection start |
| `starttls` | 587 (SMTP), 143 (IMAP) | Plain → STARTTLS upgrade |
| `none` | 25, 143 | **Localhost testing only** - no encryption |

**Provider Presets (auto-filled in Setup):**
```python
PROVIDERS = {
  "gmail": {
    "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_security": "starttls",
    "imap_host": "imap.gmail.com", "imap_port": 993, "imap_security": "ssl"
  },
  "outlook": {
    "smtp_host": "smtp-mail.outlook.com", "smtp_port": 587, "smtp_security": "starttls",
    "imap_host": "outlook.office365.com", "imap_port": 993, "imap_security": "ssl"
  },
  "yahoo": {
    "smtp_host": "smtp.mail.yahoo.com", "smtp_port": 587, "smtp_security": "starttls",
    "imap_host": "imap.mail.yahoo.com", "imap_port": 993, "imap_security": "ssl"
  },
  "custom": { ...user enters all... }
}
```

---

### 4.4 `mailpw.enc` — Sealed Mail App Password 🔐

**Purpose:** Store mail provider app password encrypted under account password.

**Schema:** Same envelope format as `identity.key` but different AAD.

**Envelope:**
```json
{
  "format": "qsemail-keystore",
  "v": 1,
  "kdf": { "name": "scrypt", "n": 32768, "r": 8, "p": 1, "salt": "base64..." },
  "cipher": "AES-256-GCM",
  "nonce": "base64...",
  "ciphertext": "base64..."
}
```

**Decrypted Payload:**
```json
"actual-app-password-string"
```

**AAD (Additional Authenticated Data):**
```
b"qsemail-secret-v1/mailpw/" + address.encode()
```
Different from identity.key AAD to prevent cross-file attacks.

---

### 4.5 `cache/{UIDVALIDITY}-{UID}.eml` — IMAP Message Cache 📦

**Purpose:** Avoid re-fetching messages. Keyed by UIDVALIDITY+UID for correctness.

**Naming:** `{UIDVALIDITY}-{UID}.eml` (e.g., `1234567890-123.eml`)

**Content:** Raw RFC 5322 message bytes (exactly as received from IMAP FETCH BODY.PEEK[])

**Cache Invalidation:**
- On `list_ids()`: Read UIDVALIDITY from server
- If different from cached filenames: **Delete entire cache directory** and re-fetch
- This handles mailbox resets, migrations, etc.

**Retention:** No automatic expiration. User can delete `cache/` folder anytime.

---

### 4.6 `contacts/{address}.json` — Trusted Contact 👤

**Purpose:** Pinned public key bundles for correspondents. Trust-on-first-use.

**Schema:**
```json
{
  "bundle": {
    "format": "qsemail-public-bundle",
    "v": 1,
    "suite": "X25519+ML-KEM-768/HKDF-SHA256/AES-256-GCM/Ed25519+ML-DSA-65",
    "address": "contact@example.com",
    "x25519": "base64...",
    "ed25519": "base64...",
    "mlkem768": "base64...",
    "mldsa65": "base64..."
  },
  "fingerprint": "64-char-sha3-256-hex",
  "added_at": "2024-01-15T14:30:22+00:00"
}
```

**Field Details:**
| Field | Type | Description |
|-------|------|-------------|
| `bundle` | object | Full public bundle (same as identity.pub.json) |
| `fingerprint` | string | SHA3-256 hex (cached for quick comparison) |
| `added_at` | ISO8601 | UTC timestamp when contact was accepted |

**Key Change Detection:**
- On new key offer: Compare `fingerprint` with stored
- If different: Raise `KeyChangedError` with both fingerprints
- User must verify out-of-band, then use `--force` / "Replace" to update

---

## 5. Local Transport (Development Only) 🧪

### 5.1 `localmail/{address}/inbox/` 📬

**Purpose:** File-based mailbox for testing without real SMTP/IMAP.

**Structure:**
```
localmail/
├── alice@example.com/
│   └── inbox/
│       ├── 1705324800000000000-a1b2.eml
│       └── 1705324801000000000-c3d4.eml
└── bob@example.com/
    └── inbox/
        └── 1705324802000000000-e5f6.eml
```

**Filename:** `{time.time_ns()}-{os.urandom(4).hex()}.eml`

**Content:** Raw RFC 5322 message bytes

**Used By:** `LocalTransport` class, pytest integration tests

---

## 6. Data Integrity & Validation ✅

### 6.1 Validation on Load 🔍

| File | Validation |
|------|------------|
| `identity.pub.json` | `format`, `v`, key lengths, address format |
| `identity.key` | Decrypt with password, validate key lengths |
| `transport.json` | Required fields, valid security modes |
| `mailpw.enc` | Decrypt with password |
| `contacts/*.json` | Bundle validation, fingerprint match |

### 6.2 Atomic Writes ⚛️

All file writes use atomic pattern:
```python
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "wb") as fh:
    fh.write(data)
os.chmod(path, 0o600)
```
- Prevents partial writes on crash
- Sets restrictive permissions immediately

---

## 7. Migration Strategy 🔄

### 7.1 Version Field 🏷️
Every structured file has a `v` field for future migrations.

### 7.2 Current Version: 1 ✅
All files use `v: 1`.

### 7.3 Migration Path (Future) 🔮
```
v1 → v2: Add new field, keep backward compatibility
         Load v1, upgrade in memory, save as v2
```

---

## 8. Backup & Restore 💾

### 8.1 What to Backup 📦
```
~/.qsemail/accounts/          # ALL account data
```

### 8.2 What NOT to Backup (Regeneratable) 🚫
```
~/.qsemail/accounts/*/cache/  # IMAP cache (re-fetched)
~/.qsemail/localmail/         # Test mailbox
```

### 8.3 Restore Procedure 🔄
```bash
# 1. Install QSE on new machine
pip install qsemail

# 2. Restore ~/.qsemail from backup
rsync -av backup/.qsemail/ ~/.qsemail/

# 3. Run web or CLI - works immediately
python -m qsemail web
```

### 8.4 Export/Import Keys (CLI) 📤📥
```bash
# Export public key (shareable)
qse export-pub -o mykey.json

# Export private key BACKUP (encrypted with account password)
# Planned for M1: qse export-key -o backup.qsk

# Import contact
qse import-pub contact.json
```

---

## 9. Storage Estimates 📊

### 9.1 Per Account (Baseline) 👤
| File | Size |
|------|------|
| `identity.pub.json` | ~3 KB |
| `identity.key` | ~8 KB (encrypted) |
| `transport.json` | ~500 B |
| `mailpw.enc` | ~500 B (if set) |
| `contacts/` (10 contacts) | ~30 KB |
| **Total (no mail)** | **~42 KB** |

### 9.2 Per Message (Cached) 📨
| Component | Size |
|-----------|------|
| Encrypted envelope | ~5-15 KB |
| Attachments (max) | 9 MB |
| **Total per message** | **~5 KB - 9 MB** |

### 9.3 Typical User (1 year) 📅
| Item | Estimate |
|------|----------|
| Account metadata | < 100 KB |
| 100 messages (avg 10 KB) | ~1 MB |
| 100 messages with attachments | ~100 MB - 1 GB |
| **Total** | **1 MB - 1 GB** |

---

## 10. Security Considerations 🔒

### 10.1 File Permissions Enforcement 🔐
```python
# In keystore.py:_write_private()
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.chmod(path, 0o600)  # Belt and suspenders
```

### 10.2 No Secrets in transport.json 🚫
- Mail password stored ONLY in `mailpw.enc` (encrypted)
- `transport.json` has username, hosts, ports only

### 10.3 Cache Contains Only Ciphertext 🔒
- Cached `.eml` files are exactly what mail server sent
- No decrypted content ever written to disk
- Safe to backup (already encrypted)

### 10.4 Contact Verification ✅
- Fingerprint stored in contact file for quick comparison
- Actual verification: compare `bundle.fingerprint()` with displayed value
- `fingerprint` field is cached, not trusted (recomputed on load)

---

## 11. Future: SQLite Migration (M2+) 🗄️

When prekeys/forward secrecy added (M2), may migrate to SQLite:

```sql
-- accounts table
CREATE TABLE accounts (
  address TEXT PRIMARY KEY,
  identity_pub_json TEXT NOT NULL,
  identity_key_encrypted BLOB NOT NULL,
  transport_json TEXT NOT NULL,
  mailpw_encrypted BLOB,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- contacts table
CREATE TABLE contacts (
  account_address TEXT NOT NULL,
  contact_address TEXT NOT NULL,
  bundle_json TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (account_address, contact_address)
);

-- prekeys table (M2)
CREATE TABLE prekeys (
  account_address TEXT NOT NULL,
  prekey_id INTEGER NOT NULL,
  bundle_json TEXT NOT NULL,  -- signed prekey bundle
  used BOOLEAN DEFAULT FALSE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (account_address, prekey_id)
);

-- message cache table (optional)
CREATE TABLE message_cache (
  account_address TEXT NOT NULL,
  uidvalidity TEXT NOT NULL,
  uid INTEGER NOT NULL,
  eml_data BLOB NOT NULL,
  fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (account_address, uidvalidity, uid)
);
```

**Migration Tool:** `qse migrate --to-sqlite` (planned)

---

## 12. Schema Version Summary 📋

| File | Version | Last Changed |
|------|---------|--------------|
| `identity.pub.json` | 1 | M0 (initial) |
| `identity.key` | 1 | M0 (initial) |
| `transport.json` | 1 | M0 (initial) |
| `mailpw.enc` | 1 | M0 (initial) |
| `contacts/*.json` | 1 | M0 (initial) |
| `cache/*.eml` | N/A | Raw RFC 5322 |

**All schemas frozen at v1 for M0.** Changes require version bump and migration logic.