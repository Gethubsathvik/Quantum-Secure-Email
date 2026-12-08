# Product Requirements Document (PRD) 📋

## Quantum Secure Email - Hybrid Post-Quantum End-to-End Encrypted Email Client 🔐

---

## 1. Product Overview 🎯

**Product Name:** Quantum Secure Email (QSE)
**Version:** 0.1.0 (MVP)
**Type:** Desktop/Web-based Email Client with Hybrid Post-Quantum Cryptography

### Vision Statement 🌟
A real end-to-end encrypted email client that stays secure against attackers with quantum computers. It sends and receives ordinary email through existing mailboxes (Gmail, Outlook, Yahoo, or any SMTP + IMAP server). The provider only ever stores ciphertext.

### Mission 🚀
Enable quantum-resistant email communication using hybrid post-quantum cryptography (X25519 + ML-KEM-768 for key exchange, Ed25519 + ML-DSA-65 for signatures) so messages remain secure even if one algorithm is broken.

---

## 2. Target Users 👥

| User Segment | Description | Needs |
|--------------|-------------|-------|
| **Privacy Advocates** 🔒 | Individuals concerned about long-term email privacy | Harvest-now-decrypt-later protection |
| **Security Professionals** 🛡️ | Cryptographers, security researchers | Verified post-quantum implementations |
| **Enterprises** 🏢 | Organizations with compliance requirements | Future-proof communication |
| **Developers** 💻 | Open-source contributors | Extensible, auditable codebase |

---

## 3. Core Features ⚡

### 3.1 Account Management 🔐
- **FR-001:** Create account with email address and master password (min 8 chars)
- **FR-002:** Generate hybrid identity keys on first run (X25519, Ed25519, ML-KEM-768, ML-DSA-65)
- **FR-003:** Encrypt private keys with scrypt (N=2^15) + AES-256-GCM, file mode 0600
- **FR-004:** Store sealed mail provider password (app password) under account password
- **FR-005:** Support multiple accounts per installation

### 3.2 Key Exchange & Contacts 🔑
- **FR-006:** Send public key offer via email with fingerprint
- **FR-007:** Receive and parse key offers from incoming email
- **FR-008:** Fingerprint verification (SHA3-256 over address + 4 public keys)
- **FR-009:** Trust-on-first-use with manual fingerprint comparison (out-of-band)
- **FR-010:** Key change detection with explicit warning and force-replace option
- **FR-011:** Import public key from file/JSON with verification checkbox

### 3.3 Message Encryption & Sending 📧
- **FR-012:** Sign-then-encrypt message flow
- **FR-013:** Hybrid signatures: Ed25519 + ML-DSA-65 (BOTH must verify)
- **FR-014:** Per-message random AES-256-GCM content key
- **FR-015:** Per-recipient key wrapping via hybrid KEM (X25519 + ML-KEM-768)
- **FR-016:** Attachments up to 9 MB total (base64 overhead ~2.4x keeps under 25 MB mail limits)
- **FR-017:** Refuse to send to recipients without accepted public key (no plaintext fallback)
- **FR-018:** Include sender in recipients for sent-mail readability

### 3.4 Message Receiving & Decryption 📨
- **FR-019:** Fetch messages via IMAP (UIDVALIDITY-safe caching)
- **FR-020:** Decrypt and verify hybrid signatures
- **FR-021:** Display verification status badges:
  - ✅ Verified (both signatures match stored key)
  - ⚠️ Unverified sender (no stored key)
  - ❌ Key mismatch (different key than stored)
  - ❌ Bad signature (forged/altered)
  - ⚠️ Addressed to someone else (re-send)
  - ❌ Unreadable (corrupted/tampered)
- **FR-022:** Download-only attachments with sanitized filenames

### 3.5 Web Interface 🌐
- **FR-023:** Local Flask server on 127.0.0.1:8765
- **FR-024:** Session management with 15-min idle timeout
- **FR-025:** CSRF protection on all POST requests
- **FR-026:** Strict CSP (no inline scripts/styles), HttpOnly SameSite=Strict cookies
- **FR-027:** DNS rebinding protection (reject non-local Host headers)
- **FR-028:** 5 failed passwords → 1-minute lockout

### 3.6 Transport & Providers 📮
- **FR-029:** SMTP/IMAP with STARTTLS/SSL
- **FR-030:** Provider presets: Gmail, Outlook, Yahoo, Custom
- **FR-031:** Connection test in Settings
- **FR-032:** Local folder-based transport for testing/offline

### 3.7 CLI Interface 💻
- **FR-033:** Commands: init, whoami, export-pub, import-pub, contacts, send, inbox, read, configure-mail, web

---

## 4. Non-Functional Requirements 📊

| Category | Requirement |
|----------|-------------|
| **Security** 🔒 | Private keys never leave process memory; locked after idle timeout |
| **Security** 🔒 | No plaintext fallback - refuse unencrypted send |
| **Security** 🔒 | scrypt N=2^15 for key derivation (configurable) |
| **Performance** ⚡ | IMAP caching by UIDVALIDITY+UID (single network fetch per message) |
| **Usability** 👤 | Fingerprint comparison via phone/in-person (human-verifiable) |
| **Compatibility** 🔧 | Python 3.10+, works with standard SMTP/IMAP servers |
| **Portability** 📦 | Data in ~/.qsemail (override with QSE_HOME or --home) |
| **Testability** ✅ | 68 automated tests including real protocol tests |

---

## 5. Constraints & Limitations ⚠️

| Limitation | Description |
|------------|-------------|
| **Metadata visibility** 👁️ | From, To, Date, size visible to mail servers (subject hidden) |
| **No forward secrecy** 🔓 | Long-term keys open all past mail; prekeys planned |
| **No key revocation/rotation** 🔄 | Trust-on-first-use only |
| **Memory wiping** 🧠 | Python cannot reliably wipe secrets from memory |
| **pqcrypto audit** 📝 | Binding to reference implementations, not independently audited |
| **Interoperability** 🔗 | Not compatible with OpenPGP/S/MIME; both sides need QSE |
| **OAuth providers** 🔐 | Microsoft accounts requiring OAuth won't work |
| **Password loss** 💥 | Forgotten account password = lost keys |

---

## 6. Success Metrics 📈

- ✅ All 68 tests pass
- ✅ Real protocol test: Alice ↔ Bob exchange keys, send messages with attachments via real SMTP/IMAP
- ✅ Attack tests pass: bit-flipping, tampering, impersonation, forged keys
- ✅ Web security tests pass: CSRF, host header, XSS, path traversal, session expiry, lockout
- ✅ Mail server only receives ciphertext (verified in tests)

---

## 7. Out of Scope (v0.1.0) 🚫

- Forward secrecy with per-message prekeys
- Automatic key discovery via transparency log
- Key rotation and revocation
- OpenPGP post-quantum interoperability
- BB84 quantum key distribution simulation
- Mobile apps 📱
- Browser extension 🧩
- Multi-device sync 🔄
- Hardware security module (HSM) support 🔐

---

## 8. Dependencies 📦

| Package | Version | Purpose |
|---------|---------|---------|
| cryptography | >=42 | Classical crypto (X25519, Ed25519, AES-GCM, HKDF, scrypt) |
| pqcrypto | >=1.0.0 | Post-quantum crypto (ML-KEM-768, ML-DSA-65) |
| flask | >=3 | Web framework |
| pytest | >=8 | Testing (dev) |
| aiosmtpd | >=1.4 | SMTP test server (dev) |
| pymap | >=0.36 | IMAP test server (dev) |