# ====== Code Summary ======
# ImapMailSettings: the checked settings of imap-mail, built from the raw strings of
# RUNTIME_CONFIG by ImapMailSettingsBuilder, which reports every problem at once: HTTP and task
# folders (common's), the mailbox account, the size limits, the drafts' layout and the signature
# folder's files. The files of a draft keep a fixed ceiling: IMAP_MAIL_MAX_FILES may lower it,
# not raise it.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import ConfigError, ServerSettings, SettingsChecker, TaskAreaSettings

# ====== Local Project Imports ======
from .account_settings_reader import AccountSettings, AccountSettingsReader
from .layout_settings_reader import LayoutSettings, LayoutSettingsReader
from .signature_files_reader import SignatureFiles, SignatureFilesReader

# ====== Constants ======
PREFIX: Final[str] = "IMAP_MAIL_"
MB: Final[int] = 1024 * 1024
# The largest message fetched whole (its attachments are decoded in memory).
DEFAULT_MAX_MESSAGE_MB: Final[int] = 200
# Gmail refuses a message over 25 MB (decimal). The encoded draft is capped at 23 MiB (24.1 MB);
# base64 with CRLF adds about 37 %, so 16 MiB of files leave room for the bodies and headers.
DEFAULT_DRAFT_FILE_MB: Final[int] = 15
DEFAULT_DRAFT_TOTAL_MB: Final[int] = 16
DEFAULT_DRAFT_MESSAGE_MB: Final[int] = 23
# The most files of one draft (attachments and inline images together); libs/drafts enforces it too.
MAX_DRAFT_FILES: Final[int] = 10


@dataclass(frozen=True)
class MailLimits:
    """The size limits of messages and drafts.

    Attributes:
        max_message_bytes (int): The largest message fetched whole.
        draft_file_bytes (int): The largest file of a draft.
        draft_total_bytes (int): The largest sum of the files of a draft.
        draft_message_bytes (int): The largest draft written, encoded.
    """

    max_message_bytes: int
    draft_file_bytes: int
    draft_total_bytes: int
    draft_message_bytes: int


@dataclass(frozen=True)
class ImapMailSettings:
    """Everything imap-mail needs.

    Attributes:
        server (ServerSettings): Address, port, bearer keys, allowed hosts.
        task_area (TaskAreaSettings): The drop and outbox roots; `max_file_bytes` bounds a saved
            attachment and `max_files` the files of a draft (at most MAX_DRAFT_FILES).
        account (AccountSettings): The mailbox account (never shown).
        limits (MailLimits): The message and draft limits.
        layout (LayoutSettings): The look of the drafts.
        signature (SignatureFiles | None): The signature folder's files, when one is set.
    """

    server: ServerSettings
    task_area: TaskAreaSettings
    account: AccountSettings = field(repr=False)
    limits: MailLimits
    layout: LayoutSettings
    signature: SignatureFiles | None = field(default=None, repr=False)


class ImapMailSettingsBuilder:
    """Build ImapMailSettings from raw strings."""

    def build(self, raw: Mapping[str, str]) -> ImapMailSettings:
        """Check the raw settings.

        Args:
            raw (Mapping[str, str]): Variable name to raw value (`RUNTIME_CONFIG.to_dict()`).

        Returns:
            ImapMailSettings: The checked settings.

        Raises:
            ConfigError: Every problem, by variable name and fixed reason.
        """
        checker = SettingsChecker(raw)
        server = ServerSettings.read(checker, PREFIX)
        task_area = TaskAreaSettings.read(checker, PREFIX, with_outbox=True)
        account_reader = AccountSettingsReader(checker, raw)
        account = account_reader.read()
        layout_reader = LayoutSettingsReader(checker, raw)
        layout = layout_reader.read()
        signature_reader = SignatureFilesReader(raw)
        signature = signature_reader.read()
        limits = MailLimits(
            max_message_bytes=checker.positive_int(
                f"{PREFIX}MAX_MESSAGE_MB", DEFAULT_MAX_MESSAGE_MB
            )
            * MB,
            draft_file_bytes=checker.positive_int(f"{PREFIX}DRAFT_FILE_MB", DEFAULT_DRAFT_FILE_MB)
            * MB,
            draft_total_bytes=checker.positive_int(
                f"{PREFIX}DRAFT_TOTAL_MB", DEFAULT_DRAFT_TOTAL_MB
            )
            * MB,
            draft_message_bytes=checker.positive_int(
                f"{PREFIX}DRAFT_MESSAGE_MB", DEFAULT_DRAFT_MESSAGE_MB
            )
            * MB,
        )
        problems = [
            *account_reader.problems,
            *layout_reader.problems,
            *signature_reader.problems,
        ]
        if task_area.max_files > MAX_DRAFT_FILES:
            problems.append(
                f"{PREFIX}MAX_FILES must be at most {MAX_DRAFT_FILES} (files per draft)"
            )
        try:
            checker.raise_if_problems()
        except ConfigError as err:
            raise ConfigError([*err.problems, *problems]) from None
        if problems:
            raise ConfigError(problems)
        return ImapMailSettings(
            server=server,
            task_area=task_area,
            account=account,
            limits=limits,
            layout=layout,
            signature=signature,
        )
