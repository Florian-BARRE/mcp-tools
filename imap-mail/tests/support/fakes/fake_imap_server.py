# ====== Code Summary ======
# FakeImapServer: an in-process IMAP4rev1 server over TLS (one thread, one connection at a time)
# serving in-memory folders, and recording every command it receives. It speaks the subset the
# server uses (CAPABILITY, LOGIN, LIST, STATUS, EXAMINE, SELECT, UID SEARCH, UID FETCH, UID MOVE,
# UID COPY, UID STORE, UID EXPUNGE, CREATE, RENAME, APPEND, LOGOUT, FETCH by sequence number,
# partial fetches) so the real imaplib / imap-tools stack runs against it; any other command
# (a plain EXPUNGE, DELETE...) is recorded and refused, so a test can prove none is ever sent.
# `stall=True` greets nobody, to test timeouts; `content_bytes` counts the message content sent,
# to prove reads are bounded.
# Test code only.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
import socket
import ssl
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

# ====== Third-Party Library Imports ======
from imap_tools.imap_utf7 import utf7_decode, utf7_encode

from .fake_fetch import FakeFetch

_TOKEN = re.compile(rb'"((?:[^"\\]|\\.)*)"|\(|\)|[^\s()]+')
_LITERAL = re.compile(rb"\{(\d+)\}\r\n$")


@dataclass
class FakeMessage:
    """One stored message: its bytes and flags."""

    raw: bytes
    flags: set[str] = field(default_factory=set)


@dataclass
class FakeFolder:
    """One folder: its LIST flags and its messages by uid."""

    flags: tuple[str, ...] = ()
    messages: dict[int, FakeMessage] = field(default_factory=dict)

    def next_uid(self) -> int:
        return max(self.messages, default=0) + 1


