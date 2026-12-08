# User Flows & Journeys 👤

## Quantum Secure Email - Complete User Experience Maps

---

## 1. User Personas 👥

| Persona | Technical Level | Goals | Pain Points |
|---------|-----------------|-------|-------------|
| **Alice (Privacy Advocate)** | High | Long-term email privacy, quantum resistance | Complex key management, no forward secrecy yet |
| **Bob (Security Professional)** | Very High | Verified crypto, auditability | Needs CLI for automation, reproducibility |
| **Carol (General User)** | Low | Simple secure email with contacts | Fingerprint verification intimidating, no mobile |
| **Dave (Enterprise Admin)** | Medium | Deploy to team, compliance | No central management, no key rotation |

---

## 2. Journey Overview 🗺️

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         COMPLETE USER JOURNEY MAP                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  NEW USER                    EXISTING USER              ADVANCED USER       │
│  ┌─────────┐                ┌─────────┐                ┌─────────┐         │
│  │ Install │                │  Login  │                │  Keys   │         │
│  └────┬────┘                └────┬────┘                └────┬────┘         │
│       │                          │                          │              │
│       ▼                          ▼                          ▼              │
│  ┌─────────┐                ┌─────────┐                ┌─────────┐         │
│  │ Setup   │                │ Inbox   │                │ Manage  │         │
│  │ Account │                │ Check   │                │ Contacts│         │
│  └────┬────┘                └────┬────┘                └────┬────┘         │
│       │                          │                          │              │
│       ▼                          ▼                          ▼              │
│  ┌─────────┐                ┌─────────┐                ┌─────────┐         │
│  │ Exchange│                │ Compose │                │  CLI    │         │
│  │ Keys    │                │  Send   │                │  Script │         │
│  └────┬────┘                └────┬────┘                └─────────┘         │
│       │                          │                                        │
│       ▼                          ▼                                        │
│  ┌─────────────────────────────────────────┐                            │
│  │         SECURE COMMUNICATION            │                            │
│  │  (Encrypted messages, verified badges)  │                            │
│  └─────────────────────────────────────────┘                            │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Flow: First-Time Setup (New User) 🆕

### 3.1 Web UI Flow 🌐
```
User opens http://127.0.0.1:8765
        │
        ▼
┌───────────────────┐
│ No accounts exist │
│ Redirect to /setup│
└─────────┬─────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────┐
│                    SETUP PAGE                                │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ Email Address        [________________________]    │    │
│  │ Password             [________________________]    │    │
│  │ Confirm Password     [________________________]    │    │
│  ├─────────────────────────────────────────────────────┤    │
│  │ Mail Provider        [Gmail              ▼]        │    │
│  │ SMTP Host            [smtp.gmail.com________]      │    │
│  │ SMTP Port            [  587  ]                     │    │
│  │ SMTP Security        [STARTTLS          ▼]         │    │
│  │ IMAP Host            [imap.gmail.com________]      │    │
│  │ IMAP Port            [  993  ]                     │    │
│  │ IMAP Security        [SSL               ▼]         │    │
│  │ Username             [alice@gmail.com________]     │    │
│  │ App Password         [________________________]    │    │
│  ├─────────────────────────────────────────────────────┤    │
│  │                    [Create Account]                 │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
          │
          ▼
    [Validation]
    • Email format
    • Password ≥ 8 chars
    • Passwords match
    • Provider known
          │
    ┌─────┴─────┐
    ▼           ▼
 Success      Error
    │           │
    ▼           ▼
Flash "ok"   Flash "error"
    │           │
    ▼           ▼
Redirect to  Stay on
/contacts    /setup
```

### 3.2 CLI Flow 💻
```bash
$ python -m qsemail init alice@example.com
Choose a password (min 8 chars): ********
Repeat password: ********
Created account alice@example.com
Fingerprint: ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456
Keys stored in /home/user/.qsemail/accounts/alice@example.com/ (private keys encrypted with your password)

$ python -m qsemail configure-mail \
  --smtp-host smtp.gmail.com --smtp-port 587 --smtp-security starttls \
  --imap-host imap.gmail.com --imap-port 993 --imap-security ssl \
  --username alice@gmail.com
Saved mail settings to .../transport.json (password is NOT stored; set QSE_MAIL_PASSWORD or you'll be prompted)
```

