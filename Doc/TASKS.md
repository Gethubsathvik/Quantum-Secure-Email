# Development Roadmap & Task Tracker 📋

## Quantum Secure Email - Milestone-Based Development Plan

---

## 1. Milestone Overview 🗺️

| Milestone | Target | Theme | Status |
|-----------|--------|-------|--------|
| **M0** | ✅ Done | Foundation & MVP | **Complete** |
| **M1** | v0.2 | Hardening & Usability | 📋 Planned |
| **M2** | v0.3 | Forward Secrecy | 📋 Planned |
| **M3** | v0.4 | Key Management | 📋 Planned |
| **M4** | v1.0 | Production Ready | 📋 Planned |

---

## 2. M0 - Foundation & MVP (COMPLETED ✅) 🏗️

### 2.1 Cryptography Core (`qsemail/crypto.py`) 🔐
- [x] Hybrid KEM: X25519 + ML-KEM-768 with HKDF-SHA256
- [x] Hybrid Signatures: Ed25519 + ML-DSA-65 (both required)
- [x] AES-256-GCM content encryption with per-message keys
- [x] Per-recipient key wrapping (ephemeral X25519 + ML-KEM)
- [x] Envelope format v1 with versioning
- [x] Fingerprint: SHA3-256 over address + 4 public keys
- [x] Canonical JSON serialization for signing/AAD

### 2.2 Key Storage (`qsemail/keystore.py`) 🗝️
- [x] Account creation with password (scrypt N=2^15)
- [x] Private key encryption: scrypt + AES-256-GCM (mode 0600)
- [x] Public bundle export/import (JSON)
- [x] Trust-on-first-use contacts with fingerprint pinning
- [x] Key change detection with force-replace
- [x] Sealed secrets (mail password) under account password
- [x] Multi-account support

### 2.3 Key Exchange (`qsemail/keyexchange.py`) 🔄
- [x] Public key offer email (RFC 5322 + attachment)
- [x] Parse key offers from incoming email
- [x] Fingerprint display for out-of-band verification

### 2.4 Transport Layer (`qsemail/transport.py`) 📮
- [x] SMTP/IMAP with STARTTLS/SSL
- [x] Provider presets: Gmail, Outlook, Yahoo, Custom
- [x] IMAP caching by UIDVALIDITY+UID (single fetch)
- [x] Connection test (SMTP + IMAP)
- [x] LocalTransport for testing/offline

### 2.5 High-Level Client (`qsemail/client.py`) 📦
- [x] Build RFC 5322 email with encrypted envelope
- [x] Extract envelope from received email
- [x] Send encrypted messages (refuse if no recipient key)
- [x] Inbox listing with decryption & verification
- [x] Key offer send/receive/accept
- [x] Attachment handling (sanitized filenames)

### 2.6 Web Interface (`qsemail/webapp.py`) 🌐
- [x] Flask app on 127.0.0.1:8765
- [x] Session management (15-min idle timeout)
- [x] CSRF protection on all POST
- [x] Host header validation (DNS rebinding protection)
- [x] Security headers (CSP, HSTS, etc.)
- [x] Login/Unlock with 5-attempt lockout
- [x] Pages: Setup, Inbox, Message, Compose, Contacts, Settings
- [x] Account creation wizard with provider presets
- [x] Key exchange UI with verification checkboxes
- [x] Attachment download only

### 2.7 CLI (`qsemail/cli.py`) 💻
- [x] `init` - Create account
- [x] `whoami` - Show address + fingerprint
- [x] `export-pub` / `import-pub` - Key management
- [x] `contacts` - List contacts
- [x] `send` - Encrypt & send message
- [x] `inbox` / `read` - Receive & decrypt
- [x] `configure-mail` - SMTP/IMAP setup
- [x] `web` - Start web server

### 2.8 Testing (68 Tests) 🧪
- [x] Unit: Crypto, keystore, keyexchange, client, transport
- [x] Integration: Real SMTP/IMAP (aiosmtpd + pymap)
- [x] Alice↔Bob full flow: keys, messages, attachments, replies
- [x] Attacks: Bit-flip, tampering, impersonation, forged keys
- [x] Web security: CSRF, host header, XSS, path traversal, lockout

