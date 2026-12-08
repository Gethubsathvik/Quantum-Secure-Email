# Acceptance Criteria - Definition of Done ✅

## Quantum Secure Email - Verification Standards for Each Feature

---

## 1. Acceptance Criteria Framework 📋

### 1.1 Criteria Levels 📊
| Level | Scope | When Applied |
|-------|-------|--------------|
| **Unit** | Single function/class | Every PR, CI run |
| **Integration** | Module interactions | Every PR, CI run |
| **End-to-End** | Full user flows | Release candidate |
| **Security** | Threat model coverage | Security review, release |
| **Usability** | UX requirements | Design review, release |

### 1.2 Definition of Done (Per Feature) ✅
A feature is **DONE** when:
- [ ] All unit tests pass
- [ ] Integration tests pass
- [ ] Security review complete (for crypto/auth features)
- [ ] Documentation updated (README, API docs, user guide)
- [ ] No critical/high severity issues open
- [ ] Code reviewed by maintainer
- [ ] Changelog entry added

---

## 2. Cryptography Acceptance Criteria 🔐

### 2.1 Hybrid Key Exchange (X25519 + ML-KEM-768) 🔑
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CRY-001 | `generate_identity()` produces valid keypairs for all 4 algorithms | Unit test: key lengths, validation | ✅ |
| CRY-002 | X25519 shared secret matches between parties | Unit test: Alice/Bob key exchange | ✅ |
| CRY-003 | ML-KEM-768 encaps/decaps produces same shared secret | Unit test: NIST KAT vectors | ✅ |
| CRY-004 | HKDF combines both secrets with proper binding | Unit test: verify info parameter includes all public values | ✅ |
| CRY-005 | Different recipients get different wrapped keys | Unit test: envelope.recipients[] unique per fp | ✅ |
| CRY-006 | Key wrapping uses AES-GCM with unique nonce | Unit test: nonce length 12, unique per recipient | ✅ |
| CRY-007 | Wrapped CEK includes recipient fingerprint in AAD | Unit test: AAD = header + fp | ✅ |

### 2.2 Hybrid Signatures (Ed25519 + ML-DSA-65) ✍️
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CRY-010 | Both signatures generated for every message | Unit test: envelope has both sigs | ✅ |
| CRY-011 | Ed25519 verification uses correct context | Unit test: SIG_CONTEXT + "\x00" + payload | ✅ |
| CRY-012 | ML-DSA-65 verification uses correct context | Unit test: context=SIG_CONTEXT | ✅ |
| CRY-013 | Message rejected if either signature invalid | Integration: tamper sig → invalid-signature | ✅ |
| CRY-014 | Message rejected if signatures don't match stored key | Integration: key mismatch → sender-key-mismatch | ✅ |
| CRY-015 | Signing includes all header fields in payload | Unit test: signed.to, signed.from, etc. | ✅ |

### 2.3 Content Encryption (AES-256-GCM) 🔒
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CRY-020 | Per-message random CEK (32 bytes) | Unit test: os.urandom(32) called | ✅ |
| CRY-021 | Payload encrypted with AES-GCM | Unit test: ciphertext decrypts | ✅ |
| CRY-022 | Header bound as AAD to ciphertext | Unit test: modify header → decrypt fails | ✅ |
| CRY-023 | Nonce unique per message (12 bytes) | Unit test: os.urandom(12) | ✅ |
| CRY-024 | Attachments encrypted with same CEK | Unit test: attachment data in payload | ✅ |

### 2.4 Key Storage (scrypt + AES-GCM) 🗝️
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CRY-030 | Private keys encrypted with scrypt(N=32768) | Unit test: kdf params in keyfile | ✅ |
| CRY-031 | File permissions 0600 enforced | Unit test: os.stat().st_mode & 0o777 == 0o600 | ✅ |
| CRY-032 | Wrong password raises KeystoreError | Unit test: load with wrong pw | ✅ |
| CRY-033 | Salt unique per encryption | Unit test: 16 random bytes | ✅ |
| CRY-034 | AAD binds to account address | Unit test: different address → decrypt fails | ✅ |
| CRY-035 | Mail password sealed with separate AAD | Unit test: mailpw.enc uses different AAD | ✅ |

### 2.5 Fingerprint Verification 🔍
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CRY-040 | SHA3-256 over address + 4 public keys | Unit test: deterministic, length 64 | ✅ |
| CRY-041 | Short fingerprint format (8 groups of 4) | Unit test: "ABCD-EFGH-..." | ✅ |
| CRY-042 | Fingerprint changes if any key changes | Unit test: modify key → different fp | ✅ |
| CRY-043 | Constant-time comparison for fp check | Code review: hmac.compare_digest or secrets.compare_digest | ✅ |

