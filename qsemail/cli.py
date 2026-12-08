"""Command line interface:  python -m qsemail <command> ..."""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from .client import QSEClient
from .crypto import PublicBundle, QSEError
from .keystore import Account, list_accounts
from .transport import LocalTransport, MailConfig, SmtpImapTransport

STATUS_LABEL = {
    "valid": "VERIFIED",
    "unknown-sender": "UNVERIFIED (unknown sender)",
    "sender-key-mismatch": "WARNING: KEY MISMATCH",
    "invalid-signature": "WARNING: BAD SIGNATURE",
    "recipient-mismatch": "WARNING: ADDRESSED TO SOMEONE ELSE",
}


def _home(args) -> Path:
    return Path(args.home or os.environ.get("QSE_HOME") or Path.home() / ".qsemail")


def _password(prompt="Password: ", confirm=False) -> str:
    env = os.environ.get("QSE_PASSWORD")
    if env:
        return env
    pw = getpass.getpass(prompt)
    if confirm and getpass.getpass("Repeat password: ") != pw:
        raise QSEError("passwords do not match")
    return pw


def _account(args) -> Account:
    home = _home(args)
    addr = args.account or os.environ.get("QSE_ACCOUNT")
    if not addr:
        found = list_accounts(home)
        if len(found) == 1:
            addr = found[0]
        else:
            raise QSEError("choose an account with --account (found: %s)" % (", ".join(found) or "none"))
    return Account(home, addr)


def _transport(args, account: Account):
    mode = args.transport
    if mode == "auto":
        mode = "mail" if account.transport_path.exists() else "local"
    if mode == "local":
        return LocalTransport(_home(args) / "localmail", account.address)
    if not account.transport_path.exists():
        raise QSEError("mail transport not configured (run `configure-mail`)")
    pw = os.environ.get("QSE_MAIL_PASSWORD") or getpass.getpass("Mail account (app) password: ")
    return SmtpImapTransport(MailConfig.load(account.transport_path), pw, cache_dir=account.dir / "cache")


def _client(args):
    account = _account(args)
    identity = account.load(_password())
    return account, QSEClient(account, identity, _transport(args, account))


# ---------------------------------------------------------------- commands


def cmd_init(args):
    acct = Account(_home(args), args.address)
    acct.create(_password("Choose a password (min 8 chars): ", confirm=True))
    b = acct.public_bundle()
    print(f"Created account {b.address}")
    print(f"Fingerprint: {b.short_fingerprint()}")
    print(f"Keys stored in {acct.dir}  (private keys encrypted with your password)")


def cmd_whoami(args):
    b = _account(args).public_bundle()
    print(f"{b.address}\nFingerprint: {b.short_fingerprint()}\nSuite: X25519+ML-KEM-768 / Ed25519+ML-DSA-65 / AES-256-GCM")


def cmd_export_pub(args):
    acct = _account(args)
    text = json.dumps(acct.public_bundle().to_dict(), indent=2)
    if args.out:
        Path(args.out).write_text(text)
        print(f"Wrote {args.out}  (fingerprint {acct.public_bundle().short_fingerprint()})")
    else:
        print(text)


def cmd_import_pub(args):
    acct = _account(args)
    bundle = PublicBundle.from_dict(json.loads(Path(args.file).read_text()))
    print(f"Contact : {bundle.address}\nFingerprint: {bundle.short_fingerprint()}")
    if not args.yes:
        print("Verify this fingerprint with the contact over a trusted channel (phone, in person).")
        if input("Trust this key? [y/N] ").strip().lower() != "y":
            print("Not imported.")
            return
    print(acct.add_contact(bundle, force=args.force).capitalize() + ".")


def cmd_contacts(args):
    contacts = _account(args).list_contacts()
    if not contacts:
        print("No contacts yet. Use `import-pub`.")
    for b in contacts:
        print(f"{b.address:<32} {b.short_fingerprint()}")


def cmd_send(args):
    _, client = _client(args)
    body = Path(args.body_file).read_text() if args.body_file else (args.body or sys.stdin.read())
    attachments = [(Path(p).name, Path(p).read_bytes()) for p in (args.attach or [])]
    to = [a for chunk in args.to for a in chunk.split(",") if a.strip()]
    mid = client.send(to, args.subject, body, attachments, include_self=not args.no_self)
    print(f"Sent encrypted message {mid[:12]} to {', '.join(to)}")


def _print_message(m, show_body=True):
    print(f"From    : {m.sender}")
    print(f"To      : {', '.join(m.to)}")
    print(f"Date    : {m.sent_at}")
    print(f"Subject : {m.subject}")
    print(f"Security: {STATUS_LABEL.get(m.status, m.status)} - {m.detail}")
    if m.attachments:
        print("Attached: " + ", ".join(f"{n} ({len(d)} bytes)" for n, d in m.attachments))
    if show_body:
        print("-" * 60)
        print(m.body)