### 3.3 Key Generation (Background) 🔐
```
Account.create(password)
        │
        ▼
┌──────────────────────────────────────────┐
│ generate_identity(address)               │
│   • X25519 keypair                       │
│   • Ed25519 keypair                      │
│   • ML-KEM-768 keypair                   │
│   • ML-DSA-65 keypair                    │
│   • PublicBundle with all 4 public keys  │
└──────────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────────┐
│ Encrypt private keys                     │
│   • scrypt(password, salt, N=32768)      │
│   • AES-256-GCM encrypt key JSON         │
│   • Write identity.key (mode 0600)       │
│   • Write identity.pub.json (plaintext)  │
└──────────────────────────────────────────┘
        │
        ▼
Account created ✅
```

---

## 4. Detailed Flow: Login / Unlock (Existing User) 🔓

### 4.1 Web UI Flow 🌐
```
User opens http://127.0.0.1:8765
        │
        ▼
┌───────────────────┐
│ Accounts exist    │
│ Redirect to /login│
└─────────┬─────────┘
          │
          ▼
┌─────────────────────────────────────────────┐
│                  LOGIN PAGE                  │
│  ┌───────────────────────────────────────┐  │
│  │ Account        [alice@example.com ▼]  │  │
│  │ Password       [___________________]  │  │
│  │              [Unlock]                 │  │
│  └───────────────────────────────────────┘  │
│  [Add another account]                      │
└─────────────────────────────────────────────┘
          │
          ▼
    [POST /login]
          │
    ┌─────┴─────┐
    ▼           ▼
 Success      Error
    │           │
    ▼           ▼
Load keys    Flash "error"
Create session
Set cookie
    │           │
    ▼           ▼
Redirect to  Stay on
/inbox       /login
```

### 4.2 Security Checks During Login 🛡️
```
1. Rate limiting check
   │
   ├─ 5+ failures in last minute? → Lockout 60s → Flash error
   │
   ▼
2. Account.load(password)
   │
   ├─ Wrong password? → Increment counter → Flash error
   │
   ▼
3. Decrypt mailpw.enc (if exists)
   │
   ▼
4. Create unlocked session
   • identity = decrypted private keys (in memory)
   • mailpw = decrypted app password (in memory)
   • client = QSEClient (lazy)
   • Set HttpOnly, SameSite=Strict cookie
```

### 4.3 CLI Flow 💻
```bash
$ python -m qsemail inbox
Password: ********
Inbox is empty.
```

---

## 5. Detailed Flow: Key Exchange (Contact Setup) 🔑

### 5.1 Alice Sends Key to Bob (Web UI) 📤
```
Alice at /contacts
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ YOUR PUBLIC KEY                                             │
│ alice@example.com                                           │
│ ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456                    │
│ [Download .json]  [Email My Key]                            │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
[Click "Email My Key"]
        │
        ▼
┌─────────────────────────────────────────────┐
│ To: [bob@example.com________________]       │
│      [Send Key]                             │
└─────────────────────────────────────────────┘
        │
        ▼
POST /contacts/send-key → build_key_offer_eml() → SMTP send
        │
        ▼
Flash: "Your public key was e-mailed to bob@example.com.
        Confirm your fingerprint with them by phone."
```

### 5.2 Bob Receives & Verifies (Web UI) 📥
```
Bob opens /inbox
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ INBOX                                                       │
│ ┌───────────────────────────────────────────────────────┐  │
│ │ alice@example.com    Wants to exchange public keys    │  │
│ │                    ℹ Key request                      │  │
│ └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
[Click entry] → Redirect to /contacts (shows pending)
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ PENDING KEY OFFERS                                          │
│ ┌───────────────────────────────────────────────────────┐  │
│ │ alice@example.com  NEW                                │  │
│ │ Fingerprint: ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456  │  │
│ │ From header matches: ✅ Yes                            │  │
│ │ ☐ I verified this fingerprint with the sender         │  │
│ │ [Accept]  [Accept & Reply with my key]  [Replace]     │  │
│ └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
[Bob calls Alice, reads fingerprint aloud, confirms match]
        │
        ▼
[Ticks checkbox] → [Click "Accept & Reply"]
        │
        ▼
POST /contacts/accept (verified=yes, reply=yes)
        │
        ▼
• add_contact(alice_bundle) → "added"
• send_key_offer(alice) → Bob's key emailed back
        │
        ▼
Flash: "alice@example.com: key added."
Flash: "Your key was sent back to them."
```

