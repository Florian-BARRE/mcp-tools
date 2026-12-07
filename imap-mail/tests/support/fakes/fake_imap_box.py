# ====== Code Summary ======
# FakeImapBox: an imap-tools MailBox double over folders of uid -> (raw message, flags), with the
# calls ImapSession makes (folder.list, folder.set, folder.rename, fetch, append); its raw client
# refuses any command, so a test fails if the session ever stores a flag, moves or expunges.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ====== Third-Party Library Imports ======
from imap_tools import MailMessage
from imap_tools.errors import MailboxFolderSelectError


@dataclass
class FakeFolderInfo:
    name: str
    delim: str = "/"
    flags: tuple[str, ...] = ()


@dataclass
class FakeStored:
    raw: bytes
    flags: set[str] = field(default_factory=set)


class FakeClient:
    """imaplib's client: the session must never send it a raw command."""

    def uid(self, command: str, *args: str) -> Any:
        raise AssertionError(f"raw UID {command} sent")

    def expunge(self) -> Any:
        raise AssertionError("expunge sent")


@dataclass
class FakeImapBox:
    """An imap-tools MailBox over folders of uid -> FakeStored."""

    folders: dict[str, dict[str, FakeStored]]
    folder_flags: dict[str, tuple[str, ...]] = field(default_factory=dict)
    current: str = "INBOX"
    selected: list[tuple[str, bool]] = field(default_factory=list)
    fetches: list[dict[str, Any]] = field(default_factory=list)
    appended: list[tuple[bytes, str, list[str]]] = field(default_factory=list)
    renamed: list[tuple[str, str]] = field(default_factory=list)
    client: FakeClient = field(default_factory=FakeClient)

    @property
    def folder(self) -> FakeImapBox:
        return self

    def list(self) -> list[FakeFolderInfo]:
        return [FakeFolderInfo(name, "/", self.folder_flags.get(name, ())) for name in self.folders]

    def set(self, name: str, readonly: bool = False) -> None:
        if name not in self.folders:
            raise MailboxFolderSelectError("NO", "select failed")
        self.selected.append((name, readonly))
        self.current = name

    def rename(self, old: str, new: str) -> None:
        self.renamed.append((old, new))
        self.folders[new] = self.folders.pop(old)

    def fetch(self, criteria: Any = "ALL", **options: Any) -> list[MailMessage]:
        self.fetches.append(options)
        assert options.get("mark_seen") is False
        stored = self.folders[self.current]
        uids = options.get("uid_list") or [
            uid for uid, item in stored.items() if "\\Flagged" in item.flags
        ]
        if options.get("reverse"):
            uids = list(reversed(uids))
        found = []
        for uid in list(uids)[: options.get("limit")]:
            if uid in stored:
                data = [(f"1 (UID {uid} RFC822.SIZE {len(stored[uid].raw)}".encode(),
                         stored[uid].raw), b")"]  # fmt: skip
                message = MailMessage(data)
                message.__dict__["flags"] = tuple(stored[uid].flags)
                found.append(message)
        return found

    def append(self, raw: bytes, folder: str, flag_set: list[str]) -> tuple[str, list[bytes]]:
        flags = [str(flag) for flag in flag_set]
        self.appended.append((raw, folder, flags))
        uid = str(200 + len(self.appended))
        self.folders[folder][uid] = FakeStored(raw, set(flags))
        return "OK", [f"[APPENDUID 7 {uid}] Append completed.".encode()]
