# Design Guidelines - UI/UX Specification 🎨

## Quantum Secure Email - Visual & Interaction Design System ✨

---

## 1. Design Philosophy 💭

### Core Principles 🎯
- **Security First** 🔒 - Every visual element reinforces trust and verification
- **Minimal Cognitive Load** 🧠 - Complex crypto operations hidden behind simple actions
- **Explicit Over Implicit** 👁️ - Security status always visible, never assumed
- **Accessibility by Default** ♿ - WCAG AA compliance, keyboard navigation, screen readers
- **Dark/Light Native** 🌓 - System preference respected, no flash on load

### Brand Identity 🏷️
- **Name:** Quantum Secure Mail
- **Tagline:** "Your keys. Your mail. Quantum safe."
- **Tone:** Technical but approachable, precise, calm confidence

---

## 2. Color System 🎨

### Light Theme (Default) ☀️
```css
:root {
  --bg: #f6f5f1;          /* Warm off-white background */
  --card: #ffffff;        /* Pure white cards */
  --text: #1f1f1d;        /* Near-black text */
  --muted: #6b6a64;       /* Medium gray for secondary text */
  --line: #e3e1da;        /* Subtle borders/dividers */
  --accent: #1f5fae;      /* Trust blue - primary actions */
  
  /* Semantic colors */
  --ok-bg: #e6f3e8; --ok: #1f6b2c;      /* Verified/green */
  --warn-bg: #fbf0d6; --warn: #7a5200;  /* Warning/amber */
  --bad-bg: #fbe4e2; --bad: #9b1c1c;    /* Error/red */
  --info-bg: #e3edf9; --info: #1b4f8c;  /* Info/blue */
}
```

### Dark Theme (Auto @media prefers-color-scheme: dark) 🌙
```css
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #1b1b19; --card: #242422; --text: #ecebe6; --muted: #a09f98; --line: #3a3a36;
    --accent: #7db1f0;
    --ok-bg: #203a25; --ok: #9fd8a8;
    --warn-bg: #3d3216; --warn: #f0cf86;
    --bad-bg: #432421; --bad: #f4a9a3;
    --info-bg: #1f3350; --info: #a8c9f2;
  }
}
```

### Usage Rules 📏
| Color | Usage | Never Use For |
|-------|-------|---------------|
| `--accent` | Primary buttons, links, focus rings | Destructive actions |
| `--ok` | Verified badges, success toasts | Warnings |
| `--warn` | Unverified sender, key change notices | Success states |
| `--bad` | Key mismatch, bad signature, errors | Non-critical info |
| `--info` | Key request badges, neutral info | Success/error |

---

## 3. Typography 🔤

### Font Stack
```css
font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
```

### Monospace (Fingerprints, Code)
```css
font-family: ui-monospace, "SF Mono", Menlo, Monaco, Consolas, monospace;
```

### Scale
| Element | Size | Weight | Line Height |
|---------|------|--------|-------------|
| Page Title (h1) | 22px | 600 | 1.3 |
| Section Title (h2) | 17px | 600 | 1.4 |
| Body Text | 15px | 400 | 1.55 |
| Small/Muted | 13px | 400 | 1.4 |
| Fingerprint (large) | 16px | 400 | 1.5 |
| Fingerprint (small) | 12px | 400 | 1.4 |
| Badge/Label | 12px | 500 | 1.2 |

---

## 4. Spacing & Layout 📏

### Base Unit: 4px
All spacing multiples of 4px.

### Container
```css
max-width: 860px;  /* Optimal reading width */
margin: 0 auto;
padding: 0 16px;
```

### Card
```css
background: var(--card);
border: 1px solid var(--line);
border-radius: 12px;
padding: 20px 24px;
margin-bottom: 16px;
```

### Narrow Card (Forms)
```css
max-width: 560px;
margin-left: auto;
margin-right: auto;
```

---

## 5. Components 🧩

### 5.1 Header / Top Bar 🎫
```html
<header class="top">
  <a class="brand" href="/">Quantum secure mail</a>
  <nav>...</nav>           /* Inbox, Compose, Contacts, Settings */
  <form class="inline">    /* Lock button + current account */
</header>
```
- Height: ~56px
- Sticky? No - scrolls with page
- Brand: 600 weight, var(--text), no underline

### 5.2 Buttons 🔘

| Variant | Styles | Usage |
|---------|--------|-------|
| **Primary** 🔵 | `background: var(--accent); border: var(--accent); color: var(--card)` | Main CTAs: Unlock, Send, Save |
| **Secondary** ⚪ | `background: var(--card); border: var(--line); color: var(--text)` | Secondary: Refresh, Cancel |
| **Ghost** 👻 | `background: transparent; border: transparent; color: var(--muted)` | Low priority: Lock, inline actions |

