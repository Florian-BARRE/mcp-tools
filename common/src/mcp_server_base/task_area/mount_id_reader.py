# ====== Code Summary ======
# MountIdReader: the mount a descriptor lives on (`mnt_id` of /proc/self/fdinfo), so a walk can
# refuse to cross into another mount under a task root, bind mounts of the same filesystem included
# (they share st_dev, not mnt_id). Fails closed: an unreadable mount id is a disk error, never "same
# mount".

# ====== Standard Library Imports ======
from __future__ import annotations

from typing import Final

# ====== Local Project Imports ======
from ..refusal import CommonCategory, Refusal

# ====== Constants ======
_FIELD: Final[str] = "mnt_id:"
_MAX_FDINFO_BYTES: Final[int] = 4096


class MountIdReader:
    """Read the mount id of open descriptors (Linux)."""

    def of(self, fd: int) -> int:
        """The mount id of `fd`.

        Args:
            fd (int): An open descriptor.

        Returns:
            int: Its mount id.

        Raises:
            Refusal: DISK_ERROR when /proc does not give it.
        """
        try:
            with open(f"/proc/self/fdinfo/{fd}", "rb") as handle:
                text = handle.read(_MAX_FDINFO_BYTES).decode("ascii", "replace")
        except OSError:
            raise Refusal(CommonCategory.DISK_ERROR) from None
        for line in text.splitlines():
            if line.startswith(_FIELD):
                value = line[len(_FIELD) :].strip()
                if value.isdigit():
                    return int(value)
        raise Refusal(CommonCategory.DISK_ERROR)