### 5.3 Alice Receives Bob's Key 📥
```
Alice at /contacts (or inbox)
        │
        ▼
[Sees "NEW" key offer from bob@example.com]
        │
        ▼
[Calls Bob, verifies fingerprint]
        │
        ▼
[Accept & Reply] (or just Accept if Bob already sent)
        │
        ▼
Both now have each other's keys ✅
Can send encrypted messages ✅
```

### 5.4 Key Change Detection ⚠️
```
Existing contact sends new key
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ PENDING KEY OFFERS                                          │
│ ┌───────────────────────────────────────────────────────┐  │
│ │ alice@example.com  CHANGED  ⚠️                        │  │
│ │ Stored:    ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456    │  │
│ │ Offered:   WXYZ-1234-ABCD-EFGH-IJKL-MNOP-QRST-UVWX    │  │
│ │ From header matches: ✅ Yes                            │  │
│ │ ☐ I verified this fingerprint with the sender         │  │
│ │ [Replace] (only if verified!)                         │  │
│ └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
[If user clicks Replace without verify]
KeyChangedError: "KEY CHANGED for alice@example.com!
  stored : ABCD-EFGH-...
  offered: WXYZ-1234-...
  Verify with the contact over another channel; re-run with --force to replace."
```

### 5.5 CLI Key Exchange 💻
```bash
# Alice exports her key
$ qse export-pub -o alice.pub.json
Wrote alice.pub.json (fingerprint ABCD-EFGH-...)

# Alice emails file to Bob (or uses: qse send --to bob@... --body-file alice.pub.json)

# Bob imports
$ qse import-pub alice.pub.json
Contact : alice@example.com
Fingerprint: ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456
Verify this fingerprint with the contact over a trusted channel (phone, in person).
Trust this key? [y/N] y
Added.

# Bob exports his key
$ qse export-pub -o bob.pub.json

# Alice imports Bob's key
$ qse import-pub bob.pub.json
...
```

---

## 6. Detailed Flow: Send Encrypted Message 📤

### 6.1 Web UI Flow 🌐
```
User at /compose
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ COMPOSE                                                     │
│ To: [alice@example.com, bob@example.com________________]    │
│ Subject: [Quarterly Report________________________________] │
│ Body:                                                         │
│ ┌───────────────────────────────────────────────────────┐  │
│ │                                                       │  │
│ │   Please find the Q4 report attached.                │  │
│ │                                                       │  │
│ └───────────────────────────────────────────────────────┘  │
│ Attachments: [Choose Files] 📎 1 file (report.pdf, 2.1 MB)  │
│      [Send Encrypted]                                       │
└─────────────────────────────────────────────────────────────┘
        │
        ▼
[Click "Send Encrypted"]
        │
        ▼
POST /compose
        │
        ▼
[Server Validation]
        │
    ┌───┴───┐
    ▼       ▼
Valid    Missing keys
    │       │
    ▼       ▼
Encrypt  Flash error:
& Send   "No public key yet for: carol@example.com.
         Open Contacts and send them your key..."
```

### 6.2 Encryption Process (Background) 🔐
```
client.send(to, subject, body, attachments)
        │
        ▼
For each recipient:
  account.get_contact(addr) → PublicBundle
  FAIL if any missing
        │
        ▼
encrypt_message(sender_identity, recipient_bundles, ...)
        │
        ├─► Build signed payload {from, to[], subject, body, att, time, id}
        ├─► Sign: Ed25519 + ML-DSA-65 (BOTH)
        ├─► Random CEK (32 bytes) → AES-GCM encrypt payload
        ├─► For each recipient:
        │     ├─► Ephemeral X25519
        │     ├─► ML-KEM-768 encapsulate
        │     ├─► HKDF(SS_X || SS_KEM) → KEK
        │     └─► AES-GCM wrap CEK
        └─► Envelope JSON
        │
        ▼
build_eml() → RFC 5322 with application/x-qsemail attachment
        │
        ▼
transport.send() → SMTP → Mail Provider
        │
        ▼
Flash: "Encrypted message sent to alice@example.com, bob@example.com."
Redirect → /inbox?refresh=1
```

### 6.3 CLI Flow 💻
```bash
$ qse send --to alice@example.com,bob@example.com \
  --subject "Quarterly Report" \
  --body "Please find the Q4 report attached." \
  --attach report.pdf
Sent encrypted message a1b2c3d4 to alice@example.com, bob@example.com
```

