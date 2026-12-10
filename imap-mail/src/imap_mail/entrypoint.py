# ====== Code Summary ======
# The `imap-mail` command, the composition root: it reads RUNTIME_CONFIG once, checks it (the
# signature folder included), builds the objects bottom-up (mailbox, task folders, services, tool
# sets) and hands them to the shared command line (serve | check | health | purge).

# ====== Standard Library Imports ======
from __future__ import annotations

import sys
from collections.abc import Callable, Mapping
from importlib.metadata import version
from pathlib import Path

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp_server_base import (
    CheckOutcome,
    ConfigError,
    LogSetup,
    Refusal,
    ServerCli,
    ServerProgram,
    ServerSettings,
    TaskDropArea,
    ToolSet,
)

# ====== Local Project Imports ======
from .config import (
    RUNTIME_CONFIG,
    SIGNATURE_DIR_NAME,
    ImapMailSettings,
    ImapMailSettingsBuilder,
)
from .libs import (
    AttachmentExtractor,
    AttachmentSaver,
    AttachmentService,
    DraftFileReader,
    DraftLayout,
    DraftLimits,
    DraftRenderer,
    DraftStyle,
    DraftsFolder,
    DraftWriter,
    FileNamer,
    FlagFinder,
    FolderCreator,
    FolderReader,
    FolderRenamer,
    ImapMailbox,
    LightMarkupRenderer,
    Mailbox,
    MailboxAccount,
    MessageFolderIndex,
    MessageMover,
    MessageReader,
    MessageView,
    ReplyQuote,
    SearchQueryBuilder,
    SenderIdentities,
    Signature,
    SignatureBuilder,
    SignatureError,
    TnefUnpacker,
)
from .tools import (
    AttachmentTools,
    DraftLimitsText,
    DraftTools,
    FlagTools,
    ReadingTools,
    SortingTools,
)

NAME = "imap-mail"

# Builds the mailbox from the checked settings (the IMAP account by default; a double in tests).
MailboxFactory = Callable[[ImapMailSettings], Mailbox]


class ImapMailProgram(ServerProgram, LoggerClass):
    """imap-mail, as the shared command line runs it.

    Args:
        raw (Mapping[str, str]): The raw settings (`RUNTIME_CONFIG.to_dict()`; a dict in tests).
        mailbox_factory (MailboxFactory | None): Builds the mailbox (IMAP by default).
    """

    _raw: Mapping[str, str]
    _mailbox_factory: MailboxFactory
    _settings: ImapMailSettings | None
    _signature: Signature | None
    _mailbox: Mailbox | None

    def __init__(
        self, raw: Mapping[str, str], mailbox_factory: MailboxFactory | None = None
    ) -> None:
        LoggerClass.__init__(self)
        self._raw = raw
        self._mailbox_factory = mailbox_factory or self._imap_mailbox
        self._settings = None
        self._signature = None
        self._mailbox = None

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _imap_mailbox(settings: ImapMailSettings) -> Mailbox:
        account = settings.account
        return ImapMailbox(
            MailboxAccount(
                host=account.host,
                port=account.port,
                user=account.user,
                password=account.password,
                timeout_seconds=float(account.timeout_seconds),
            ),
            settings.limits.max_message_bytes,
        )

    @property
    def _checked(self) -> ImapMailSettings:
        if self._settings is None:
            raise RuntimeError("load_settings() must succeed first")
        return self._settings

    @property
    def _box(self) -> Mailbox:
        if self._mailbox is None:
            self._mailbox = self._mailbox_factory(self._checked)
        return self._mailbox

    def _draft_tools(self, outbox_root: Path) -> DraftTools:
        settings = self._checked
        limits = settings.limits
        reader = DraftFileReader(
            outbox_root,
            settings.task_area.drop_root,
            DraftLimits(
                max_file_bytes=limits.draft_file_bytes,
                max_total_bytes=limits.draft_total_bytes,
                max_files=settings.task_area.max_files,
            ),
        )
        layout = settings.layout
        style = DraftStyle(
            font_family=layout.font_family,
            font_size_px=layout.font_size_px,
            text_color=layout.text_color,
            max_width_px=layout.max_width_px,
        )
        renderer = DraftRenderer(
            LightMarkupRenderer(style), DraftLayout(style), ReplyQuote(), self._signature
        )
        account = settings.account
        writer = DraftWriter(
            self._box,
            SenderIdentities(account.from_address, account.from_addresses),
            account.drafts_folder,
            reader,
            renderer,
            limits.draft_message_bytes,
        )
        text = DraftLimitsText(
            max_files=settings.task_area.max_files,
            max_file_bytes=limits.draft_file_bytes,
            max_total_bytes=limits.draft_total_bytes,
            max_message_bytes=limits.draft_message_bytes,
        )
        return DraftTools(writer, text)

    # =======================
    #   Public Methods
    # =======================
    @property
    def name(self) -> str:
        """The command's name."""
        return NAME

    @property
    def version(self) -> str:
        """The installed version."""
        return version(NAME)

    def load_settings(self) -> None:
        """Check the raw settings once, the signature folder's content included."""
        settings = ImapMailSettingsBuilder().build(self._raw)
        files = settings.signature
        if files is not None:
            try:
                self._signature = SignatureBuilder().build(
                    files.html, files.text, list(files.images)
                )
            except SignatureError as err:
                raise ConfigError([f"{SIGNATURE_DIR_NAME} {err}"]) from None
        self._settings = settings

    def server_settings(self) -> ServerSettings:
        """The HTTP settings."""
        return self._checked.server

    def task_roots(self) -> tuple[Path, ...]:
        """The drop and outbox roots."""
        return self._checked.task_area.roots

    def startup_check(self) -> CheckOutcome:
        """Open the mailbox once; unreachable or refused, serve anyway (the tools refuse)."""
        try:
            with self._box.open() as session:
                session.folders()
        except Refusal:
            self.logger.warning("startup check: the mailbox is unavailable for now")
            return CheckOutcome.DEFERRED
        return CheckOutcome.PASSED

    def tool_sets(self) -> list[ToolSet]:
        """Build the tools, bottom-up: mailbox and task folders, services, then the tools."""
        area = self._checked.task_area
        outbox_root = area.outbox_root
        if outbox_root is None:  # read with_outbox=True: the builder refused a missing outbox
            raise RuntimeError("the outbox root is required")
        drop_area = TaskDropArea(area.drop_root, area.max_file_bytes)
        index = MessageFolderIndex(drop_area, area.drop_root, area.max_file_bytes)
        saver = AttachmentSaver(drop_area, index, FileNamer(), area.max_file_bytes)
        extractor = AttachmentExtractor(TnefUnpacker())
        attachments = AttachmentService(self._box, extractor, saver)
        box = self._box
        drafts = DraftsFolder(self._checked.account.drafts_folder)
        return [
            ReadingTools(
                FolderReader(box), MessageReader(box, MessageView(extractor)), SearchQueryBuilder()
            ),
            AttachmentTools(attachments),
            FlagTools(FlagFinder(box)),
            SortingTools(MessageMover(box, drafts), FolderCreator(box), FolderRenamer(box, drafts)),
            self._draft_tools(outbox_root),
        ]


def main(argv: list[str] | None = None) -> int:
    """Run the command line; returns the process exit code."""
    program = ImapMailProgram(RUNTIME_CONFIG.to_dict())
    return ServerCli(program, log_setup=LogSetup()).run(argv)


if __name__ == "__main__":
    sys.exit(main())