```css
button, .button {
  display: inline-block;
  padding: 8px 14px;
  font: inherit;
  border-radius: 8px;
  cursor: pointer;
  text-decoration: none;
}
button:hover { border-color: var(--muted); }
button.primary:hover { filter: brightness(0.9); }
```

### 5.3 Form Controls 📝
```css
label { display: block; margin-bottom: 12px; font-size: 13px; color: var(--muted); }
input, select, textarea {
  display: block; width: 100%;
  padding: 8px 10px; font: inherit;
  color: var(--text); background: var(--bg);
  border: 1px solid var(--line); border-radius: 8px;
}
input:focus, select:focus, textarea:focus {
  outline: none; border-color: var(--accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 30%, transparent);
}
```

#### Checkbox (Verification) ☑️
```css
label.check {
  display: flex; gap: 8px; align-items: flex-start;
  color: var(--text); font-size: 14px;
}
input[type=checkbox] { width: auto; margin-top: 3px; }
```

### 5.4 Flash Messages (Toasts) 🔔
```css
.flash { padding: 10px 14px; border-radius: 8px; margin-bottom: 12px; }
.flash.ok { background: var(--ok-bg); color: var(--ok); }
.flash.error { background: var(--bad-bg); color: var(--bad); }
```

### 5.5 Lists (Inbox, Contacts) 📋
```css
.list {
  list-style: none; margin: 0; padding: 0;
  border: 1px solid var(--line); border-radius: 12px;
  background: var(--card); overflow: hidden;
}
.list li + li { border-top: 1px solid var(--line); }
```

#### List Row (Inbox Entry) 📧
```css
.rowlink {
  display: flex; align-items: center; gap: 12px;
  padding: 12px 16px; color: var(--text); text-decoration: none;
}
.rowlink:hover { background: var(--bg); }
.rowlink.dim { color: var(--muted); }  /* Unreadable entries */
```

**Columns:**
| Class | Width | Content |
|-------|-------|---------|
| `.from` | `flex: 0 0 200px` | Sender address or "Me" |
| `.subject` | `flex: 1` | Message subject |
| `.badge` | auto | Verification status |
| `.clip` 📎 | auto | Attachment count |
| `.date` 📅 | auto | Timestamp (YYYY-MM-DD HH:MM) |

### 5.6 Badges (Verification Status) 🏷️
```css
.badge { font-size: 12px; padding: 2px 8px; border-radius: 6px; white-space: nowrap; }
.badge.ok { background: var(--ok-bg); color: var(--ok); }       /* Verified */
.badge.warn { background: var(--warn-bg); color: var(--warn); } /* Unverified sender */
.badge.bad { background: var(--bad-bg); color: var(--bad); }    /* Key mismatch, bad sig */
.badge.info { background: var(--info-bg); color: var(--info); } /* Key request */
```

### 5.7 Security Panel (Message View) 🛡️
```css
.security { padding: 10px 14px; border-radius: 8px; margin: 12px 0; font-size: 14px; }
.security.ok { background: var(--ok-bg); color: var(--ok); }
.security.warn { background: var(--warn-bg); color: var(--warn); }
.security.bad { background: var(--bad-bg); color: var(--bad); }
```

### 5.8 Fingerprint Display 🔐
```css
.fp { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: 16px; letter-spacing: 1px; }
.fp.small { font-size: 12px; color: var(--muted); letter-spacing: 0; }
```
Format: `ABCD-EFGH-IJKL-MNOP-QRST-UVWX-YZ12-3456` (8 groups of 4)

### 5.9 Message Body 📄
```css
pre.body {
  white-space: pre-wrap; word-wrap: break-word;
  font: inherit; background: var(--bg);
  border-radius: 8px; padding: 14px 16px; margin: 12px 0;
}
```

### 5.10 File Attachments 📎
```css
.files { list-style: none; padding: 0; }
.files li { display: flex; align-items: center; gap: 8px; padding: 8px 0; }
```

---

## 6. Page Specifications 📄