---

## 7. Detailed Flow: Receive & Read Messages 📥

### 7.1 Inbox View (Web UI) 📥
```
User at /inbox
        │
        ▼
[Auto-fetch if >30s since last fetch, or click Refresh]
        │
        ▼
transport.list_ids() → [UIDVALIDITY-UID, ...]
        │
        ▼
transport.fetch_many(ids) → {id: eml_bytes}
        │
        ▼
For each message:
  extract_envelope() → envelope
  decrypt_message() → DecryptedMessage + status
        │
        ▼
Build InboxEntry list (newest first)
        │
        ▼
Render inbox.html
```

### 7.2 Inbox Entry Display 📋
```
┌─────────────────────────────────────────────────────────────────┐
│ INBOX                                          [Refresh]        │
├─────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────┐  │
│ │ Me                  Quarterly Report    ✅ Verified  📎1  2024-01-15 14:30 │
│ ├───────────────────────────────────────────────────────────┤  │
│ │ alice@example.com   Project Update       ⚠ Unverified    2024-01-14 09:12 │
│ ├───────────────────────────────────────────────────────────┤  │
│ │ bob@example.com     Key request          ℹ Key request             │
│ ├───────────────────────────────────────────────────────────┤  │
│ │ carol@example.com   (Unreadable)         ❌ Unreadable             │
│ └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### 7.3 Message View (Click Entry) 📨
```
User clicks message row → GET /message/<msg_id>
        │
        ▼
client.read(msg_id) → DecryptedMessage
        │
        ▼
Render message.html
```

### 7.4 Message Page Display 📄
```
┌─────────────────────────────────────────────────────────────────┐
│ ◄ Back to Inbox                                                 │
├─────────────────────────────────────────────────────────────────┤
│ From: alice@example.com                                         │
│ To: me@example.com                                              │
│ Date: 2024-01-15 14:30:22 UTC                                   │
│ Subject: Quarterly Report                                       │
├─────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────┐  │
│ │ ✅ VERIFIED - Ed25519 and ML-DSA-65 signatures both       │  │
│ │ verified                                                   │  │
│ └───────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────┐  │
│ │ Please find the Q4 report attached.                      │  │
│ │                                                           │  │
│ └───────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│ Attachments:                                                    │
│ 📄 report.pdf (2.1 MB) [Download]                               │
└─────────────────────────────────────────────────────────────────┘
```

### 7.5 Attachment Download 📎
```
Click [Download] → GET /message/<msg_id>/attachment/0
        │
        ▼
client.read(msg_id) → msg.attachments[0]
        │
        ▼
send_file(io.BytesIO(data), as_attachment=True, download_name=safe_filename(name))
        │
        ▼
Browser downloads file
```

### 7.6 Verification Status Meanings ✅
| Badge | Status | Meaning | User Action |
|-------|--------|---------|-------------|
| ✅ Verified | `valid` | Both signatures match stored key | Trust content |
| ⚠️ Unverified sender | `unknown-sender` | No stored key for sender | Verify out-of-band, import key |
| ❌ Key mismatch | `sender-key-mismatch` | Different key than stored | **Do not trust** - possible impersonation |
| ❌ Bad signature | `invalid-signature` | Signature check failed | **Do not trust** - tampered/forged |
| ⚠️ Addressed to someone else | `recipient-mismatch` | Valid sig but not for you | Possible re-send, be cautious |
| ❌ Unreadable | `DecryptionError` | Corrupted/tampered/wrong key | Cannot read |

---

## 8. Detailed Flow: Settings & Mail Config ⚙️

### 8.1 Settings Page ⚙️
```
User at /settings
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│ SETTINGS                                                        │
├─────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────┐  │
│ │ Mail Server Configuration                                 │  │
│ │ Provider: [Custom              ▼]                         │  │
│ │ SMTP Host: [smtp.gmail.com____________________________]   │  │
│ │ SMTP Port: [  587  ]  Security: [STARTTLS ▼]             │  │
│ │ IMAP Host: [imap.gmail.com___________________________]    │  │
│ │ IMAP Port: [  993  ]  Security: [SSL ▼]                  │  │
│ │ Username: [alice@gmail.com___________________________]    │  │
│ │ App Password: [_______________________________________]   │  │
│ │ [Test Connection]                    [Save]               │  │
│ └───────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│ ┌───────────────────────────────────────────────────────────┐  │
│ │ Account Info                                              │  │
│ │ Address: alice@example.com                                │  │
│ │ Fingerprint: ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456     │  │
│ │ Suite: X25519+ML-KEM-768 / Ed25519+ML-DSA-65 / AES-256-GCM│  │
│ │ Mail password stored: ✅ Yes                              │  │
│ └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### 8.2 Test Connection Flow 🧪
```
[Click "Test Connection"]
        │
        ▼
POST /settings (action=test)
        │
        ▼
client.transport.check()
        │
        ├─► SMTP: connect, STARTTLS, login
        ├─► IMAP: connect, login, select INBOX
        │
        ▼
Flash: "Connected to SMTP and IMAP." (green)
  OR
Flash: "SMTP: Connection refused | IMAP: Authentication failed" (red)
```