def cmd_inbox(args):
    _, client = _client(args)
    entries = client.inbox()
    if not entries:
        print("Inbox is empty.")
    for e in entries:
        if e.kind == "key" and e.offer:
            print(f"{e.msg_id}\n   [KEY REQUEST] {e.offer.address}  fingerprint {e.offer.short_fingerprint()}")
        elif e.message:
            tag = STATUS_LABEL.get(e.message.status, e.message.status)
            print(f"{e.msg_id}\n   [{tag}] {e.message.sender}: {e.message.subject}")
        else:
            print(f"{e.msg_id}\n   [UNREADABLE] {e.header_from} - {e.error}")


def cmd_read(args):
    _, client = _client(args)
    msg = client.read(args.id)
    _print_message(msg)
    if args.save_attachments and msg.attachments:
        for p in client.save_attachments(msg, Path(args.save_attachments)):
            print(f"Saved attachment -> {p}")


def cmd_configure_mail(args):
    acct = _account(args)
    cfg = MailConfig(
        smtp_host=args.smtp_host,
        smtp_port=args.smtp_port,
        smtp_security=args.smtp_security,
        imap_host=args.imap_host or "",
        imap_port=args.imap_port,
        imap_security=args.imap_security,
        username=args.username or acct.address,
    )
    cfg.save(acct.transport_path)
    print(f"Saved mail settings to {acct.transport_path} (password is NOT stored; set QSE_MAIL_PASSWORD or you'll be prompted).")


def cmd_web(args):
    from .webapp import create_app

    home = _home(args)
    home.mkdir(parents=True, exist_ok=True)
    app = create_app(home)
    print(f"Quantum secure mail is running at http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    print(f"Data folder: {home}")
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="qse", description="Quantum Secure Email client (hybrid post-quantum E2EE)")
    p.add_argument("--home", help="data directory (default ~/.qsemail or $QSE_HOME)")
    p.add_argument("-a", "--account", help="your address (default: the only account)")
    p.add_argument("--transport", choices=["auto", "local", "mail"], default="auto",
                   help="local = offline test mailbox; mail = real SMTP/IMAP (default: auto)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("web", help="start the web interface (recommended)")
    s.add_argument("--port", type=int, default=8765); s.set_defaults(fn=cmd_web)
    s = sub.add_parser("init", help="create an account and generate keys"); s.add_argument("address"); s.set_defaults(fn=cmd_init)
    s = sub.add_parser("whoami", help="show your address and fingerprint"); s.set_defaults(fn=cmd_whoami)
    s = sub.add_parser("export-pub", help="export your public key bundle"); s.add_argument("-o", "--out"); s.set_defaults(fn=cmd_export_pub)
    s = sub.add_parser("import-pub", help="add a contact from their public key bundle")
    s.add_argument("file"); s.add_argument("--yes", action="store_true", help="skip the fingerprint confirmation prompt")
    s.add_argument("--force", action="store_true", help="replace a contact whose key changed"); s.set_defaults(fn=cmd_import_pub)
    s = sub.add_parser("contacts", help="list contacts"); s.set_defaults(fn=cmd_contacts)

    s = sub.add_parser("send", help="encrypt and send a message")
    s.add_argument("--to", nargs="+", required=True, help="recipient(s), space or comma separated")
    s.add_argument("--subject", required=True)
    g = s.add_mutually_exclusive_group(); g.add_argument("--body"); g.add_argument("--body-file")
    s.add_argument("--attach", nargs="*", help="files to attach")
    s.add_argument("--no-self", action="store_true", help="do not also encrypt a copy to yourself")
    s.set_defaults(fn=cmd_send)

    s = sub.add_parser("inbox", help="list and decrypt your inbox"); s.set_defaults(fn=cmd_inbox)
    s = sub.add_parser("read", help="read one message"); s.add_argument("id"); s.add_argument("--save-attachments", metavar="DIR"); s.set_defaults(fn=cmd_read)

    s = sub.add_parser("configure-mail", help="use a real SMTP/IMAP provider")
    s.add_argument("--smtp-host", required=True); s.add_argument("--smtp-port", type=int, default=587)
    s.add_argument("--smtp-security", choices=["starttls", "ssl", "none"], default="starttls")
    s.add_argument("--imap-host"); s.add_argument("--imap-port", type=int, default=993)
    s.add_argument("--imap-security", choices=["ssl", "none"], default="ssl")
    s.add_argument("--username", help="login name (default: your address)"); s.set_defaults(fn=cmd_configure_mail)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.fn(args)
        return 0
    except QSEError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
