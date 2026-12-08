# Technology Stack 🛠️

## Quantum Secure Email - Complete Technology Inventory 📦

---

## 1. Core Runtime ⚙️

| Component | Version | Purpose |
|-----------|---------|---------|
| **Python** | >=3.10 | Primary language, async support, modern typing |
| **pip** | Latest | Package management |
| **venv** | Built-in | Isolated development environment |

### Python Version Justification 🐍
- **3.10+**: Pattern matching (`match`/`case`), better union types (`X | Y`), improved error messages, performance gains
- **No 3.11/3.12 requirement**: Keeps compatibility with stable distros (Debian 12, Ubuntu 22.04 LTS)

---

## 2. Cryptography Libraries 🔐

### 2.1 Classical Cryptography - `cryptography` >=42
**License:** BSD / Apache-2.0 (Permissive) ✅

| Primitive | Module | Usage |
|-----------|--------|-------|
| **X25519** | `cryptography.hazmat.primitives.asymmetric.x25519` | Ephemeral key exchange (ECDH) |
| **Ed25519** | `cryptography.hazmat.primitives.asymmetric.ed25519` | Classical digital signatures |
| **AES-256-GCM** | `cryptography.hazmat.primitives.ciphers.aead.AESGCM` | Authenticated encryption (content + key wrapping) |
| **HKDF-SHA256** | `cryptography.hazmat.primitives.kdf.hkdf.HKDF` | Key derivation from hybrid shared secrets |
| **scrypt** | `cryptography.hazmat.primitives.kdf.scrypt.Scrypt` | Password-based key derivation (N=2^15) |
| **Serialization** | `cryptography.hazmat.primitives.serialization` | Raw key import/export (no PEM overhead) |

**Why `cryptography`?** 🤔
- Most audited Python crypto library
- Constant-time implementations where critical
- No custom crypto code - only high-level composition
- FIPS 140-2 validated modules available

### 2.2 Post-Quantum Cryptography - `pqcrypto` >=1.0.0
**License:** MIT (Permissive) - Binding to reference implementations ✅

| Algorithm | Standard | Module | Parameters |
|-----------|----------|--------|------------|
| **ML-KEM-768** | FIPS 203 | `pqcrypto.kem.ml_kem_768` | KEM: keygen, encaps, decaps (pk=1184B, ct=1088B, ss=32B) |
| **ML-DSA-65** | FIPS 204 | `pqcrypto.sign.ml_dsa_65` | Signature: keygen, sign, verify (pk=1952B, sk=4032B, sig=3309B) |

**Why `pqcrypto`?** 🤔
- Pure Python bindings to NIST reference C implementations
- No binary wheels to compile - uses `cffi` at runtime
- Minimal API surface, matches NIST API exactly
- Actively maintained by pqcrypto project

> ⚠️ **Security Note:** `pqcrypto` bindings have **not been independently audited**. For production protecting critical data, migrate to an audited library (e.g., `liboqs` Python bindings, `open-quantum-safe` project) when available.

---

## 3. Web Framework 🌐

### Flask >=3.0
**License:** BSD-3-Clause

| Feature | Usage in QSE |
|---------|--------------|
| **Routing** | `@app.route` for all endpoints |
| **Templates** | Jinja2 (built-in) for HTML rendering |
| **Sessions** | Custom cookie-based (HttpOnly, SameSite=Strict) |
| **Static Files** | `/static` for CSS/JS |
| **Request Hooks** | `@app.before_request` for auth, CSRF, host validation |
| **Response Hooks** | `@app.after_request` for security headers |
| **Error Handlers** | `@app.errorhandler(400)` for bad requests |
| **Context Processors** | Inject `sess`, `csrf`, `flashes` into all templates |

**Why Flask?** 🤔
- Minimal attack surface (no ORM, no admin, no magic)
- Explicit control over every HTTP detail
- Easy to audit (~2000 lines core)
- No async complexity needed (blocking I/O fine for local-only server)
- Mature, stable, well-understood

### Security Configuration 🔒
```python
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB upload limit

# Security headers (in after_request)
Content-Security-Policy: default-src 'none'; style-src 'self'; script-src 'self'; ...
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
X-Frame-Options: DENY
Cache-Control: no-store
```

---

## 4. Email Protocols 📮

### 4.1 SMTP - `smtplib` (Standard Library) 📤
- **STARTTLS** (port 587) - Primary for Gmail, Outlook, Yahoo
- **SSL/TLS** (port 465) - Legacy SSL
- **Plain** (port 25) - Localhost testing only
- Authentication: `LOGIN` with username + app password

