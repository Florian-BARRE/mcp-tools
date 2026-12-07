# --------------------- Mailbox -------------------- #
from .mailbox_access import DraftsFolder, ImapMailbox, Mailbox, MailboxAccount, MailboxSession

# -------------------- Addresses ------------------- #
from .addresses import SenderIdentities

# ------------------- Attachments ------------------ #
from .attachments import AttachmentExtractor, AttachmentSaver, AttachmentService, FileNamer
from .attachments import MessageFolderIndex, TnefUnpacker

# --------------------- Reading -------------------- #
from .reading import FolderReader, MessageReader, MessageView, SearchQueryBuilder

# ---------------------- Flags --------------------- #
from .flags import FlagFinder

# --------------------- Sorting -------------------- #
from .sorting import FolderCreator, FolderRenamer, MessageMover

# ---------------------- Drafts -------------------- #
from .drafts import DraftFileReader, DraftLayout, DraftLimits, DraftRenderer, DraftRequest
from .drafts import DraftStyle, DraftWriter, LightMarkupRenderer, MessageRef, ReplyQuote
from .drafts import Signature, SignatureBuilder, SignatureError

# ------------------- Public API ------------------- #
__all__ = [
    "DraftsFolder",
    "ImapMailbox",
    "Mailbox",
    "MailboxAccount",
    "MailboxSession",
    "SenderIdentities",
    "AttachmentExtractor",
    "AttachmentSaver",
    "AttachmentService",
    "FileNamer",
    "MessageFolderIndex",
    "TnefUnpacker",
    "FolderReader",
    "MessageReader",
    "MessageView",
    "SearchQueryBuilder",
    "FlagFinder",
    "FolderCreator",
    "FolderRenamer",
    "MessageMover",
    "DraftFileReader",
    "DraftLayout",
    "DraftLimits",
    "DraftRenderer",
    "DraftRequest",
    "DraftStyle",
    "DraftWriter",
    "LightMarkupRenderer",
    "MessageRef",
    "ReplyQuote",
    "Signature",
    "SignatureBuilder",
    "SignatureError",
]
