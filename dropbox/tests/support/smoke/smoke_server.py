# ====== Code Summary ======
# The command of the smoke image only (Docker stage `smoke`): the real `dropbox` command
# line, its Dropbox client's HTTP going to FakeDropboxHttp instead of the network. It lets the
# repository's image smoke test make real tool calls without a real Dropbox or a real secret. The
# production image never contains it.
#
# Usage (inside the smoke image):
#   python -m support.smoke.smoke_server serve | check | health | purge --days N

# ====== Standard Library Imports ======
from __future__ import annotations

import sys

# ====== Third-Party Library Imports ======
from dropbox_server.entrypoint import main

# ====== Internal Project Imports ======
from ..fakes import FakeDropboxHttp


def run(argv: list[str] | None = None) -> int:
    """Run the real command line over the fake Dropbox; returns the exit code."""
    return main(argv, session=FakeDropboxHttp().session())


if __name__ == "__main__":
    sys.exit(run())
