# ====== Code Summary ======
# DraftFileReader: reads the files of one draft, only from the task's two folders: its outbox
# (`<outbox_root>/<task>/`, the files a client hands over) and its drop folder
# (`<drop_root>/<task>/`, the attachments this server saved). The client names each file
# `outbox/<path>` or `drop/<path>`; each read goes through common's TaskOutbox on that root
# (anchored walk, no link followed, regular single-link files on the root's mount). The type is
# checked by extension before the read and by content after it; the count, each size and the
# total of the draft are bounded while reading.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import CommonCategory, MountIdReader, Refusal, TaskId, TaskOutbox

# ====== Local Project Imports ======
from .draft_category import DraftCategory
from .draft_file import DraftFile
from .file_kind import FileKind

# ====== Constants ======
OUTBOX_PREFIX: Final[str] = "outbox/"
DROP_PREFIX: Final[str] = "drop/"
# The fixed ceiling of files per draft (attachments and inline images together): a setting may
# lower it, never raise it.
MAX_DRAFT_FILES: Final[int] = 10
# The name an HTML body uses for an inline image: anything outside this set becomes a dash.
_CID_UNSAFE: Final[re.Pattern[str]] = re.compile(r"[^A-Za-z0-9._-]")


@dataclass(frozen=True)
class DraftLimits:
    """The bounds of the files of one draft.

    Attributes:
        max_file_bytes (int): The largest file.
        max_total_bytes (int): The largest sum of the files.
        max_files (int): The most files (attachments and inline images together), at most
            MAX_DRAFT_FILES.

    Raises:
        ValueError: `max_files` outside 1..MAX_DRAFT_FILES.
    """

    max_file_bytes: int
    max_total_bytes: int
    max_files: int

    def __post_init__(self) -> None:
        if not 1 <= self.max_files <= MAX_DRAFT_FILES:
            raise ValueError(f"max_files must be between 1 and {MAX_DRAFT_FILES}")


class DraftFileReader(LoggerClass):
    """Read the files of drafts from the tasks' outbox and drop folders.

    Args:
        outbox_root (Path): The outbox root (the clients write there).
        drop_root (Path): The drop root (this server writes there).
        limits (DraftLimits): The bounds of one draft.
        mounts (MountIdReader | None): Reads mount ids (a double in tests).
    """

    _roots: dict[str, Path]
    _limits: DraftLimits
    _mounts: MountIdReader | None

    def __init__(
        self,
        outbox_root: Path,
        drop_root: Path,
        limits: DraftLimits,
        mounts: MountIdReader | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._roots = {OUTBOX_PREFIX: outbox_root, DROP_PREFIX: drop_root}
        self._limits = limits
        self._mounts = mounts

    # =======================
    #   Private Methods
    # =======================
    def _locate(self, raw: object) -> tuple[Path, str]:
        """The root and the path inside the task folder of a draft file."""
        if isinstance(raw, str):
            for prefix, root in self._roots.items():
                if raw.startswith(prefix):
                    return root, raw.removeprefix(prefix)
        raise Refusal(DraftCategory.BAD_AREA)

    def _read_one(self, task: TaskId, raw: str, inline: bool, budget: int) -> DraftFile:
        """One file, checked: area and type first (before any access), then size and content."""
        root, relative = self._locate(raw)
        name = PurePosixPath(relative).name
        kind = FileKind.from_name(name)
        if kind is None:
            raise Refusal(DraftCategory.FILE_TYPE_REFUSED)
        if inline and not kind.inline_ok:
            raise Refusal(DraftCategory.NOT_INLINE_IMAGE)
        reader = TaskOutbox(
            root,
            max_file_bytes=self._limits.max_file_bytes,
            max_total_bytes=budget,
            max_files=1,
            mounts=self._mounts,
        )
        try:
            (item,) = reader.read(task.value, [relative])
        except Refusal as refusal:
            over_total = budget < self._limits.max_file_bytes
            if refusal.category is CommonCategory.TOO_LARGE and over_total:
                raise Refusal(DraftCategory.TOTAL_TOO_LARGE) from None
            raise
        if not kind.matches(item.data):
            raise Refusal(DraftCategory.CONTENT_MISMATCH)
        cid = _CID_UNSAFE.sub("-", item.name) if inline else None
        self.logger.info(f"read draft file (kind={kind.name}, size={len(item.data)})")
        return DraftFile(raw, item.name, kind, item.data, cid)

    # =======================
    #   Public Methods
    # =======================
    @property
    def limits(self) -> DraftLimits:
        """The bounds of one draft."""
        return self._limits

    def read(
        self,
        task: str,
        attachments: list[str],
        inline_images: list[str],
        reserved_files: int = 0,
    ) -> tuple[list[DraftFile], list[DraftFile]]:
        """Read every asked file, or refuse the whole draft.

        Args:
            task (str): The client's task id.
            attachments (list[str]): The files to attach ("outbox/<path>" or "drop/<path>").
            inline_images (list[str]): The images shown inside the HTML body (same form).
            reserved_files (int): Other parts of the draft counted in the same ceiling (the
                messages it attaches).

        Returns:
            tuple[list[DraftFile], list[DraftFile]]: The attachments, then the inline images.

        Raises:
            Refusal: BAD_TASK, TOO_MANY_FILES, BAD_AREA, FILE_TYPE_REFUSED, NOT_INLINE_IMAGE,
                CONTENT_MISMATCH, DUPLICATE_INLINE, TOTAL_TOO_LARGE, or a CommonCategory of the
                task folders (BAD_PATH, NOT_FOUND, NOT_A_FILE, LINKED_FILE, TOO_LARGE,
                DISK_ERROR).
        """
        task_id = TaskId.parse(task)
        if len(attachments) + len(inline_images) + reserved_files > self._limits.max_files:
            raise Refusal(CommonCategory.TOO_MANY_FILES)
        budget = self._limits.max_total_bytes
        read: dict[bool, list[DraftFile]] = {False: [], True: []}
        for inline, paths in ((False, attachments), (True, inline_images)):
            for raw in paths:
                if budget <= 0:
                    raise Refusal(DraftCategory.TOTAL_TOO_LARGE)
                item = self._read_one(task_id, raw, inline, budget)
                budget -= len(item.data)
                read[inline].append(item)
        cids = [image.cid for image in read[True]]
        if len(set(cids)) != len(cids):
            raise Refusal(DraftCategory.DUPLICATE_INLINE)
        return read[False], read[True]
