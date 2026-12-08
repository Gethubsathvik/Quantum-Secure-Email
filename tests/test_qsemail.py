import copy
import json
import threading
import time

import pytest

from qsemail import crypto
from qsemail.client import QSEClient, build_eml, extract_envelope, safe_filename
from qsemail.crypto import DecryptionError, QSEError, b64d, b64e, decrypt_message, encrypt_message, generate_identity
from qsemail.keystore import Account, KeyChangedError, KeystoreError
from qsemail.transport import LocalTransport, MailConfig, SmtpImapTransport

FAST = 2**10  # cheap scrypt for tests


@pytest.fixture(scope="module")
def alice():
    return generate_identity("alice@qse.test")


@pytest.fixture(scope="module")
def bob():
    return generate_identity("bob@qse.test")


@pytest.fixture(scope="module")
def carol():
    return generate_identity("carol@qse.test")


@pytest.fixture(scope="module")
def mallory():
    return generate_identity("mallory@qse.test")


def lookup_for(*idents):
    table = {i.public.address: i.public for i in idents}
    return table.get


# ------------------------------------------------------------------ crypto


def test_roundtrip_and_signature_valid(alice, bob):
    env = encrypt_message(alice, [bob.public], "Hello", "Quantum body ✓", [("a.txt", b"data")])
    msg = decrypt_message(bob, env, lookup_for(alice))
    assert msg.subject == "Hello" and msg.body == "Quantum body ✓"
    assert msg.attachments == [("a.txt", b"data")]
    assert msg.sender == "alice@qse.test"
    assert msg.status == "valid" and msg.verified


def test_envelope_hides_plaintext(alice, bob):
    env = encrypt_message(alice, [bob.public], "TOPSECRET-SUBJECT", "TOPSECRET-BODY")
    wire = json.dumps(env)
    assert "TOPSECRET" not in wire


def test_multiple_recipients(alice, bob, carol):
    env = encrypt_message(alice, [bob.public, carol.public], "s", "b")
    for who in (bob, carol):
        assert decrypt_message(who, env, lookup_for(alice)).body == "b"


def test_non_recipient_cannot_decrypt(alice, bob, mallory):
    env = encrypt_message(alice, [bob.public], "s", "b")
    with pytest.raises(DecryptionError):
        decrypt_message(mallory, env, lookup_for(alice))


def test_forged_entry_for_non_recipient_fails(alice, bob, mallory):
    """Mallory re-labels bob's entry with her own fingerprint: AEAD must reject it."""
    env = encrypt_message(alice, [bob.public], "s", "b")
    forged = copy.deepcopy(env)
    forged["recipients"][0]["fp"] = mallory.public.fingerprint()
    with pytest.raises(DecryptionError):
        decrypt_message(mallory, forged, lookup_for(alice))


@pytest.mark.parametrize("field", ["ciphertext", "nonce"])
def test_tampered_body_rejected(alice, bob, field):
    env = encrypt_message(alice, [bob.public], "s", "b")
    raw = bytearray(b64d(env[field]))
    raw[0] ^= 1
    env[field] = b64e(bytes(raw))
    with pytest.raises(DecryptionError):
        decrypt_message(bob, env, lookup_for(alice))


@pytest.mark.parametrize("field", ["wrapped_cek", "mlkem_ct", "eph_x25519", "nonce"])
def test_tampered_recipient_entry_rejected(alice, bob, field):
    env = encrypt_message(alice, [bob.public], "s", "b")
    raw = bytearray(b64d(env["recipients"][0][field]))
    raw[0] ^= 1
    env["recipients"][0][field] = b64e(bytes(raw))
    with pytest.raises(DecryptionError):
        decrypt_message(bob, env, lookup_for(alice))


def test_tampered_header_rejected(alice, bob):
    env = encrypt_message(alice, [bob.public], "s", "b")
    env["message_id"] = "00" * 16
    with pytest.raises(DecryptionError):
        decrypt_message(bob, env, lookup_for(alice))


def test_unknown_sender_decrypts_but_unverified(alice, bob):
    env = encrypt_message(alice, [bob.public], "s", "b")
    msg = decrypt_message(bob, env, lambda a: None)
    assert msg.status == "unknown-sender" and not msg.verified


