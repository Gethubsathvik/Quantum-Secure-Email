# Quantum Secure Email 🔐

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-68%20passing-brightgreen.svg)](tests/)
[![Crypto](https://img.shields.io/badge/Crypto-Hybrid%20PQC-purple.svg)](#cipher-suite)

> **A real end-to-end encrypted e-mail client that stays secure against attackers with quantum computers.** It sends and receives ordinary e-mail through your existing mailbox (Gmail, Outlook, Yahoo, or any SMTP + IMAP server). Your provider only ever stores ciphertext.

Built only with free, open-source software (Python, Flask, `cryptography`, `pqcrypto`). No paid APIs.

---

## 🎯 Why Quantum Secure Email?

| Threat | Traditional Email (PGP/S/MIME) | **Quantum Secure Email** |
|--------|-------------------------------|-------------------------|
| **Quantum computers** | RSA/ECC broken by Shor's algorithm | ✅ Hybrid: X25519 **+** ML-KEM-768 |
| **Harvest now, decrypt later** | Vulnerable | ✅ Must break **both** classical + PQC |
| **Key compromise** | All past mail readable | ⚠️ Same (forward secrecy planned v0.3) |
| **Metadata** | Visible to providers | ⚠️ Same (From/To/Date visible) |
| **Interoperability** | OpenPGP/S/MIME standards | ❌ Both sides need this client |

---

## 🔬 Cipher Suite

| Purpose | Algorithms | Standard |
|---------|------------|----------|
| **Key Exchange** | X25519 **+** ML-KEM-768 | FIPS 203 |
| **Key Derivation** | HKDF-SHA256 | RFC 5869 |
| **Message Encryption** | AES-256-GCM (per-message key) | NIST SP 800-38D |
| **Signatures** | Ed25519 **+** ML-DSA-65 (both must verify) | FIPS 204 |
| **Fingerprints** | SHA3-256 over address + 4 public keys | FIPS 202 |
| **Private Key Storage** | scrypt (N=2¹⁵) + AES-256-GCM, mode 0600 | — |

**Hybrid =** An attacker must break **BOTH** the classical AND the post-quantum algorithm to read or forge a message.

---

## 🔢 Algorithms Used

| Category | Algorithm | Standard | Role |
|----------|-----------|----------|------|
| **Classical Key Exchange** | X25519 | RFC 7748 | Ephemeral ECDH shared secret |
| **Post-Quantum KEM** | ML-KEM-768 | FIPS 203 | Lattice-based key encapsulation |
| **Key Derivation** | HKDF-SHA256 | RFC 5869 | Derive key-encryption keys from shared secrets |
| **Symmetric Encryption** | AES-256-GCM | NIST SP 800-38D | Authenticated encryption of message body |
| **Classical Signature** | Ed25519 | RFC 8032 | EdDSA digital signatures |
| **Post-Quantum Signature** | ML-DSA-65 | FIPS 204 | Module-lattice digital signatures |
| **Hashing / Fingerprints** | SHA3-256 | FIPS 202 | Keccak sponge-based message fingerprints |
| **Password Key Derivation** | scrypt (N=2¹⁵) | — | Memory-hard KDF for encrypted key storage |

**Hybrid property:** Every operation pairs a classical algorithm with a post-quantum algorithm. An attacker must break **both** to read or forge a message.

---

## 🧮 Mathematical Formulas

### 1. Hybrid Key Encapsulation (per recipient)
```
ss_x = X25519.DH(eph_sk, recipient.x25519_pub)      // classical ECDH secret
ss_k = ML-KEM-768.Decaps(recipient.mlkem_sk, kem_ct) // PQC shared secret
kek  = HKDF-SHA256(ss_x || ss_k, salt=None,
                   info = KEK_INFO || eph_pub || kem_ct || r_x || r_k, 32)
```
Both shared secrets are combined through HKDF; an attacker must recover both `ss_x` and `ss_k`.

### 2. Message Envelope (sign-then-encrypt)
```
signed  = {v, message_id, from, to[], sent_at, subject, body, attachments}
sigs    = { Ed25519.Sign(SIG_CONTEXT || 0x00 || canonical(signed)),
            ML-DSA-65.Sign(mldsa_sk, canonical(signed), SIG_CONTEXT) }
cek     = random 256-bit content key
ct      = AES-256-GCM.Encrypt(cek, nonce_body, canonical({signed, sigs}), AAD)
wrapped = AES-256-GCM.Encrypt(kek, nonce_wrap, cek, AAD || fingerprint)
```

### 3. AES-256-GCM Authenticated Encryption
```
C = E_k(ctr) ⊕ P                                      // counter-mode XOR
T = GHASH(H, AAD || C || len(AAD) || len(C)) ⊕ E_k(J0) // authentication tag
```
Provides confidentiality (AES-CTR) and integrity (GMAC/GHASH) in one pass.

### 4. Canonical Encoding (deterministic serialization)
```
canonical(obj) = json.dumps(obj, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False).encode("utf-8")
```
Used for signing and as AEAD associated data so byte-for-byte identical inputs produce identical signatures/tags.

### 5. Key Fingerprint
```
fp = SHA3-256( len(address) || address ||
               len(x25519_pk) || x25519_pk ||
               len(ed25519_pk) || ed25519_pk ||
               len(mlkem768_pk) || mlkem768_pk ||
               len(mldsa65_pk) || mldsa65_pk )
```
Length-prefixed concatenation prevents ambiguity attacks across field boundaries.

### 6. scrypt Password Hardening
```
derived_key = scrypt(password, salt, N=2¹⁵, r=8, p=1, dklen=32)
```
Memory-hard KDF; the high `N` parameter makes brute-force and GPU/ASIC attacks costly.

---

## 🚀 Quick Start

### Installation
```bash
# Clone and install
git clone https://github.com/yourusername/quantum-secure-email
cd quantum-secure-email
pip install -r requirements.txt

# Or install as package (gives you `qse` command)
pip install -e .
```

### Launch Web Interface
```bash
python -m qsemail web
# Opens http://127.0.0.1:8765
```

### First-Time Setup (Web UI)
1. **Open** http://127.0.0.1:8765
2. **Create Account** → Enter your email, choose a strong password (≥8 chars, **cannot be recovered**)
3. **Choose Mail Provider** → Gmail/Outlook/Yahoo/Custom
   - **Gmail**: Enable 2-Step Verification → Create App Password at https://myaccount.google.com/apppasswords
   - **Outlook**: Use App Password (some Microsoft accounts require OAuth - won't work)
   - **IMAP** must be enabled in provider settings
4. **Test Connection** in Settings → Confirm SMTP & IMAP work
5. **Start Exchanging Keys!** 🔑

---

## 🔐 Complete Login & Usage Guide

### Step 1: First Login (or After Lock)
```
┌─────────────────────────────────────────────────────────────┐
│                    QUANTUM SECURE MAIL                       │
├─────────────────────────────────────────────────────────────┤
│  Unlock                                                       │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ Account        [alice@gmail.com              ▼]       │  │
│  │ Password       [••••••••••••••••••••••••••••••••]     │  │
│  │                    [Unlock]                            │  │
│  └───────────────────────────────────────────────────────┘  │
│  [Add another account]                                      │
└─────────────────────────────────────────────────────────────┘
```
- Select your account from dropdown
- Enter your **account password** (decrypts your private keys)
- Click **Unlock** → Keys loaded into memory for session
- **Auto-locks after 15 minutes idle** 🔒

### Step 2: Exchange Keys with a Contact (Required Before Messaging!)

**Both people must have this client installed.**

#### Option A: Email Your Key (Recommended)
```
1. Go to Contacts page
2. Click "Email My Key" 
3. Enter recipient's email address
4. Recipient receives key offer in their inbox
```

#### Option B: Manual File Exchange
```
1. Click "Download .json" on your public key
2. Send file via secure channel (Signal, in person, etc.)
3. Recipient imports via "Import Public Key" in Contacts
```

### Step 3: Verify Fingerprint (CRITICAL! 🔴)
```
┌─────────────────────────────────────────────────────────────┐
│  PENDING KEY OFFER                                           │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ alice@example.com  NEW                                │  │
│  │ Fingerprint: ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456  │  │
│  │ From header matches: ✅ Yes                            │  │
│  │ ☑ I verified this fingerprint with the sender         │  │
│  │ [Accept]  [Accept & Reply with my key]  [Replace]     │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```
**YOU MUST:** Call the person or meet in person → Compare the fingerprint shown above → Tick the checkbox → Click Accept

> ⚠️ **Anyone can email a key claiming to be anyone.** The fingerprint check is what proves it's really them.

### Step 4: Send Encrypted Message
```
┌─────────────────────────────────────────────────────────────┐
│  COMPOSE                                                     │
│  To: [bob@example.com, carol@example.com________________]   │
│  Subject: [Quarterly Report________________________________] │
│  Body:                                                        │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ Please find the Q4 report attached.                   │  │
│  │ Best regards,                                         │  │
│  │ Alice                                                 │  │
│  └───────────────────────────────────────────────────────┘  │
│  Attachments: [Choose Files] 📎 1 file (report.pdf, 2.1 MB)  │
│       [Send Encrypted]                                       │
└─────────────────────────────────────────────────────────────┘
```
- Only works for contacts whose keys you've **accepted**
- Attachments up to **9 MB total** (base64 overhead keeps under 25 MB mail limits)
- You automatically get a copy in your own sent mail

### Step 5: Read Messages
```
┌─────────────────────────────────────────────────────────────┐
│  INBOX                                              [Refresh]│
├─────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────┐  │
│ │ Me                  Quarterly Report    ✅ Verified 📎1 2024-01-15 14:30 │
│ ├───────────────────────────────────────────────────────┤  │
│ │ bob@example.com     Project Update       ⚠ Unverified    2024-01-14 09:12 │
│ ├───────────────────────────────────────────────────────┤  │
│ │ carol@domain.com    Key request          ℹ Key request             │
│ └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

**Verification Badges:**
| Badge | Meaning | Action |
|-------|---------|--------|
| ✅ **Verified** | Both signatures match stored key | Trust content |
| ⚠️ **Unverified sender** | No stored key for sender | Verify & import their key |
| ❌ **Key mismatch** | Different key than stored | **Do not trust** - possible impersonation |
| ❌ **Bad signature** | Signature check failed | **Do not trust** - tampered/forged |
| ⚠️ **Addressed to someone else** | Valid sig but not for you | Possible re-send, be cautious |
| ❌ **Unreadable** | Corrupted/tampered/wrong key | Cannot read |

Click any message to view full content and download attachments.

---

## 💻 CLI Usage (Automation & Power Users)

```bash
# Set environment for automation
export QSE_HOME=~/.qsemail
export QSE_ACCOUNT=alice@example.com
export QSE_PASSWORD=your_account_password
export QSE_MAIL_PASSWORD=your_app_password

# Account management
qse init alice@example.com              # Create account + keys
qse whoami                              # Show address + fingerprint
qse export-pub -o mykey.json            # Share your public key
qse import-pub bob.pub.json             # Add contact (prompts fingerprint verify)
qse contacts                            # List all contacts

# Mail configuration
qse configure-mail \
  --smtp-host smtp.gmail.com --smtp-port 587 --smtp-security starttls \
  --imap-host imap.gmail.com --imap-port 993 --imap-security ssl \
  --username alice@gmail.com

# Messaging
qse send --to bob@example.com --subject "Hello" --body "Hi Bob"
qse send --to bob@example.com --subject "Report" --body-file report.txt --attach chart.pdf
qse inbox                               # List messages with status
qse read 12345-67890                    # Read full message
qse read 12345-67890 --save-attachments ~/Downloads

# Web server
qse web --port 8765
```

### CLI Global Options
| Option | Description |
|--------|-------------|
| `--home PATH` | Data directory (default: `~/.qsemail` or `$QSE_HOME`) |
| `-a, --account ADDR` | Account to use (default: only account) |
| `--transport MODE` | `auto` (default), `local` (test), `mail` (real SMTP/IMAP) |

---

## 📁 Project Structure

```
quantum-secure-email/
├── qsemail/                    # Core package
│   ├── crypto.py               # 🔐 Hybrid PQC: KEM, signatures, AEAD, envelopes
│   ├── keystore.py             # 🔑 Encrypted key storage, contacts, sealed secrets
│   ├── keyexchange.py          # 📧 Key offer email format
│   ├── transport.py            # 📮 SMTP/IMAP + LocalTransport
│   ├── client.py               # 📨 High-level send/receive/key exchange
│   ├── webapp.py               # 🌐 Flask web interface (security hardened)
│   ├── cli.py                  # 💻 Command-line interface
│   ├── templates/              # 🎨 Jinja2 HTML templates
│   └── static/                 # 🎨 CSS + vanilla JS
├── tests/                      # ✅ 68 tests (unit + integration + attacks)
│   ├── test_qsemail.py         # Core crypto, keystore, client
│   ├── test_realmail.py        # Real SMTP/IMAP Alice↔Bob flow
│   └── test_web_security.py    # CSRF, XSS, host header, lockout
├── requirements.txt            # Runtime deps
├── pyproject.toml              # Packaging config
└── README.md                   # This file
```

---

## 📚 Documentation

| Document | Description |
|----------|-------------|
| [PRD.md](Doc/PRD.md) | 📋 Product Requirements Document |
| [DESIGN.md](Doc/DESIGN.md) | 🎨 UI/UX Guidelines & Design System |
| [TECH_STACK.md](Doc/TECH_STACK.md) | 🛠️ Complete Technology Inventory |
| [TASKS.md](Doc/TASKS.md) | 📋 Development Roadmap & Task Tracker |
| [ARCHITECTURE.md](Doc/ARCHITECTURE.md) | 🏗️ System Architecture & Data Flows |
| [DATABASE_SCHEMA.md](Doc/DATABASE_SCHEMA.md) | 📁 File-Based Storage Schema |
| [API_DOCUMENTATION.md](Doc/API_DOCUMENTATION.md) | 📡 Python API, CLI, Web Endpoints |
| [USER_FLOWS.md](Doc/USER_FLOWS.md) | 👤 Complete User Journey Maps |
| [ACCEPTANCE_CRITERIA.md](Doc/ACCEPTANCE_CRITERIA.md) | ✅ Definition of Done & Test Matrix |
| [CHANGELOG.md](CHANGELOG.md) | 📝 Version History |

---

## 🧪 Running Tests

```bash
# All tests (68 tests, ~10 seconds)
python -m pytest -q

# With coverage
python -m pytest --cov=qsemail

# Specific test files
python -m pytest tests/test_qsemail.py -v
python -m pytest tests/test_realmail.py -v    # Requires network (starts local SMTP/IMAP)
python -m pytest tests/test_web_security.py -v
```

**Test Coverage:**
- ✅ **Real protocols**: Two real IMAP servers + SMTP, Alice↔Bob exchange keys, send messages with attachments, reply, read over IMAP
- ✅ **Attacks**: Bit-flipped ciphertext, tampered headers/wrapped keys, impersonation, forged key offers, changed contact keys, non-recipients, re-addressed messages
- ✅ **Web security**: CSRF, host header, XSS escaping, path traversal, session expiry, lockout, cookie flags

---

## ⚠️ Limitations (Current MVP)

| Limitation | Details | Planned Fix |
|------------|---------|-------------|
| **Metadata visible** | From, To, Date, size visible to mail servers | — |
| **No forward secrecy** | Long-term keys open all past mail | v0.3: Per-message prekeys |
| **No key revocation/rotation** | Trust-on-first-use only | v0.4: Revocation certs |
| **Memory wiping** | Python cannot reliably wipe secrets | Documented limitation |
| **pqcrypto audit** | Reference implementations, not independently audited | v1.0: Third-party audit |
| **No OpenPGP/S/MIME interop** | Both sides need this client | v0.4: PQC OpenPGP draft |
| **OAuth providers** | Microsoft accounts requiring OAuth won't work | Use App Passwords |
| **Password loss** | Forgotten account password = lost keys | Export/import keys (v0.2) |

---

## 🛡️ Security Features

- **Localhost only** - Binds to 127.0.0.1, rejects foreign Host headers (DNS rebinding protection)
- **Secure sessions** - HttpOnly, SameSite=Strict cookies, per-session CSRF tokens
- **Strict CSP** - No inline scripts/styles, no caching, frame ancestors denied
- **Safe rendering** - Message text always escaped, attachments download-only, filenames sanitized
- **Session hygiene** - 15-min idle timeout, 5 wrong passwords → 1-min lockout
- **Password sealing** - Mail password encrypted with scrypt + AES-GCM, never in clear
- **No plaintext fallback** - Refuses to send to anyone whose key you haven't accepted

---

## 🗺️ Roadmap

| Version | Focus | Key Features |
|---------|-------|--------------|
| **v0.2** | Hardening & Usability | Search, key backup/restore, QR codes, keyboard shortcuts |
| **v0.3** | Forward Secrecy | Per-message prekeys, double ratchet |
| **v0.4** | Key Management | Rotation, revocation, transparency log |
| **v1.0** | Production Ready | Crypto audit, pen test, packaging, man pages |

See [TASKS.md](TASKS.md) for detailed milestones.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Run tests: `python -m pytest -q`
4. Ensure no security regressions
5. Submit PR with clear description

**Code Style:** Standard Python, type hints throughout, no external formatter required.

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

All dependencies are permissively licensed (BSD, MIT, Apache-2.0).

---

## 🙏 Acknowledgments

- **NIST** for ML-KEM-768 (FIPS 203) and ML-DSA-65 (FIPS 204) standards
- **pqcrypto** project for Python bindings to reference implementations
- **cryptography** library for battle-tested classical primitives
- **Flask** for the minimal, auditable web framework

---

> **Built with 🔬 for the post-quantum future.**  
> *Your keys. Your mail. Quantum safe.*