### 6.1 Setup / Account Creation (`/setup`) ✨
```
┌─────────────────────────────────────┐
│ Quantum secure mail                 │
├─────────────────────────────────────┤
│          Create Account             │
├─────────────────────────────────────┤
│ Email Address        [____________] │
│ Password             [____________] │
│ Confirm Password     [____________] │
├─────────────────────────────────────┤
│ Mail Provider        [Gmail ▼]      │
│ SMTP Host            [____________] │
│ SMTP Port            [  587  ]      │
│ SMTP Security        [STARTTLS ▼]   │
│ IMAP Host            [____________] │
│ IMAP Port            [  993  ]      │
│ IMAP Security        [SSL ▼]        │
│ Username             [____________] │
│ App Password         [____________] │
├─────────────────────────────────────┤
│ [Create Account]  (Primary)         │
└─────────────────────────────────────┘
```
- Provider preset auto-fills host/port/security
- Password min 8 chars, client-side validation
- "App password" field optional (can add later in Settings)

### 6.2 Login / Unlock (`/login`) 🔓
```
┌─────────────────────────────────────┐
│ Quantum secure mail                 │
├─────────────────────────────────────┤
│              Unlock                 │
├─────────────────────────────────────┤
│ Account        [user@example.com ▼] │
│ Password       [____________]       │
├─────────────────────────────────────┤
│ [Unlock]  (Primary)                 │
│ [Add another account] (link)        │
└─────────────────────────────────────┘
```
- Dropdown shows all accounts in ~/.qsemail/accounts/
- 5 failed attempts → 1 min lockout (shown in flash.error)
- Auto-focus password field

### 6.3 Inbox (`/inbox`) 📥
```
┌─────────────────────────────────────┐
│ Quantum secure mail  [Inbox] [Compose] [Contacts 2] [Settings]  [me@x.com] [Lock]
├─────────────────────────────────────┤
│ Inbox                    [Refresh]  │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Me              Subject ✓ Verified  📎 1 file  2024-01-15 14:30 │
│ ├─────────────────────────────────┤ │
│ │ alice@x.com     Hello! ⚠ Unverified sender  2024-01-14 09:12 │
│ ├─────────────────────────────────┤ │
│ │ bob@y.com       Key request  ℹ Key request                    │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```
- Auto-refresh every 30s (configurable)
- Manual refresh button
- Empty state: "No encrypted mail yet. Exchange keys in Contacts..."

### 6.4 Message View (`/message/<id>`) 📨
```
┌─────────────────────────────────────┐
│ Quantum secure mail  [Inbox] [Compose] [Contacts] [Settings]  [me@x.com] [Lock]
├─────────────────────────────────────┤
│ ◄ Back to Inbox                     │
│ From: alice@example.com             │
│ To: me@example.com                  │
│ Date: 2024-01-15 14:30:22 UTC       │
│ Subject: Project Update             │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ ✅ VERIFIED - Ed25519 and ML-DSA-65  │ │
│ │ signatures both verified              │ │
│ └─────────────────────────────────┘ │
│ ┌─────────────────────────────────┐ │
│ │ Hello team,                     │ │
│ │                                 │ │
│ │ The quantum module is ready...  │ │
│ └─────────────────────────────────┘ │
│ Attachments:                        │
│ 📄 specification.pdf (245 KB) [Download]
└─────────────────────────────────────┘
```
- Security panel color-coded by status
- Body in `pre.body` (escaped, no HTML rendering)
- Attachments: download-only, sanitized filenames

### 6.5 Compose (`/compose`) ✍️
```
┌─────────────────────────────────────┐
│ Quantum secure mail  [Inbox] [Compose] [Contacts] [Settings]  [me@x.com] [Lock]
├─────────────────────────────────────┤
│ Compose                             │
├─────────────────────────────────────┤
│ To: [alice@x.com, bob@y.com______]  │
│ Subject: [________________________] │
│ Body:                               │
│ ┌─────────────────────────────────┐ │
│ │                                 │ │
│ │                                 │ │
│ └─────────────────────────────────┘ │
│ Attachments: [Choose Files] 📎 2 files
├─────────────────────────────────────┤
│ [Send Encrypted] (Primary)          │
└─────────────────────────────────────┘
```
- Validates all recipients have accepted keys
- Shows error if missing keys with list of addresses
- File input accepts multiple, shows count
- 9 MB total attachment limit enforced client-side