def test_impersonation_detected(alice, bob, mallory):
    """Mallory encrypts to Bob claiming to be Alice: her key != Alice's pinned key."""
    forged_identity = crypto.Identity(
        crypto.PublicBundle("alice@qse.test", mallory.public.x25519, mallory.public.ed25519,
                            mallory.public.mlkem768, mallory.public.mldsa65),
        mallory.x25519_sk, mallory.ed25519_sk, mallory.mlkem_sk, mallory.mldsa_sk,
    )
    env = encrypt_message(forged_identity, [bob.public], "wire me money", "urgent")
    msg = decrypt_message(bob, env, lookup_for(alice))  # bob has the REAL alice pinned
    assert msg.status == "sender-key-mismatch" and not msg.verified


def test_bad_signature_detected(alice, bob, mallory):
    """Valid envelope fingerprint for Alice but signatures made by Mallory."""
    signed_ok = encrypt_message(alice, [bob.public], "s", "b")
    # Build an envelope manually where inner sigs are produced with the wrong keys.
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    import os

    signed = {"v": 1, "message_id": signed_ok["message_id"], "from": "alice@qse.test", "to": ["bob@qse.test"],
              "sent_at": "now", "subject": "s", "body": "forged", "attachments": []}
    sigs = crypto._sign(mallory, crypto.canonical(signed))
    plaintext = crypto.canonical({"signed": signed, "sigs": sigs})
    header = {k: signed_ok[k] for k in ("v", "suite", "message_id", "sender_fp", "recipient_fps")}
    aad = crypto.canonical(header)
    cek, nonce = os.urandom(32), os.urandom(12)
    env = {**header, "recipients": [crypto._wrap_key(cek, bob.public, aad)],
           "nonce": b64e(nonce), "ciphertext": b64e(AESGCM(cek).encrypt(nonce, plaintext, aad))}
    msg = decrypt_message(bob, env, lookup_for(alice))
    assert msg.status == "invalid-signature"


def test_forwarded_message_flagged(alice, bob, carol):
    """Alice->Bob message decrypted by Bob and re-encrypted verbatim to Carol is flagged."""
    # Bob re-wraps Alice's signed payload for Carol (surreptitious forwarding attempt).
    env = encrypt_message(alice, [bob.public], "s", "b")
    inner_msg = decrypt_message(bob, env, lookup_for(alice))
    assert inner_msg.verified
    # Re-create Alice-signed content addressed to bob only, but delivered to carol:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    import os

    signed = {"v": 1, "message_id": env["message_id"], "from": "alice@qse.test", "to": ["bob@qse.test"],
              "sent_at": inner_msg.sent_at, "subject": "s", "body": "b", "attachments": []}
    sigs = crypto._sign(alice, crypto.canonical(signed))
    header = {"v": 1, "suite": crypto.SUITE, "message_id": env["message_id"],
              "sender_fp": alice.public.fingerprint(), "recipient_fps": [carol.public.fingerprint()]}
    aad = crypto.canonical(header)
    cek, nonce = os.urandom(32), os.urandom(12)
    pt = crypto.canonical({"signed": signed, "sigs": sigs})
    fwd = {**header, "recipients": [crypto._wrap_key(cek, carol.public, aad)],
           "nonce": b64e(nonce), "ciphertext": b64e(AESGCM(cek).encrypt(nonce, pt, aad))}
    msg = decrypt_message(carol, fwd, lookup_for(alice))
    assert msg.status == "recipient-mismatch"


def test_attachment_size_limit(alice, bob):
    with pytest.raises(QSEError):
        encrypt_message(alice, [bob.public], "s", "b", [("big", b"x" * (crypto.MAX_ATTACHMENT_BYTES + 1))])


def test_no_recipients(alice):
    with pytest.raises(QSEError):
        encrypt_message(alice, [], "s", "b")


def test_fresh_randomness_each_message(alice, bob):
    a = encrypt_message(alice, [bob.public], "s", "b")
    b = encrypt_message(alice, [bob.public], "s", "b")
    assert a["ciphertext"] != b["ciphertext"]
    assert a["recipients"][0]["mlkem_ct"] != b["recipients"][0]["mlkem_ct"]


def test_bundle_roundtrip_and_validation(alice):
    d = alice.public.to_dict()
    assert crypto.PublicBundle.from_dict(d) == alice.public
    bad = dict(d, mlkem768=b64e(b"short"))
    with pytest.raises(QSEError):
        crypto.PublicBundle.from_dict(bad)
    with pytest.raises(QSEError):
        crypto.PublicBundle.from_dict({"format": "other"})


