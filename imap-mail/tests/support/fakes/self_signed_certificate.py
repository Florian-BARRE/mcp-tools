# ====== Code Summary ======
# SelfSignedCertificate: a throwaway certificate for localhost made by openssl at test time, for
# the in-process TLS servers of the integration tests (never a real certificate or key).

# ====== Standard Library Imports ======
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class SelfSignedCertificate:
    """Make a certificate and its key in a folder."""

    @staticmethod
    def available() -> bool:
        """True when openssl is installed."""
        return shutil.which("openssl") is not None

    @staticmethod
    def make(folder: Path) -> tuple[Path, Path]:
        """(certificate, key) for CN=localhost, valid one day."""
        cert, key = folder / "cert.pem", folder / "key.pem"
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1"]
            + ["-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"]
            + ["-keyout", str(key), "-out", str(cert)],
            check=True,
            capture_output=True,
        )
        return cert, key