### 6.6 Contacts (`/contacts`) 👥
```
┌─────────────────────────────────────┐
│ Quantum secure mail  [Inbox] [Compose] [Contacts 2] [Settings]  [me@x.com] [Lock]
├─────────────────────────────────────┤
│ Contacts                    [Refresh]│
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Your Public Key                 │ │
│ │ me@example.com                  │ │
│ │ ABCD-EFGH-IJKL-MNOP-QRST-UVWX...│ │
│ │ [Download .json] [Email My Key] │ │
│ └─────────────────────────────────┘ │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Pending Key Offers              │ │
│ ├─────────────────────────────────┤ │
│ │ alice@example.com  NEW          │ │
│ │ Fingerprint: ABCD-EFGH-...      │ │
│ │ From header matches: ✅ Yes     │ │
│ │ [☑ I verified fingerprint] [Accept] [Replace] [Accept & Reply] │
│ └─────────────────────────────────┘ │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Trusted Contacts                │ │
│ ├─────────────────────────────────┤ │
│ │ bob@example.com  ABCD-EFGH-...  │ │
│ │ carol@z.com      WXYZ-1234-...  │ │
│ └─────────────────────────────────┘ │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Import Public Key               │ │
│ │ Paste JSON or upload .json file │ │
│ │ [☑ I verified fingerprint] [Import] │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```
- Three sections: Your Key, Pending Offers, Trusted Contacts
- Pending: state badges (NEW / CHANGED), header match indicator
- Accept requires verification checkbox
- "Accept & Reply" sends your key back automatically

### 6.7 Settings (`/settings`) ⚙️
```
┌─────────────────────────────────────┐
│ Quantum secure mail  [Inbox] [Compose] [Contacts] [Settings]  [me@x.com] [Lock]
├─────────────────────────────────────┤
│ Settings                            │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Mail Server Configuration       │ │
│ ├─────────────────────────────────┤ │
│ │ Provider: [Custom ▼]            │ │
│ │ SMTP Host: [smtp.gmail.com____] │ │
│ │ SMTP Port: [  587  ]            │ │
│ │ SMTP Security: [STARTTLS ▼]     │ │
│ │ IMAP Host: [imap.gmail.com____] │ │
│ │ IMAP Port: [  993  ]            │ │
│ │ IMAP Security: [SSL ▼]          │ │
│ │ Username: [me@gmail.com________]│ │
│ │ App Password: [________________]│ │
│ │ [Test Connection] [Save]        │ │
│ └─────────────────────────────────┘ │
├─────────────────────────────────────┤
│ ┌─────────────────────────────────┐ │
│ │ Account Info                    │ │
│ ├─────────────────────────────────┤ │
│ │ Address: me@example.com         │ │
│ │ Fingerprint: ABCD-EFGH-...      │ │
│ │ Suite: X25519+ML-KEM-768 / ...  │ │
│ │ Mail password stored: ✅ Yes    │ │
│ └─────────────────────────────────┘ │
└─────────────────────────────────────┘
```
- Test Connection: checks SMTP + IMAP, shows result in flash
- Save: updates config, re-seals mail password if changed
- App password field shows •••• if stored, empty to keep current

---

## 7. Interaction Patterns 🔄

### 7.1 Key Verification Flow 🔐
```
User receives key offer
        │
        ▼
┌───────────────────┐
│ Compare fingerprint │
│ over phone/in-person│
└─────────┬─────────┘
          │
    ┌─────┴─────┐
    ▼           ▼
 Match?      Mismatch?
    │           │
    ▼           ▼
[Accept]   [Replace] (with warning)
    │
    ▼
Optional: [Reply with my key]
```

### 7.2 Send Message Flow 📤
```
Compose → Validate recipients have keys
                │
        ┌───────┴───────┐
        ▼               ▼
   All have keys   Missing keys
        │               │
        ▼               ▼
Encrypt & Send    Show error with
                  list of addresses
```

### 7.3 Session Management 🔒
```
Login → Unlock keys in memory
    │
    ├─ 15 min idle → Auto-lock (drop keys, destroy session)
    ├─ Manual Lock → Same
    └─ 5 failed passwords → 1 min lockout
```

---

## 8. Accessibility (WCAG AA) ♿

### Keyboard Navigation ⌨️
- All interactive elements reachable via Tab
- Focus visible: `outline: 2px solid var(--accent); outline-offset: 2px;`
- Skip link: `<a href="#main" class="skip-link">Skip to main content</a>`

### Screen Readers 🔊
- Semantic HTML: `<header>`, `<main>`, `<nav>`, `<section>`, `<form>`
- Labels on all inputs (`<label for="id">` or wrapping)
- Status messages via `aria-live="polite"` regions
- Badges: `role="status" aria-label="Verified: both signatures match"`

### Color Contrast 🎨
| Pair | Ratio | Meets AA? |
|------|-------|-----------|
| `--text` on `--bg` | 12.6:1 | ✅ |
| `--muted` on `--bg` | 4.8:1 | ✅ (large text) |
| `--accent` on `--card` | 5.2:1 | ✅ |
| `--ok` on `--ok-bg` | 6.1:1 | ✅ |
| `--warn` on `--warn-bg` | 5.8:1 | ✅ |
| `--bad` on `--bad-bg` | 5.9:1 | ✅ |