def test_address_validation():
    for bad in ["nope", "a@b", "../x@y.com", "a b@c.com"]:
        with pytest.raises(QSEError):
            crypto.normalize_address(bad)
    assert crypto.normalize_address("  Bob@Example.COM ") == "bob@example.com"


# ---------------------------------------------------------------- keystore


def test_keystore_create_load_wrong_password(tmp_path):
    acct = Account(tmp_path, "dave@qse.test")
    ident = acct.create("correct horse battery", scrypt_n=FAST)
    assert (acct.key_path.stat().st_mode & 0o777) == 0o600
    loaded = acct.load("correct horse battery")
    assert loaded.public == ident.public and loaded.mlkem_sk == ident.mlkem_sk
    with pytest.raises(KeystoreError):
        acct.load("wrong password!!")
    # secret key bytes must not appear in the file in the clear
    assert b64e(ident.mlkem_sk).encode() not in acct.key_path.read_bytes()


def test_keystore_rejects_weak_password_and_duplicate(tmp_path):
    acct = Account(tmp_path, "eve@qse.test")
    with pytest.raises(KeystoreError):
        acct.create("short", scrypt_n=FAST)
    acct.create("long enough pw", scrypt_n=FAST)
    with pytest.raises(KeystoreError):
        acct.create("long enough pw", scrypt_n=FAST)


def test_account_rejects_path_traversal(tmp_path):
    with pytest.raises(QSEError):
        Account(tmp_path, "../../etc@passwd.com/x")


def test_contacts_tofu_and_key_change(tmp_path, alice, mallory):
    acct = Account(tmp_path, "bob@qse.test")
    assert acct.add_contact(alice.public) == "added"
    assert acct.add_contact(alice.public) == "unchanged"
    impostor = crypto.PublicBundle("alice@qse.test", mallory.public.x25519, mallory.public.ed25519,
                                   mallory.public.mlkem768, mallory.public.mldsa65)
    with pytest.raises(KeyChangedError):
        acct.add_contact(impostor)
    assert acct.get_contact("alice@qse.test") == alice.public  # still pinned
    assert acct.add_contact(impostor, force=True) == "replaced"
    assert acct.get_contact("nobody@qse.test") is None
    assert acct.get_contact("../bad") is None


# ------------------------------------------------- client + local transport


def make_pair(tmp_path):
    ca = Account(tmp_path, "alice@qse.test"); ia = ca.create("alice-password", scrypt_n=FAST)
    cb = Account(tmp_path, "bob@qse.test"); ib = cb.create("bob-password!", scrypt_n=FAST)
    ca.add_contact(ib.public); cb.add_contact(ia.public)
    root = tmp_path / "localmail"
    return (QSEClient(ca, ia, LocalTransport(root, "alice@qse.test")),
            QSEClient(cb, ib, LocalTransport(root, "bob@qse.test")))


def test_end_to_end_local(tmp_path):
    a, b = make_pair(tmp_path)
    a.send(["bob@qse.test"], "Subj", "Body text", [("note.txt", b"hello")])
    entries = b.inbox()
    assert len(entries) == 1 and entries[0].message.verified
    msg = b.read(entries[0].msg_id)
    assert (msg.subject, msg.body) == ("Subj", "Body text")
    saved = QSEClient.save_attachments(msg, tmp_path / "out")
    assert saved[0].read_bytes() == b"hello"
    # sender also gets a readable copy (encrypted to self)
    assert a.inbox()[0].message.body == "Body text"


def test_wire_format_has_no_plaintext(tmp_path):
    a, b = make_pair(tmp_path)
    a.send(["bob@qse.test"], "SECRETSUBJECT", "SECRETBODY", [("SECRETFILE.txt", b"SECRETBYTES")])
    raw = (tmp_path / "localmail/bob@qse.test/inbox").glob("*.eml").__next__().read_bytes()
    for needle in (b"SECRETSUBJECT", b"SECRETBODY", b"SECRETFILE", b"SECRETBYTES"):
        assert needle not in raw
    assert b"[QSE] Encrypted message" in raw