### 4.2 IMAP - `imaplib` (Standard Library) 📥
- **SSL/TLS** (port 993) - Standard
- **Plain** (port 143) - Localhost testing only
- **UID-based fetch** with `UIDVALIDITY` tracking for cache invalidation
- Search: `HEADER X-QS-Email ""` (only QSE messages)

### 4.3 Email Parsing - `email` (Standard Library) 📧
- `EmailMessage` for building RFC 5322 messages
- `BytesParser` for parsing received messages
- `policy.SMTP` for wire-format output (CRLF)
- Attachments: `add_attachment()` with custom MIME types

---

## 5. Data Storage (File-Based) 💾

### 5.1 No Database 🚫
**Design Decision:** File-based storage for simplicity, portability, and auditability.

### 5.2 Directory Structure 📁
```
~/.qsemail/                          # $QSE_HOME or --home
├── accounts/
│   └── user@example.com/
│       ├── identity.pub.json        # Public bundle (shareable)
│       ├── identity.key             # Encrypted private keys (mode 0600)
│       ├── transport.json           # SMTP/IMAP config (no passwords)
│       ├── mailpw.enc               # Sealed app password (optional)
│       ├── cache/                   # IMAP message cache (UIDVALIDITY-UID.eml)
│       │   └── 12345-67890.eml
│       └── contacts/
│           ├── alice@other.com.json # Pinned public bundle + metadata
│           └── bob@another.com.json
```

### 5.3 File Formats 📄

#### `identity.pub.json` (Public Bundle)
```json
{
  "format": "qsemail-public-bundle",
  "v": 1,
  "suite": "X25519+ML-KEM-768/HKDF-SHA256/AES-256-GCM/Ed25519+ML-DSA-65",
  "address": "user@example.com",
  "x25519": "base64...",
  "ed25519": "base64...",
  "mlkem768": "base64...",
  "mldsa65": "base64..."
}
```

#### `identity.key` (Encrypted Private Keys)
```json
{
  "format": "qsemail-keystore",
  "v": 1,
  "kdf": {"name": "scrypt", "n": 32768, "r": 8, "p": 1, "salt": "base64..."},
  "cipher": "AES-256-GCM",
  "nonce": "base64...",
  "ciphertext": "base64..."
}
```
Decrypted payload:
```json
{
  "x25519": "base64...", "ed25519": "base64...",
  "mlkem768": "base64...", "mldsa65": "base64..."
}
```

#### `contacts/<addr>.json`
```json
{
  "bundle": { ...public bundle... },
  "fingerprint": "sha3-256-hex...",
  "added_at": "2024-01-15T14:30:22+00:00"
}
```

#### `transport.json`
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

#### `mailpw.enc` (Sealed App Password)
Same format as `identity.key` but different AAD: `qsemail-secret-v1/mailpw/user@example.com`

---

## 6. Development & Testing 🧪

### 6.1 Testing - `pytest` >=8
```ini
# pyproject.toml
[tool.pytest.ini_options]
testpaths = ["tests"]
```

| Test File | Coverage |
|-----------|----------|
| `test_qsemail.py` | Core crypto, envelope, key exchange, client |
| `test_realmail.py` | **Integration**: Real SMTP/IMAP servers, Alice↔Bob full flow |
| `test_web_security.py` | CSRF, host header, XSS, path traversal, session, lockout |

**Test Philosophy:** 🧪
- Real protocol tests with actual SMTP/IMAP servers (`aiosmtpd`, `pymap`)
- Attack simulations: bit-flipping, tampering, impersonation
- No mocks for crypto - test actual implementations
- 68 tests, run in ~10 seconds

### 6.2 Test Dependencies
| Package | Version | Purpose |
|---------|---------|---------|
| `aiosmtpd` | >=1.4 | Async SMTP server for integration tests |
| `pymap` | >=0.36 | Full IMAP server implementation for tests |

### 6.3 Code Quality ✨
```bash
# No linting configured (intentionally minimal)
# Type hints: Full coverage in source, no mypy enforcement
# Formatting: Standard Python (black-compatible)
```

---

## 7. Packaging & Distribution 📦

### 7.1 Build System - `setuptools` >=68
```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"
```

### 7.2 Package Metadata (`pyproject.toml`)
```toml
[project]
name = "qsemail"
version = "0.1.0"
description = "Quantum Secure Email client - hybrid post-quantum E2EE (MVP)"
requires-python = ">=3.10"
dependencies = ["cryptography>=42", "pqcrypto>=1.0.0", "flask>=3"]

[project.scripts]
qse = "qsemail.cli:main"

[tool.setuptools]
packages = ["qsemail"]

[tool.setuptools.package-data]
qsemail = ["templates/*.html", "static/*"]
```