### Reduced Motion 🎬
```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

---

## 9. Responsive Breakpoints 📱

| Breakpoint | Width | Adjustments |
|------------|-------|-------------|
| Mobile 📱 | < 480px | Stack header nav, full-width cards, fingerprint wraps |
| Tablet 📟 | 480-768px | Side-by-side form fields, compact list rows |
| Desktop 🖥️ | > 768px | Full layout as designed |

```css
@media (max-width: 480px) {
  .top nav { display: none; }  /* Could add hamburger menu */
  .from { flex: 0 0 140px; font-size: 13px; }
  .fp { font-size: 13px; }
  main { padding: 0 12px 40px; }
}
```

---

## 10. JavaScript (app.js) Guidelines ⚡

### Current Features
- **Auto-refresh** 🔄 inbox every 30s (configurable via `REFRESH_AFTER`)
- **Form validation** ✅ before submit (required fields, email format)
- **File input** 📁 preview (show selected filenames)
- **CSRF token** 🛡️ auto-included in all POST forms

### Patterns
```javascript
// Flash auto-dismiss
setTimeout(() => flash.remove(), 5000);

// Confirm destructive actions
if (!confirm('Replace key? Verify new fingerprint first.')) return false;

// Keyboard shortcuts
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeModal();
});
```

### No External Dependencies 📦
- Vanilla ES6+ only
- No jQuery, no frameworks
- Minimal, auditable code

---

## 11. Security UI Requirements 🔒

### Never Show 🚫
- Private keys (any format)
- Decrypted mail passwords
- Session tokens in URL
- Stack traces or internal errors

### Always Show ✅
- Verification status on every message
- Fingerprint for key comparison
- Warning on key change
- "Lock" button prominently in header

### Visual Indicators
- 🔒 Locked state: header shows "Lock" button, account email
- 🔓 Unlocked: full nav visible
- ⚠️ Key mismatch: red badge, cannot send to that contact
- ✅ Verified: green badge, safe to reply

---

## 12. Icon System (Text-Based) 🎯

| Concept | Representation |
|---------|----------------|
| Verified | ✅ or "Verified" badge |
| Warning | ⚠️ or "Unverified sender" |
| Error | ❌ or "Key mismatch" |
| Info | ℹ️ or "Key request" |
| Attachment | 📎 or "N file(s)" |
| Lock | "Lock" button text |
| Key | "Email My Key" / "Download .json" |
| Refresh | "Refresh" button |

*No icon fonts or SVGs - uses Unicode/emoji for zero dependencies*

---

## 13. Error States ⚠️

### Inline Validation
```html
<label>
  Email Address
  <input type="email" required>
  <span class="error">Enter a valid email address</span>
</label>
```

### Toast/Flash
```html
<div class="flash error" role="alert">
  Wrong password. 4 attempts remaining before lockout.
</div>
```

### Page-Level
```html
<div class="card">
  <h2>Could not connect</h2>
  <p class="muted">IMAP: Connection refused. Check host/port.</p>
  <a href="/settings" class="button">Fix Settings</a>
</div>
```

---

## 14. Print Styles 🖨️
```css
@media print {
  .top, .bar, button, .flash, .security { display: none !important; }
  main { max-width: none; padding: 0; }
  .card { border: none; box-shadow: none; }
  pre.body { white-space: pre-wrap; }
}
```

---

## 15. Design Tokens Summary (JSON) 📋

```json
{
  "colors": {
    "bg": "#f6f5f1",
    "card": "#ffffff",
    "text": "#1f1f1d",
    "muted": "#6b6a64",
    "line": "#e3e1da",
    "accent": "#1f5fae",
    "success": { "bg": "#e6f3e8", "fg": "#1f6b2c" },
    "warning": { "bg": "#fbf0d6", "fg": "#7a5200" },
    "error": { "bg": "#fbe4e2", "fg": "#9b1c1c" },
    "info": { "bg": "#e3edf9", "fg": "#1b4f8c" }
  },
  "spacing": { "unit": 4, "card": 24, "container": 860 },
  "typography": {
    "font": "system-ui, -apple-system, Segoe UI, sans-serif",
    "mono": "ui-monospace, SF Mono, Menlo, monospace",
    "scale": { "h1": 22, "h2": 17, "body": 15, "small": 13, "badge": 12 }
  },
  "radius": { "sm": 6, "md": 8, "lg": 12 },
  "shadows": { "focus": "0 0 0 3px color-mix(in srgb, var(--accent) 30%, transparent)" }
}
```