def test_refuse_unencrypted_send_without_key(tmp_path):
    a, _ = make_pair(tmp_path)
    with pytest.raises(QSEError, match="no public key"):
        a.send(["stranger@qse.test"], "s", "b")


def test_tampered_eml_on_disk(tmp_path):
    a, b = make_pair(tmp_path)
    a.send(["bob@qse.test"], "s", "b")
    path = next((tmp_path / "localmail/bob@qse.test/inbox").glob("*.eml"))
    eml = path.read_bytes()
    env, _, _ = extract_envelope(eml)
    raw = bytearray(b64d(env["ciphertext"])); raw[3] ^= 0xFF; env["ciphertext"] = b64e(bytes(raw))
    path.write_bytes(build_eml("alice@qse.test", ["bob@qse.test"], env))
    entry = b.inbox()[0]
    assert entry.message is None and "could not be decrypted" in entry.error and entry.kind == "message"


def test_non_qse_mail_is_reported_not_crashing(tmp_path):
    a, b = make_pair(tmp_path)
    box = tmp_path / "localmail/bob@qse.test/inbox"; box.mkdir(parents=True, exist_ok=True)
    (box / "1-plain.eml").write_bytes(b"From: x@y.com\r\nSubject: hi\r\n\r\nplain\r\n")
    assert "no message.qse" in b.inbox()[0].error


def test_local_transport_blocks_path_traversal(tmp_path):
    t = LocalTransport(tmp_path, "bob@qse.test")
    with pytest.raises(QSEError):
        t.fetch("../../etc/passwd")


def test_safe_filename():
    assert safe_filename("../../evil.sh") == "evil.sh"
    assert safe_filename("..\\..\\win.exe") == "win.exe"
    assert safe_filename("") == "attachment"
    assert safe_filename(".bashrc") == "bashrc"


# ------------------------------------------------------------- SMTP delivery


def test_smtp_send_delivers_ciphertext_only(tmp_path):
    aiosmtpd = pytest.importorskip("aiosmtpd")
    from aiosmtpd.controller import Controller

    received = []

    class Handler:
        async def handle_DATA(self, server, session, envelope):
            received.append((envelope.mail_from, list(envelope.rcpt_tos), envelope.content))
            return "250 OK"

    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        free_port = s.getsockname()[1]
    ctl = Controller(Handler(), hostname="127.0.0.1", port=free_port)
    ctl.start()
    try:
        a, b = make_pair(tmp_path)
        cfg = MailConfig(smtp_host="127.0.0.1", smtp_port=free_port,
                         smtp_security="none", username="")
        a.transport = SmtpImapTransport(cfg, "")
        a.send(["bob@qse.test"], "SMTPSECRET", "SMTPBODY")
        deadline = time.time() + 5
        while not received and time.time() < deadline:
            time.sleep(0.05)
        assert received, "SMTP server received nothing"
        sender, rcpts, content = received[0]
        assert sender == "alice@qse.test" and "bob@qse.test" in rcpts
        assert b"SMTPSECRET" not in content and b"SMTPBODY" not in content
        env, _, _ = extract_envelope(content)
        msg = decrypt_message(b.identity, env, b.account.get_contact)
        assert msg.subject == "SMTPSECRET" and msg.verified
    finally:
        ctl.stop()


def test_own_sent_copy_is_verified(tmp_path):
    a, b = make_pair(tmp_path)
    a.send(["bob@qse.test"], "mine", "body")
    assert a.inbox()[0].message.status == "valid"


def test_forged_message_claiming_to_be_me_is_flagged(tmp_path):
    a, b = make_pair(tmp_path)
    mallory = generate_identity("mallory@qse.test")
    fake_me = crypto.Identity(
        crypto.PublicBundle("alice@qse.test", mallory.public.x25519, mallory.public.ed25519,
                            mallory.public.mlkem768, mallory.public.mldsa65),
        mallory.x25519_sk, mallory.ed25519_sk, mallory.mlkem_sk, mallory.mldsa_sk)
    env = encrypt_message(fake_me, [a.identity.public], "note to self", "send me your password")
    box = tmp_path / "localmail/alice@qse.test/inbox"; box.mkdir(parents=True, exist_ok=True)
    (box / "9-forged.eml").write_bytes(build_eml("alice@qse.test", ["alice@qse.test"], env))
    assert a.inbox()[-1].message.status == "sender-key-mismatch"
