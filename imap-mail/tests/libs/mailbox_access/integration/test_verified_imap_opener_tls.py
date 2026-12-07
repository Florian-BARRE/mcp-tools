# ====== Code Summary ======
# VerifiedImapOpener against a real local TLS server with a self-signed certificate: by default
# the certificate is refused during the handshake, before LOGIN (the server receives no command);
# trusting that certificate reaches LOGIN, so the check is what stopped the first connection.

# ====== Standard Library Imports ======
from __future__ import annotations

import shutil
import socket
import ssl
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.mailbox_access import (
    MailboxAccount,
    ImapMailbox,
    MailboxCategory,
    VerifiedImapOpener,
)
from mcp_server_base import Refusal
from support.builders import PASSWORD
from support.fakes import LogCapture


def _account(port: int) -> MailboxAccount:
    return MailboxAccount(host="localhost", port=port, user="owner@example.com", password=PASSWORD)


@pytest.fixture
def certificate(tmp_path: Path) -> tuple[Path, Path]:
    if shutil.which("openssl") is None:
        pytest.skip("openssl is needed to make the test certificate")
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1"]
        + ["-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"]
        + ["-keyout", str(key), "-out", str(cert)],
        check=True,
        capture_output=True,
    )
    return cert, key


class TlsImapServer:
    """A one-connection IMAP server over TLS: greeting, CAPABILITY, then it records LOGIN."""

    received: list[bytes]

    def __init__(self, cert: Path, key: Path) -> None:
        self.received = []
        self._context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._context.load_cert_chain(cert, key)
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._thread = threading.Thread(target=self._serve, daemon=True)

    @property
    def port(self) -> int:
        return self._listener.getsockname()[1]

    def _serve(self) -> None:
        self._listener.settimeout(10)
        try:
            raw, _ = self._listener.accept()
            with self._context.wrap_socket(raw, server_side=True) as conn:
                conn.settimeout(10)
                conn.sendall(b"* OK test server ready\r\n")
                reader = conn.makefile("rb")
                for line in reader:
                    self.received.append(line)
                    tag = line.split(b" ", 1)[0]
                    if b"CAPABILITY" in line:
                        conn.sendall(b"* CAPABILITY IMAP4rev1\r\n" + tag + b" OK done\r\n")
                    else:
                        conn.sendall(tag + b" NO refused\r\n")
                        return
        except OSError:  # ssl.SSLError included
            return

    @contextmanager
    def running(self):
        self._thread.start()
        try:
            yield self
        finally:
            self._listener.close()
            self._thread.join(timeout=10)


def test_an_untrusted_certificate_is_refused_before_login(certificate):
    server = TlsImapServer(*certificate)
    mailbox = ImapMailbox(_account(server.port), 1000)  # the production opener
    with server.running(), LogCapture() as logs, pytest.raises(Refusal) as caught:
        with mailbox.open():
            pass
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    assert server.received == []
    assert "SSLCertVerificationError" in logs.text
    assert PASSWORD not in logs.text and "localhost" not in logs.text


def test_a_trusted_certificate_reaches_login(certificate):
    cert, _ = certificate
    server = TlsImapServer(*certificate)
    opener = VerifiedImapOpener(lambda: ssl.create_default_context(cafile=str(cert)))
    mailbox = ImapMailbox(_account(server.port), 1000, opener=opener)
    with server.running(), pytest.raises(Refusal) as caught:
        with mailbox.open():
            pass
    assert caught.value.category is MailboxCategory.MAILBOX_UNAVAILABLE
    assert any(b"LOGIN" in line for line in server.received)