---

## 3. Key Exchange Acceptance Criteria 🔄

### 3.1 Key Offer Email 📧
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| KEX-001 | Email contains public bundle as attachment | Unit test: parse_key_offer() recovers bundle | ✅ |
| KEX-002 | Attachment filename = "publickey.qsk" | Unit test: get_filename() | ✅ |
| KEX-003 | X-QS-Email header = "key" | Unit test: header check | ✅ |
| KEX-004 | Body includes fingerprint and warning | Unit test: text contains fp, warning | ✅ |
| KEX-005 | From address matches bundle address | Unit test: parse returns both | ✅ |

### 3.2 Contact Management 👥
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| KEX-010 | add_contact() stores bundle + fingerprint + timestamp | Unit test: contacts/*.json content | ✅ |
| KEX-011 | Duplicate key (same fp) returns "unchanged" | Unit test: add same twice | ✅ |
| KEX-012 | Changed key raises KeyChangedError | Unit test: add different fp | ✅ |
| KEX-013 | Force flag bypasses key change check | Unit test: add_contact(bundle, force=True) | ✅ |
| KEX-014 | list_contacts() returns all stored bundles | Unit test: multiple contacts | ✅ |
| KEX-015 | get_contact() returns None for unknown | Unit test: missing address | ✅ |

---

## 4. Transport Acceptance Criteria 📮

### 4.1 SMTP Transport 📤
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| TRN-001 | STARTTLS upgrade on port 587 | Integration: aiosmtpd with STARTTLS | ✅ |
| TRN-002 | Implicit SSL on port 465 | Integration: aiosmtpd with SSL | ✅ |
| TRN-003 | Authentication with username + app password | Integration: login succeeds | ✅ |
| TRN-004 | sendmail() called with correct envelope | Unit test: mock SMTP | ✅ |
| TRN-005 | Connection timeout 30s | Code review: timeout=30 | ✅ |

### 4.2 IMAP Transport 📥
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| TRN-010 | SSL on port 993 | Integration: pymap with SSL | ✅ |
| TRN-011 | UIDVALIDITY tracked for cache invalidation | Integration: reset mailbox → re-fetch | ✅ |
| TRN-012 | SEARCH HEADER X-QS-Email filters correctly | Integration: only QSE messages returned | ✅ |
| TRN-013 | fetch_many() uses single connection | Code review: one _imap() call | ✅ |
| TRN-014 | Cache keyed by UIDVALIDITY-UID | Unit test: cache filename format | ✅ |
| TRN-015 | Cache files mode 0600 | Unit test: os.stat cache file | ✅ |

### 4.3 Provider Presets ⚙️
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| TRN-020 | Gmail preset has correct host/port/security | Unit test: PROVIDERS["gmail"] | ✅ |
| TRN-021 | Outlook preset has correct host/port/security | Unit test: PROVIDERS["outlook"] | ✅ |
| TRN-022 | Yahoo preset has correct host/port/security | Unit test: PROVIDERS["yahoo"] | ✅ |
| TRN-023 | Custom allows manual entry | Integration: setup page custom | ✅ |

---

## 5. Client (High-Level) Acceptance Criteria 📦

### 5.1 Send Message 📤
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CLI-001 | Refuses send if any recipient missing key | Unit test: QSEError raised | ✅ |
| CLI-002 | Includes sender in recipients (sent mail readable) | Unit test: envelope.recipients includes sender fp | ✅ |
| CLI-003 | Attachments size limit 9 MB enforced | Unit test: >9MB raises QSEError | ✅ |
| CLI-004 | Message-ID unique per send | Unit test: 16 random bytes | ✅ |
| CLI-005 | Real subject hidden, stub subject used | Unit test: email subject = "[QSE] Encrypted message" | ✅ |

### 5.2 Receive & Decrypt 📥
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CLI-010 | Inbox returns messages newest first | Unit test: reversed() applied | ✅ |
| CLI-011 | Key offers parsed and separated | Unit test: kind="key" entries | ✅ |
| CLI-012 | Decryption fails gracefully for non-recipient | Unit test: DecryptionError raised | ✅ |
| CLI-013 | Verification status correctly computed | Integration: all 6 statuses tested | ✅ |
| CLI-014 | Attachments downloadable with safe filenames | Unit test: safe_filename() sanitizes | ✅ |

### 5.3 LocalTransport (Testing) 🧪
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CLI-020 | Send writes to recipient inbox | Integration: test_realmail.py | ✅ |
| CLI-021 | List_ids returns filenames | Unit test: sorted glob | ✅ |
| CLI-022 | Fetch reads correct file | Unit test: read by name | ✅ |

---

## 6. Web UI Acceptance Criteria 🌐

### 6.1 Authentication & Session 🔐
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| WEB-001 | Binds to 127.0.0.1 only | Integration: netstat -an | ✅ |
| WEB-002 | Rejects non-local Host headers | Integration: curl -H "Host: evil.com" → 400 | ✅ |
| WEB-003 | Session cookie HttpOnly, SameSite=Strict | Integration: check cookie flags | ✅ |
| WEB-004 | CSRF token required on all POST | Integration: POST without csrf → 400 | ✅ |
| WEB-005 | Idle timeout 15 minutes destroys session | Integration: wait 15m → redirect login | ✅ |
| WEB-006 | 5 failed logins → 60s lockout | Integration: 5 wrong → lockout | ✅ |
| WEB-007 | Private keys only in memory during session | Code review: identity in Session dataclass | ✅ |
| WEB-008 | Logout destroys session, creates new | Integration: POST /logout → new sid | ✅ |

### 6.2 Security Headers 🛡️
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| WEB-010 | CSP: no inline scripts/styles | Integration: curl -I check headers | ✅ |
| WEB-011 | X-Content-Type-Options: nosniff | Integration: check header | ✅ |
| WEB-012 | Referrer-Policy: no-referrer | Integration: check header | ✅ |
| WEB-013 | X-Frame-Options: DENY | Integration: check header | ✅ |
| WEB-014 | Cache-Control: no-store | Integration: check header | ✅ |

### 6.3 Pages & Functionality 📄
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| WEB-020 | /setup creates account + keys + config | Integration: test_realmail.py | ✅ |
| WEB-021 | /login unlocks existing account | Integration: test_web_security.py | ✅ |
| WEB-022 | /inbox shows messages with status badges | Integration: manual + test | ✅ |
| WEB-023 | /message shows decrypted body + status | Integration: manual + test | ✅ |
| WEB-024 | /compose validates recipient keys | Integration: missing key → error | ✅ |
| WEB-025 | /contacts shows pending offers with state | Integration: test_web_security.py | ✅ |
| WEB-026 | Key accept requires verification checkbox | Integration: unchecked → error | ✅ |
| WEB-027 | Key accept & reply sends key back | Integration: reply=yes → send_key_offer | ✅ |
| WEB-028 | /key.json downloads public bundle | Integration: check Content-Disposition | ✅ |
| WEB-029 | /settings test connection works | Integration: manual + test | ✅ |
| WEB-030 | /settings save updates config + reseals mailpw | Integration: manual + test | ✅ |

### 6.4 Message Rendering Safety 🔒
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| WEB-040 | Body rendered as escaped plain text | Integration: <script> in body → escaped | ✅ |
| WEB-041 | Attachments download-only (no inline view) | Integration: attachment link → download | ✅ |
| WEB-042 | Filenames sanitized (no path traversal) | Integration: ../../../etc/passwd → safe | ✅ |

---

## 7. CLI Acceptance Criteria 💻

### 7.1 Commands 📋
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CLI-100 | `init` creates account + keys | Integration: test_qsemail.py | ✅ |
| CLI-101 | `whoami` shows address + fingerprint | Integration: manual | ✅ |
| CLI-102 | `export-pub` outputs valid JSON | Integration: pipe to import-pub | ✅ |
| CLI-103 | `import-pub` verifies fingerprint prompt | Integration: test_qsemail.py | ✅ |
| CLI-104 | `contacts` lists all with fingerprints | Integration: manual | ✅ |
| CLI-105 | `send` encrypts and sends via transport | Integration: test_realmail.py | ✅ |
| CLI-106 | `inbox` decrypts and shows status | Integration: test_realmail.py | ✅ |
| CLI-107 | `read` shows full message + attachments | Integration: test_realmail.py | ✅ |
| CLI-108 | `configure-mail` saves transport.json | Integration: manual | ✅ |
| CLI-109 | `web` starts Flask server | Integration: manual | ✅ |

### 7.2 Global Options ⚙️
| ID | Criterion | Test Method | Status |
|----|-----------|-------------|--------|
| CLI-120 | `--home` overrides data directory | Integration: QSE_HOME env | ✅ |
| CLI-121 | `--account` selects account | Integration: multiple accounts | ✅ |
| CLI-122 | `--transport auto|local|mail` works | Integration: test with LocalTransport | ✅ |
| CLI-123 | Env vars QSE_PASSWORD, QSE_MAIL_PASSWORD work | Integration: automation test | ✅ |

---

## 8. End-to-End Integration Tests 🧪

### 8.1 Real Protocol Test (test_realmail.py) 📮
| ID | Scenario | Verification |
|----|----------|--------------|
| E2E-001 | Alice creates account, configures mail | Account exists, transport.json saved |
| E2E-002 | Bob creates account, configures mail | Account exists, transport.json saved |
| E2E-003 | Alice sends key offer to Bob via SMTP | Bob receives in IMAP inbox |
| E2E-004 | Bob accepts key, verifies fingerprint | Bob's contacts has Alice's bundle |
| E2E-005 | Bob replies with his key | Alice receives key offer |
| E2E-006 | Alice accepts Bob's key | Alice's contacts has Bob's bundle |
| E2E-007 | Alice sends encrypted message to Bob | Bob receives, decrypts, status=valid |
| E2E-008 | Bob replies with attachment | Alice receives, decrypts, saves attachment |
| E2E-009 | Mail server only sees ciphertext | Check raw emails: no plaintext subject/body |
| E2E-010 | Multiple messages, inbox order correct | Newest first, all decrypt |

### 8.2 Attack Tests (test_realmail.py + test_web_security.py) ⚔️
| ID | Attack | Expected Result |
|----|--------|-----------------|
| ATK-001 | Bit-flip ciphertext | DecryptionError |
| ATK-002 | Tamper envelope headers | DecryptionError or invalid-signature |
| ATK-003 | Tamper wrapped CEK | DecryptionError |
| ATK-004 | Impersonate sender (different key) | sender-key-mismatch |
| ATK-005 | Forge key offer | User must verify fingerprint |
| ATK-006 | Change contact key | KeyChangedError on accept |
| ATK-007 | Send to non-recipient | DecryptionError |
| ATK-008 | Re-address message | recipient-mismatch |
| ATK-009 | CSRF attack on web | 400 Bad Request |
| ATK-010 | Host header injection | 400 Bad Request |
| ATK-011 | XSS in message body | Escaped, not executed |
| ATK-012 | Path traversal in attachment | Sanitized filename |
| ATK-013 | Session fixation | New session on login |
| ATK-014 | Session idle timeout | Auto-lock after 15min |
| ATK-015 | Brute force password | Lockout after 5 attempts |

---

## 9. Performance Criteria ⚡

| ID | Metric | Target | Measurement |
|----|--------|--------|-------------|
| PERF-001 | Key generation | < 2 seconds | `generate_identity()` |
| PERF-002 | Encrypt message (no attachments) | < 100ms | `encrypt_message()` |
| PERF-003 | Decrypt message | < 100ms | `decrypt_message()` |
| PERF-004 | IMAP fetch (cached) | < 10ms | `fetch()` from cache |
| PERF-005 | IMAP fetch (network) | < 5 seconds | `fetch()` cold |
| PERF-006 | Web page render | < 200ms | Flask template render |
| PERF-007 | Startup time (web) | < 3 seconds | `python -m qsemail web` |
| PERF-008 | Memory usage (idle) | < 50 MB | RSS after startup |

---

## 10. Usability Criteria 👤

| ID | Criterion | Verification |
|----|-----------|--------------|
| USAB-001 | Setup completes in < 5 minutes | New user test |
| USAB-002 | Key exchange understood without docs | User study: "verify fingerprint by phone" |
| USAB-003 | Verification status clear at glance | Badge colors: green/yellow/red |
| USAB-004 | Error messages actionable | "No public key for X. Open Contacts..." |
| USAB-005 | Dark/light mode works | OS preference detected |
| USAB-006 | Keyboard navigable | Tab through all elements |
| USAB-007 | Screen reader compatible | NVDA/VoiceOver test |

---

## 11. Documentation Criteria 📚

| ID | Document | Required Sections |
|----|----------|-------------------|
| DOC-001 | README.md | Install, setup, send/receive, security, limitations |
| DOC-002 | PRD.md | Requirements, features, constraints, metrics |
| DOC-003 | DESIGN.md | Colors, components, pages, accessibility |
| DOC-004 | TECH_STACK.md | All deps, versions, licenses, supply chain |
| DOC-005 | ARCHITECTURE.md | Components, data flows, security, deployment |
| DOC-006 | DATABASE_SCHEMA.md | File formats, permissions, migration |
| DOC-007 | API_DOCUMENTATION.md | Python API, CLI, web endpoints, envelope format |
| DOC-008 | USER_FLOWS.md | All journeys, decisions, error recovery |
| DOC-009 | ACCEPTANCE_CRITERIA.md | This document |
| DOC-010 | CHANGELOG.md | Per version: added, changed, fixed, security |

---

## 12. Release Gate Checklist (Per Version) ✅

### 12.1 Pre-Release 📋
- [ ] All unit tests pass (`python -m pytest -q`)
- [ ] All integration tests pass (including realmail)
- [ ] All attack tests pass
- [ ] No new security warnings (`pip audit`)
- [ ] Version bumped in `pyproject.toml` and `qsemail/__init__.py`
- [ ] CHANGELOG.md updated
- [ ] All documentation updated
- [ ] README examples tested manually

### 12.2 Release 🚀
- [ ] Tag created: `git tag v0.x.y`
- [ ] Build: `python -m build`
- [ ] Test install: `pip install dist/qsemail-0.x.y.tar.gz`
- [ ] Smoke test: `qse --help`, `qse web --port 8765`
- [ ] Publish to PyPI (if applicable)
- [ ] GitHub Release with artifacts

### 12.3 Post-Release 📢
- [ ] Monitor issues for regressions
- [ ] Update docs site (if any)
- [ ] Announce to users

---

## 13. Security-Specific Gates 🔒

| Gate | Requirement | Evidence |
|------|-------------|----------|
| **Crypto Review** | All crypto changes reviewed by 2nd person | PR approval |
| **Dependency Audit** | `pip audit` clean | CI artifact |
| **Threat Model** | New features analyzed against threat model | Design doc |
| **Penetration Test** | Web UI tested for OWASP Top 10 | External or internal |
| **Key Handling** | Private keys never logged, never in URLs | Code review |
| **Memory Safety** | Best-effort wiping documented | Limitation noted |

---

## 14. Traceability Matrix 🔗

| Requirement (PRD) | Test Coverage | Documentation |
|-------------------|---------------|---------------|
| FR-001 Account creation | test_qsemail.py::test_init | README, USER_FLOWS |
| FR-002 Key generation | test_qsemail.py::test_crypto | ARCHITECTURE, API_DOCS |
| FR-003 Key encryption | test_qsemail.py::test_keystore | DATABASE_SCHEMA |
| FR-006 Send key offer | test_realmail.py | USER_FLOWS, API_DOCS |
| FR-008 Fingerprint verify | test_realmail.py::test_key_exchange | USER_FLOWS |
| FR-012 Sign-then-encrypt | test_qsemail.py::test_encrypt_decrypt | ARCHITECTURE |
| FR-013 Dual signatures | test_qsemail.py::test_signatures | CRY-010..015 |
| FR-015 Per-recipient wrap | test_qsemail.py::test_envelope | CRY-005..007 |
| FR-017 Refuse unencrypted | test_qsemail.py::test_send_no_key | CLI-001 |
| FR-019 IMAP caching | test_realmail.py::test_cache | TRN-010..015 |
| FR-021 Verification badges | test_web_security.py::test_status | WEB-022, DESIGN |
| FR-023 Flask on localhost | test_web_security.py::test_host | WEB-001 |
| FR-024 CSRF protection | test_web_security.py::test_csrf | WEB-004 |
| FR-025 CSP headers | test_web_security.py::test_csp | WEB-010 |
| FR-026 XSS escaping | test_web_security.py::test_xss | WEB-040 |
| FR-027 Idle timeout | test_web_security.py::test_idle | WEB-005 |
| FR-028 Brute force lockout | test_web_security.py::test_lockout | WEB-006 |
| FR-029 Provider presets | test_qsemail.py::test_providers | TRN-020..023 |
| FR-033 CLI commands | test_qsemail.py::test_cli | CLI-100..109 |

---

## 15. Known Gaps (Not Yet Verified) ⚠️

| Area | Gap | Planned |
|------|-----|---------|
| Gmail/Outlook/Yahoo live | No real account testing | M1: documented testing |
| TLS certificate validation | Tests use plain localhost | M1: add test with real certs |
| Microsoft OAuth accounts | Not supported | M1: document limitation |
| Forward secrecy | Not implemented | M2: per-message prekeys |
| Key revocation | Not implemented | M3: revocation certs |
| pqcrypto audit | Reference impl only | M4: third-party audit |
| Memory wiping | Python cannot guarantee | Documented limitation |
| Multi-device sync | Not implemented | M1: export/import keys |

---

## 16. Sign-Off Template ✍️

```
Version: 0.1.0
Date: 2026-12-08

Release Manager: _________________
Security Review: _________________
QA Lead: _________________

All criteria met: ☐ Yes  ☐ No (see exceptions)

Exceptions:
1. ________________________________________
2. ________________________________________

Approved for release: ☐ Yes  ☐ No
```