### 2.9 Packaging 📦
- [x] `pyproject.toml` with setuptools
- [x] Console script `qse`
- [x] Package data: templates + static
- [x] `pip install -e .` and `pip install .` work

---

## 3. M1 - Hardening & Usability (v0.2) 📋 🛡️

### 3.1 Security Hardening 🔒
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Audit `pqcrypto` usage for side-channels | High | M | Consider constant-time comparisons |
| Add rate limiting on key offer acceptance | Medium | S | Prevent spam key offers |
| Implement secure memory wiping (best effort) | Medium | M | Use `cryptography.hazmat.primitives.zeroize` |
| Add audit logging for security events | Low | M | Key imports, sends, failures |
| Content-Security-Policy: add nonce for inline scripts | Low | S | If any inline JS needed later |

### 3.2 Usability Improvements ✨
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Search inbox (client-side filter) | High | S | Filter by sender, subject, date |
| Message threading (group by subject/In-Reply-To) | Medium | M | Parse References header |
| Keyboard shortcuts (j/k navigation, r reply, c compose) | Medium | S | Power user feature |
| Drag-drop attachments in Compose | High | S | Better UX than file input |
| Copy fingerprint button (one-click) | High | S | Reduce manual errors |
| QR code for fingerprint (mobile verification) | Low | M | Optional convenience |

### 3.3 Provider & Compatibility 🔧
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Test Gmail/OAuth (document limitations) | High | M | Many corp accounts need OAuth |
| Add iCloud, Fastmail, Proton presets | Medium | S | Popular providers |
| Auto-detect provider from email domain | Medium | S | MX lookup heuristic |
| STARTTLS certificate validation options | Low | M | Custom CA, pinning |

### 3.4 CLI Enhancements 💻
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| `qse config` - view/edit settings | Medium | S | Wrapper for transport.json |
| `qse export-key` - backup private keys (encrypted) | High | M | Disaster recovery |
| `qse import-key` - restore from backup | High | M | Paired with export |
| Shell completions (bash/zsh/fish) | Low | S | `argcomplete` or manual |

---

## 4. M2 - Forward Secrecy (v0.3) 📋 🔐

### 4.1 Per-Message Prekeys (Core Feature) 🔑
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Design prekey bundle format (signed, rotating) | Critical | L | 10-100 prekeys per user |
| Prekey generation & storage | Critical | M | Encrypted like identity keys |
| Prekey distribution (key server or in-band) | Critical | L | Transparency log or email |
| Sender prekey selection & consumption | Critical | M | One-time use, delete after |
| Receiver prekey management (replenish) | Critical | M | Background task |
| Fallback to long-term keys (transition) | High | M | Graceful degradation |

### 4.2 Protocol Changes 📝
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Envelope v2 format with prekey IDs | Critical | M | Version negotiation |
| Double ratchet or similar for session keys | Medium | L | Signal-style if needed |
| Prekey signature verification | Critical | M | Prevent prekey substitution |

### 4.3 Storage & Sync 💾
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Prekey database (SQLite or JSON) | High | M | Replace/add to contacts dir |
| Prekey sync across devices (future) | Low | L | Encrypted sync protocol |

---

## 5. M3 - Key Management (v0.4) 📋 🗝️

### 5.1 Key Rotation & Revocation 🔄
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Key rotation workflow (generate new, migrate) | High | L | User-initiated |
| Revocation certificates (signed, published) | High | L | Transparency log or email |
| Revocation checking on receive | High | M | Cache revocations |
| Expiry dates on keys | Medium | M | Optional, policy-driven |

### 5.2 Advanced Contact Management 👥
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Contact groups / mailing lists | Medium | M | Encrypt to multiple |
| Key expiration warnings | Medium | S | UI notification |
| Automatic key refresh (if key server) | Low | L | Background |

### 5.3 Transparency Log (Optional) 📋
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Design log format (Merkle tree) | Low | L | Certificate Transparency style |
| Log client (submit, verify, monitor) | Low | L | Optional component |
| Gossip protocol for log consistency | Low | XL | Advanced |

---

## 6. M4 - Production Ready (v1.0) 📋 🚀