### 8.3 Save Settings Flow 💾
```
[Click "Save"]
        │
        ▼
POST /settings (action=save)
        │
        ▼
[If new mailpw provided]
  account.seal_secret(account_password, "mailpw", new_mailpw)
        │
        ▼
config.save(transport_path)
        │
        ▼
s.client = None, s.fetched_at = 0 (force refresh)
        │
        ▼
Flash: "Mail settings saved."
```

---

## 9. Session Management Flows 🔐

### 9.1 Auto-Lock (Idle Timeout) ⏱️
```
User inactive for 15 minutes
        │
        ▼
Next request → guard() detects idle > 900s
        │
        ▼
Session deleted from memory
Private keys dropped (no explicit wipe in Python)
        │
        ▼
Redirect to /login
Flash: (none - silent lock)
```

### 9.2 Manual Lock (Logout) 🔒
```
User clicks "Lock" in header
        │
        ▼
POST /logout
        │
        ▼
Session deleted, new empty session created
        │
        ▼
Redirect to /login
Flash: (none)
```

### 9.3 Password Lockout 🛡️
```
5 failed login attempts for same address
        │
        ▼
failures[address] = (5, now + 60s)
        │
        ▼
Next attempt within 60s:
  Flash: "Too many failed attempts. Wait a minute and try again."
  No account.load() attempted
        │
        ▼
After 60s: Counter reset, normal login allowed
```

---

## 10. CLI Automation Flows 🤖

### 10.1 Automated Send (Cron/Script) 📅
```bash
#!/bin/bash
# daily-report.sh - runs via cron

export QSE_HOME=/home/user/.qsemail
export QSE_ACCOUNT=bot@example.com
export QSE_PASSWORD=$(cat /secrets/qse_password)
export QSE_MAIL_PASSWORD=$(cat /secrets/mail_password)

qse send \
  --to "team@example.com" \
  --subject "Daily Report $(date +%Y-%m-%d)" \
  --body-file /reports/daily_$(date +%Y-%m-%d).txt \
  --attach /reports/charts_$(date +%Y-%m-%d).pdf
```

### 10.2 Automated Inbox Check 📥
```bash
#!/bin/bash
# check-inbox.sh - monitor for specific messages

qse inbox | while read -r line; do
  if echo "$line" | grep -q "URGENT"; then
    msg_id=$(echo "$line" | awk '{print $1}')
    qse read "$msg_id" --save-attachments /tmp/urgent_attachments
    # Process attachments...
  fi
done
```

### 10.3 Key Management Script 🗝️
```bash
#!/bin/bash
# rotate-keys.sh - manual key rotation helper

# Export current public key
qse export-pub -o current_pub.json

# Create new account (manual process)
# qse init new_address@example.com
# Share new public key with contacts
# Contacts import new key, verify fingerprints
# Update mailing lists, etc.
```

---

## 11. Error Recovery Flows 🔧

### 11.1 Forgot Account Password 💥
```
User cannot unlock account
        │
        ▼
NO RECOVERY POSSIBLE
        │
        ▼
Options:
1. If public key exported: Ask contacts to re-send their keys
2. If mailpw.enc exists: Mail password also lost
3. Create new account (qse init)
4. Re-establish all key exchanges
```
> ⚠️ **By design**: No password reset, no backdoor. Password = key encryption key.

### 11.2 Corrupted Key File 💾
```
KeystoreError: "could not read key file"
        │
        ▼
If backup exists (export-key planned M1):
  qse import-key backup.qsk
Else:
  Create new account, re-exchange keys
```