### 7.3 Installation Methods 📥
```bash
# Development (editable)
pip install -e .

# Production
pip install .

# Direct run (no install)
python -m qsemail web
```

### 7.4 Entry Points
| Command | Module:Function | Description |
|---------|-----------------|-------------|
| `qse` | `qsemail.cli:main` | Main CLI entry point |
| `python -m qsemail` | `qsemail.__main__:main` | Module execution |

---

## 8. Runtime Environment 🖥️

### 8.1 Required Environment Variables
| Variable | Default | Description |
|----------|---------|-------------|
| `QSE_HOME` | `~/.qsemail` | Data directory override |
| `QSE_ACCOUNT` | (none) | Default account address |
| `QSE_PASSWORD` | (prompt) | Account password (for automation) |
| `QSE_MAIL_PASSWORD` | (prompt) | Mail app password (for automation) |

### 8.2 Network 🌐
- **Bind Address:** `127.0.0.1` only (IPv4 localhost)
- **Port:** `8765` (configurable via `--port`)
- **IPv6:** `::1` allowed via `allowed_hosts`
- **No external exposure** - by design

### 8.3 File Permissions 🔐
| Path | Mode | Reason |
|------|------|--------|
| `~/.qsemail/accounts/*/` | 0700 | Account directory |
| `identity.key` | 0600 | Encrypted private keys |
| `*.enc` | 0600 | Sealed secrets |
| `cache/*.eml` | 0600 | Cached ciphertext |

---

## 9. Dependency Graph 📊

```
qsemail (root)
├── cryptography>=42
│   ├── cffi>=1.12
│   └── (system OpenSSL)
├── pqcrypto>=1.0.0
│   ├── cffi>=1.14
│   └── (bundled reference C code)
├── flask>=3
│   ├── Werkzeug>=3
│   ├── Jinja2>=3.1
│   ├── click>=8
│   └── itsdangerous>=2.1
├── pytest>=8 (dev)
├── aiosmtpd>=1.4 (dev)
│   ├── attrs>=23
│   └── (stdlib asyncio)
└── pymap>=0.36 (dev)
    ├── attrs>=23
    ├── pamqp>=3
    └── (stdlib asyncio)
```

**Total Production Dependencies:** 3 direct, ~12 transitive
**Total Dev Dependencies:** 2 direct, ~8 transitive

---

## 10. Version Compatibility Matrix 📅

| Component | Min Version | Tested Version | Notes |
|-----------|-------------|----------------|-------|
| Python | 3.10 | 3.10, 3.11, 3.12, 3.13 | 3.10+ required for union types |
| cryptography | 42 | 42, 43 | 42+ has better X25519 API |
| pqcrypto | 1.0.0 | 1.0.0, 1.1.0 | ML-KEM/ML-DSA stable API |
| flask | 3.0 | 3.0, 3.1 | 3.0+ drops Python 3.7/3.8 |
| pytest | 8.0 | 8.0, 8.2 | Modern fixture API |

---

## 11. Security Supply Chain 🔗

### 11.1 Dependency Verification ✅
```bash
# Check for known vulnerabilities
pip audit

# Verify hashes (from requirements.txt)
pip install --require-hashes -r requirements.txt
```

### 11.2 Pinned Versions (Production) 📌
```txt
# requirements-prod.txt (generate with pip freeze)
cryptography==43.0.0
pqcrypto==1.1.0
flask==3.1.0
```

### 11.3 SBOM (Software Bill of Materials) 📋
Generate with: `pip install cyclonedx-bom && cyclonedx-py -o sbom.json`

---

## 12. Future Technology Considerations 🔮

| Area | Current | Planned Evaluation |
|------|---------|-------------------|
| **PQC Library** | pqcrypto (reference) | liboqs-python, AWS-LC, BoringSSL PQC |
| **Key Storage** | File + scrypt | Hardware tokens (YubiKey), OS keychain |
| **Transport** | SMTP/IMAP | JMAP, DANE, MTA-STS |
| **Sync** | None | Encrypted sync via cloud (optional) |
| **Mobile** | None | React Native + Pyodide, or native Rust |
| **Audit** | None | Third-party crypto audit (planned v1.0) |

---

## 13. License Compliance ⚖️

| Package | License | Compatibility |
|---------|---------|---------------|
| cryptography | BSD/Apache-2.0 | ✅ Permissive |
| pqcrypto | MIT | ✅ Permissive |
| flask | BSD-3-Clause | ✅ Permissive |
| pytest | MIT | ✅ Dev only |
| aiosmtpd | Apache-2.0 | ✅ Dev only |
| pymap | MIT | ✅ Dev only |

**Project License:** MIT (see LICENSE file)

All dependencies are permissive - no copyleft, no viral licenses. Suitable for commercial use.