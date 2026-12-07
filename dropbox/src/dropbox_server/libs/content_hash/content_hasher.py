# ====== Code Summary ======
# ContentHasher: Dropbox's content hash of local bytes (SHA-256 of each 4 MiB block, then SHA-256
# of the concatenated block digests), fed incrementally, so a body is checked while it streams and
# a file already in the task folder is recognised as the same Dropbox file.

# ====== Standard Library Imports ======
from __future__ import annotations

import hashlib
from typing import BinaryIO, Final

# ====== Constants ======
BLOCK_SIZE: Final[int] = 4 * 1024 * 1024


class ContentHasher:
    """Compute one Dropbox content hash."""

    def __init__(self) -> None:
        self._overall = hashlib.sha256()
        self._block = hashlib.sha256()
        self._block_len = 0

    # =======================
    #   Public Methods
    # =======================
    def update(self, data: bytes) -> None:
        """Feed the next bytes."""
        view = memoryview(data)
        while view:
            take = min(BLOCK_SIZE - self._block_len, len(view))
            self._block.update(view[:take])
            self._block_len += take
            view = view[take:]
            if self._block_len == BLOCK_SIZE:
                self._overall.update(self._block.digest())
                self._block = hashlib.sha256()
                self._block_len = 0

    def hexdigest(self) -> str:
        """The hash of everything fed so far."""
        overall = self._overall.copy()
        if self._block_len:
            overall.update(self._block.digest())
        return overall.hexdigest()

    @classmethod
    def of_bytes(cls, data: bytes) -> str:
        """The content hash of `data`."""
        hasher = cls()
        hasher.update(data)
        return hasher.hexdigest()

    @classmethod
    def of_exactly(cls, handle: BinaryIO, size: int) -> str | None:
        """The content hash of an open file that must hold exactly `size` bytes.

        Args:
            handle (BinaryIO): The open file, at its start.
            size (int): The size it must have.

        Returns:
            str | None: The hash; None when the file holds fewer or more bytes (it changed).

        Raises:
            OSError: If the file cannot be read.
        """
        hasher = cls()
        left = size
        while left > 0 and (chunk := handle.read(min(BLOCK_SIZE, left))):
            hasher.update(chunk)
            left -= len(chunk)
        if left != 0 or handle.read(1):
            return None
        return hasher.hexdigest()