class FakeImapServer:
    """A scripted IMAP server.

    Args:
        cert (Path): The certificate file.
        key (Path): Its key.
        folders (dict[str, FakeFolder]): The folders, by Unicode name.
        capabilities (tuple[str, ...]): What CAPABILITY announces.
        capabilities_before_login (tuple[str, ...] | None): What CAPABILITY announces until a
            login succeeds, as a server that lists more once authenticated (None: the same).
        stall (bool): Accept connections and never answer.
        accept_login (bool): Answer LOGIN with OK (else NO, with the password echoed back, as a
            careless server would).
        delimiter (bytes): The hierarchy delimiter LIST gives, quoted, or NIL.
        unsolicited (bool): Interleave unsolicited FETCH (FLAGS) updates, as a server does when
            flags change meanwhile: one for each answered message, one with a UID, one extra.
        search_line_bytes (int): Pad every SEARCH answer to at least this length (0: none).
        copyuid (bool): Give COPYUID in the tagged answer of UID COPY (False: a server
            that does not).
        fail_expunge (bool): Answer UID EXPUNGE with NO.
    """

    def __init__(
        self,
        cert: Path,
        key: Path,
        folders: dict[str, FakeFolder],
        capabilities: tuple[str, ...] = ("IMAP4rev1", "MOVE", "UIDPLUS"),
        capabilities_before_login: tuple[str, ...] | None = None,
        stall: bool = False,
        accept_login: bool = True,
        delimiter: bytes = b'"/"',
        unsolicited: bool = False,
        search_line_bytes: int = 0,
        copyuid: bool = True,
        fail_expunge: bool = False,
    ) -> None:
        self.folders = folders
        self.commands: list[str] = []
        self.literals: list[bytes] = []
        self._capabilities = capabilities
        self._capabilities_before_login = capabilities_before_login
        self._logged_in = False
        self._stall = stall
        self._accept_login = accept_login
        self._delimiter = delimiter
        self._unsolicited = unsolicited
        self._search_line_bytes = search_line_bytes
        self._copyuid = copyuid
        self._fail_expunge = fail_expunge
        self.content_bytes = 0
        self._selected: str | None = None
        self._context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._context.load_cert_chain(cert, key)
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)

    # =======================
    #   Lifecycle
    # =======================
    @property
    def port(self) -> int:
        return self._listener.getsockname()[1]

    @contextmanager
    def running(self) -> Iterator[FakeImapServer]:
        self._thread.start()
        try:
            yield self
        finally:
            self._stop.set()
            self._listener.close()
            self._thread.join(timeout=10)

    def verbs(self) -> list[str]:
        """The verb of each command received (UID commands as 'UID FETCH'...)."""
        found = []
        for command in self.commands:
            words = command.split()
            verb = words[1].upper() if len(words) > 1 else ""
            if verb == "UID" and len(words) > 2:
                verb = f"UID {words[2].upper()}"
            found.append(verb)
        return found

    def _serve(self) -> None:
        self._listener.settimeout(0.2)
        while not self._stop.is_set():
            try:
                raw, _ = self._listener.accept()
            except TimeoutError, OSError:
                continue
            try:
                with self._context.wrap_socket(raw, server_side=True) as conn:
                    conn.settimeout(10)
                    if self._stall:
                        self._stop.wait(5)
                        continue
                    self._session(conn)
            except OSError:
                continue

    # =======================
    #   Protocol
    # =======================
    def _session(self, conn: ssl.SSLSocket) -> None:
        self._selected = None
        self._logged_in = False
        conn.sendall(b"* OK fake IMAP ready\r\n")
        reader = conn.makefile("rb")
        while True:
            line, literals = self._read_command(reader, conn)
            if not line:
                return
            self.commands.append(line.decode("utf-8", "replace").strip())
            self.literals = literals
            tag, _, rest = line.partition(b" ")
            if not self._answer(conn, tag, rest):
                return

    @staticmethod
    def _read_command(reader: BinaryIO, conn: ssl.SSLSocket) -> tuple[bytes, list[bytes]]:
        """One command line and its literals (each acknowledged, read, replaced by LITERAL)."""
        line = reader.readline()
        literals: list[bytes] = []
        while found := _LITERAL.search(line):
            conn.sendall(b"+ go ahead\r\n")
            literals.append(reader.read(int(found.group(1))))
            line = line[: found.start()] + b"LITERAL" + reader.readline()
        return line.rstrip(b"\r\n"), literals

    @staticmethod
    def _tokens(rest: bytes) -> list[bytes]:
        return [m.group(1) if m.group(1) is not None else m.group(0) for m in _TOKEN.finditer(rest)]

    def _folder(self, encoded: bytes) -> FakeFolder | None:
        return self.folders.get(utf7_decode(encoded))

    def _answer(self, conn: ssl.SSLSocket, tag: bytes, rest: bytes) -> bool:
        tokens = self._tokens(rest)
        verb = tokens[0].upper() if tokens else b""
        send = conn.sendall
        if verb == b"CAPABILITY":
            announced = self._capabilities
            if not self._logged_in and self._capabilities_before_login is not None:
                announced = self._capabilities_before_login
            send(b"* CAPABILITY " + " ".join(announced).encode() + b"\r\n")
        elif verb == b"LOGIN":
            if not self._accept_login:
                send(tag + b" NO [AUTHENTICATIONFAILED] bad password " + tokens[-1] + b"\r\n")
                return True
            self._logged_in = True
        elif verb == b"LOGOUT":
            send(b"* BYE\r\n" + tag + b" OK bye\r\n")
            return False
        elif verb == b"LIST":
            for name, folder in self.folders.items():
                flags = " ".join(folder.flags).encode()
                send(
                    b"* LIST ("
                    + flags
                    + b") "
                    + self._delimiter
                    + b' "'
                    + utf7_encode(name)
                    + b'"\r\n'
                )
        elif verb == b"STATUS":
            folder = self._folder(tokens[1])
            if folder is None:
                return self._no(send, tag)
            unseen = sum("\\Seen" not in m.flags for m in folder.messages.values())
            send(
                b'* STATUS "'
                + tokens[1]
                + b'" (MESSAGES %d UNSEEN %d UIDNEXT %d UIDVALIDITY 7)\r\n'
                % (len(folder.messages), unseen, folder.next_uid())
            )
        elif verb in (b"EXAMINE", b"SELECT"):
            if self._folder(tokens[1]) is None:
                return self._no(send, tag)
            self._selected = utf7_decode(tokens[1])
            mode = b"READ-ONLY" if verb == b"EXAMINE" else b"READ-WRITE"
            count = len(self.folders[self._selected].messages)
            send(b"* %d EXISTS\r\n" % count + tag + b" OK [" + mode + b"] done\r\n")
            return True
        elif verb == b"UID":
            return self._uid(send, tag, tokens[1:])
        elif verb == b"FETCH" and self._selected is not None:
            ordered = sorted(self.folders[self._selected].messages)
            low, _, high = tokens[1].decode().partition(":")
            numbers = range(int(low), int(high or low) + 1)
            self._fetch(send, rest, [ordered[n - 1] for n in numbers if 0 < n <= len(ordered)])
        elif verb == b"CREATE":
            self.folders[utf7_decode(tokens[1])] = FakeFolder()
        elif verb == b"RENAME":
            self.folders[utf7_decode(tokens[2])] = self.folders.pop(utf7_decode(tokens[1]))
        elif verb == b"APPEND":
            folder = self._folder(tokens[1])
            if folder is None:
                return self._no(send, tag)
            uid = folder.next_uid()
            folder.messages[uid] = FakeMessage(self.literals[-1], {"\\Draft", "\\Seen"})
            send(tag + b" OK [APPENDUID 7 %d] done\r\n" % uid)
            return True
        else:
            return self._no(send, tag)
        send(tag + b" OK done\r\n")
        return True

    def _fetch(self, send, items: bytes, uids: list[int]) -> None:
        messages = self.folders[self._selected or ""].messages
        ordered = sorted(messages)
        for uid in uids:
            message = messages[uid]
            line, sent = FakeFetch.render(
                ordered.index(uid) + 1, uid, message.raw, message.flags, items
            )
            self.content_bytes += sent
            if self._unsolicited:
                number = ordered.index(uid) + 1
                send(b"* %d FETCH (FLAGS (\\Seen \\Flagged))\r\n" % number)
                send(b"* %d FETCH (UID %d FLAGS (\\Seen))\r\n" % (number, uid))
            send(line)
        if self._unsolicited:
            send(b"* %d FETCH (FLAGS (\\Answered))\r\n" % (len(ordered) + 1))

    @staticmethod
    def _no(send, tag: bytes) -> bool:
        send(tag + b" NO refused\r\n")
        return True

    def _uids(self, spec: bytes) -> list[int]:
        messages = self.folders[self._selected or ""].messages
        wanted: list[int] = []
        for part in spec.decode().split(","):
            low, _, high = part.partition(":")
            wanted.extend(range(int(low), int(high or low) + 1))
        return [uid for uid in wanted if uid in messages]

    def _search(self, criteria: list[bytes]) -> list[int]:
        messages = self.folders[self._selected or ""].messages
        found = []
        for uid, message in messages.items():
            words = [c for c in criteria if c not in (b"(", b")")]
            ok, index = True, 0
            while index < len(words):
                word = words[index].upper()
                if word == b"UID":
                    ok &= uid in self._uids(words[index + 1])
                    index += 1
                elif word in (b"SUBJECT", b"FROM", b"TEXT"):
                    ok &= words[index + 1].lower() in message.raw.lower()
                    index += 1
                elif word in (b"FLAGGED", b"UNFLAGGED", b"SEEN", b"UNSEEN"):
                    flag = "\\Flagged" if b"FLAGGED" in word else "\\Seen"
                    ok &= (flag in message.flags) != word.startswith(b"UN")
                index += 1
            if ok:
                found.append(uid)
        return found

    def _uid(self, send, tag: bytes, tokens: list[bytes]) -> bool:
        verb = tokens[0].upper()
        if self._selected is None:
            return self._no(send, tag)
        folder = self.folders[self._selected]
        if verb == b"SEARCH":
            criteria = tokens[3:] if tokens[1].upper() == b"CHARSET" else tokens[1:]
            line = b"* SEARCH " + b" ".join(b"%d" % uid for uid in self._search(criteria))
            padding = max(0, self._search_line_bytes - len(line))
            send(line + b" 1" * (padding // 2) + b"\r\n")
        elif verb == b"FETCH":
            self._fetch(send, b" ".join(tokens), self._uids(tokens[1]))
        elif verb == b"MOVE":
            target = self._folder(tokens[2])
            uids = self._uids(tokens[1])
            if target is None or not uids:
                return self._no(send, tag)
            pairs = []
            for uid in uids:
                new_uid = target.next_uid()
                target.messages[new_uid] = folder.messages.pop(uid)
                pairs.append((uid, new_uid))
            sources = b",".join(b"%d" % s for s, _ in pairs)
            targets = b",".join(b"%d" % t for _, t in pairs)
            send(b"* OK [COPYUID 7 " + sources + b" " + targets + b"] moved\r\n")
        elif verb == b"COPY":
            return self._copy(send, tag, folder, tokens)
        elif verb == b"STORE":
            for uid in self._uids(tokens[1]):
                if uid in folder.messages:
                    flags = folder.messages[uid].flags
                    flags.add("\\Deleted") if b"+FLAGS" in tokens[2].upper() else flags.discard(
                        "\\Deleted"
                    )
        elif verb == b"EXPUNGE":
            if self._fail_expunge:
                return self._no(send, tag)
            for uid in self._uids(tokens[1]):
                if "\\Deleted" in getattr(folder.messages.get(uid), "flags", ()):
                    del folder.messages[uid]
        else:
            return self._no(send, tag)
        send(tag + b" OK done\r\n")
        return True

    def _copy(self, send, tag: bytes, folder: FakeFolder, tokens: list[bytes]) -> bool:
        target = self._folder(tokens[2])
        uids = self._uids(tokens[1])
        if target is None or not uids:
            return self._no(send, tag)
        pairs = []
        for uid in uids:
            new_uid = target.next_uid()
            source = folder.messages[uid]
            target.messages[new_uid] = FakeMessage(source.raw, set(source.flags))
            pairs.append((uid, new_uid))
        code = b""
        if self._copyuid:
            sources = b",".join(b"%d" % s for s, _ in pairs)
            targets = b",".join(b"%d" % t for _, t in pairs)
            code = b"[COPYUID 7 " + sources + b" " + targets + b"] "
        send(tag + b" OK " + code + b"copied\r\n")
        return True