### 11.3 Mail Provider Password Changed 🔑
```
SMTP/IMAP auth fails
        │
        ▼
User goes to /settings
Enters new app password
Clicks Save
        │
        ▼
account.seal_secret() with new password
        │
        ▼
Transport recreated on next use
        │
        ▼
Test Connection → Success
```

### 11.4 IMAP UIDVALIDITY Changed (Mailbox Reset) 📮
```
fetch() raises QSEError: "mailbox was reset on the server"
        │
        ▼
User clicks Refresh in Inbox
        │
        ▼
list_ids() gets new UIDVALIDITY
Cache directory deleted
Fresh fetch of all messages
        │
        ▼
Inbox repopulated
```

---

## 12. Cross-Device Flow (Manual Sync) 🔄

```
Device A (Primary)                    Device B (Secondary)
┌─────────────────────┐               ┌─────────────────────┐
│ Account exists      │               │ No account          │
│ Keys in ~/.qsemail  │               │                     │
└─────────┬───────────┘               └─────────┬───────────┘
          │                                     │
          ▼                                     ▼
   [Export private key]                   [Install QSE]
   qse export-key -o backup.qsk    (planned M1)         │
          │                                     │
          ▼                                     ▼
   [Copy backup.qsk to Device B]              │
          │                                     │
          ▼                                     ▼
                                    [Import private key]
                                    qse import-key backup.qsk
                                    (planned M1)
          │                                     │
          ▼                                     ▼
   [Both devices can now                [Both devices can now
    send/receive with                  send/receive with
    same identity]                     same identity]
```
> **Note**: No automatic sync in M0. Manual key export/import required. M1 will add `export-key`/`import-key`.

---

## 13. Flow Summary Matrix 📊

| User Goal | Web UI Path | CLI Command | Key Steps |
|-----------|-------------|-------------|-----------|
| **First setup** | `/setup` → `/contacts` | `init` → `configure-mail` | Create keys, configure mail, exchange keys |
| **Daily login** | `/login` → `/inbox` | (auto with env vars) | Enter password, unlock keys |
| **Add contact** | `/contacts` → "Email My Key" → `/contacts/accept` | `export-pub` → `import-pub` | Send key, verify fingerprint, accept |
| **Send message** | `/compose` → fill → "Send Encrypted" | `send` | Select recipients (must have keys), encrypt, send |
| **Read message** | `/inbox` → click → `/message/<id>` | `inbox` → `read` | Auto-decrypt, show verification status |
| **Change mail config** | `/settings` → edit → "Test" → "Save" | `configure-mail` | Update SMTP/IMAP, test, save |
| **Lock session** | Header "Lock" button | N/A (exit process) | Keys dropped from memory |
| **Backup keys** | N/A (planned M1) | N/A (planned M1) | Export encrypted private keys |

---

## 14. Accessibility Notes ♿

| Flow | Keyboard Support | Screen Reader | Notes |
|------|------------------|---------------|-------|
| Login | Tab to fields, Enter to submit | Labels on inputs | Auto-focus password |
| Compose | Tab navigation, file input | Aria-describedby for attachments | Recipient validation announced |
| Inbox | j/k not implemented (planned) | Status badges have aria-label | Refresh button accessible |
| Key accept | Checkbox + button | Verification state announced | Force replace warned |
| Settings | Full form navigation | Live region for test results | Password field type=password |

---

## 15. Security-Critical User Decisions 🛡️

| Decision Point | Risk if Wrong | UI Guidance |
|----------------|---------------|-------------|
| **Verify fingerprint** | Impersonation | "Confirm this fingerprint with the sender by phone or in person. Do not trust it just because this e-mail arrived." |
| **Accept key without verify** | MITM attack | Checkbox required: "☐ I verified this fingerprint with the sender" |
| **Replace changed key** | Key compromise | Red warning: "KEY CHANGED! Verify new fingerprint. Tick 'replace' only if verified." |
| **Send to unverified contact** | Plaintext fallback refused | Error: "No public key for X. Exchange keys first (refusing to send unencrypted)." |
| **Ignore "Bad signature"** | Read forged mail | Red badge, cannot hide, message marked unreadable |
| **Enter mail password** | Credential exposure | Stored encrypted, never in logs, only in memory during session |