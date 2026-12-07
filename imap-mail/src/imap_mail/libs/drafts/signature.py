# ====== Code Summary ======
# Signature: the signature of a mailbox, read once at startup: its HTML fragment (images shown as
# cid:<file name>), its text, and those images. SignatureImage: one image of it.

# ====== Standard Library Imports ======
from __future__ import annotations

from dataclasses import dataclass, field

# ====== Local Project Imports ======
from .file_kind import FileKind


@dataclass(frozen=True)
class SignatureImage:
    """One image a signature shows.

    Attributes:
        name (str): Its file name, the cid: its HTML uses.
        kind (FileKind): Its checked type (png, jpg or gif).
        data (bytes): Its content.
    """

    name: str
    kind: FileKind
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class Signature:
    """A mailbox's signature.

    Attributes:
        html (str): The HTML fragment (checked like an html_body).
        text (str): The text version.
        images (tuple[SignatureImage, ...]): The images the HTML shows.
    """

    html: str
    text: str
    images: tuple[SignatureImage, ...] = ()