### 6.1 Audits & Compliance 🏛️
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Third-party crypto audit | Critical | XL | Budget ~$50-100k |
| Penetration test (web + protocol) | Critical | L | Professional firm |
| FIPS 140-3 validation (if required) | Medium | XL | For gov/enterprise |
| SBOM generation & vulnerability scanning | High | M | CI/CD integration |

### 6.2 Reliability & Operations ⚙️
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Structured logging (JSON) | High | M | `structlog` or stdlib |
| Metrics / health endpoint | Medium | S | Prometheus format |
| Graceful shutdown (drain connections) | Medium | S | SIGTERM handling |
| Backup/restore tooling | High | M | User-facing CLI |

### 6.3 Documentation & Distribution 📚
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| Man pages for CLI | Medium | S | `man qse` |
| Desktop entry (.desktop file) | Low | S | Linux integration |
| Windows installer (MSI) | Medium | L | `cx_Freeze` or `pyinstaller` |
| macOS notarized app bundle | Medium | L | `py2app` + codesign |
| Docker image (headless CLI) | Low | M | CI/CD artifact |

### 6.4 Interoperability 🔗
| Task | Priority | Effort | Notes |
|------|----------|--------|-------|
| OpenPGP PQC draft interop (ML-KEM/ML-DSA) | Medium | L | IETF draft |
| S/MIME PQC profile | Low | L | If standardized |
| Import/export OpenPGP keys (classical) | Low | M | Migration aid |

---

## 7. Ongoing / Maintenance 🔄 🔧

| Area | Frequency | Tasks |
|------|-----------|-------|
| **Dependencies** | Monthly | `pip audit`, update patch versions |
| **Security** | Per release | CVE monitoring, pqcrypto updates |
| **Testing** | Per PR | Full test suite, add regression tests |
| **Documentation** | Per feature | Update README, PRD, API docs |
| **Performance** | Quarterly | Profile crypto, IMAP fetch, UI render |

---

## 8. Release Checklist (Per Version) ✅

### Pre-Release 📋
- [ ] All tests pass (`python -m pytest -q`)
- [ ] Security headers verified
- [ ] Version bumped in `pyproject.toml` & `qsemail/__init__.py`
- [ ] Changelog updated (`CHANGELOG.md`)
- [ ] README examples tested

### Release 🚀
- [ ] Tag: `git tag v0.x.y`
- [ ] Build: `python -m build`
- [ ] Test install: `pip install dist/qsemail-0.x.y.tar.gz`
- [ ] Publish: `twine upload dist/*` (if PyPI)
- [ ] GitHub Release with artifacts

### Post-Release 📢
- [ ] Announce (GitHub Discussions, mailing list)
- [ ] Update docs site (if any)
- [ ] Monitor issues for regressions

---

## 9. Contribution Guidelines 🤝

### Branch Strategy 🌿
```
main (protected)
  ├── develop (integration)
  │     ├── feature/xyz
  │     ├── fix/abc
  │     └── docs/...
  └── release/v0.x (stabilization)
```

### Commit Convention 📝
```
type(scope): subject

body (optional)

footer (optional)
```
Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `security`

### PR Requirements ✅
- [ ] Tests pass
- [ ] No new security warnings
- [ ] Docs updated if user-facing
- [ ] Changelog entry added
- [ ] Review by maintainer

---

## 10. Resource Estimates 📊

| Milestone | Dev Weeks | Key Risks |
|-----------|-----------|-----------|
| M1 (v0.2) | 4-6 | OAuth provider complexity |
| M2 (v0.3) | 8-12 | Prekey protocol design correctness |
| M3 (v0.4) | 6-8 | Revocation UX complexity |
| M4 (v1.0) | 12-16 | Audit cost, platform packaging |

**Total to v1.0:** ~30-42 weeks (1-2 developers)

---

## 11. Definition of Ready (Per Task) ✅

- [ ] Clear acceptance criteria
- [ ] Design documented (if non-trivial)
- [ ] Dependencies identified
- [ ] Test approach defined
- [ ] Security review (for crypto/auth changes)

## 12. Definition of Done (Per Task) ✅

- [ ] Code complete & reviewed
- [ ] Tests written & passing
- [ ] Documentation updated
- [ ] No lint/type errors
- [ ] Security implications considered
- [ ] Merged to target branch