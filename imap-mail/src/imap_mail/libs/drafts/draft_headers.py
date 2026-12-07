# ====== Code Summary ======
# DraftHeaders: the headers of a draft, built only from checked values: addresses through the one
# address parser, subject and threading ids without control characters (no header injection),
# Date, and a Message-ID on the sender's own domain (never the machine's host name). A reply's
# subject gets « Re: » unless it already starts with it.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..addresses import AddressParser, HeaderText, HeaderValueError
from .draft_category import DraftCategory

# ====== Constants ======
_REPLY_PREFIX: Final[re.Pattern[str]] = re.compile(r"^\s*re\s*:", re.IGNORECASE)


class DraftHeaders:
    """Build the headers of a draft."""

    @staticmethod
    def reply_subject(subject: str) -> str:
        """`subject` with « Re: » in front, unless it already has it."""
        return subject if _REPLY_PREFIX.match(subject) else f"Re: {subject}"

    def build(
        self,
        sender: str,
        to: list[str],
        cc: list[str],
        bcc: list[str],
        subject: str,
        thread: tuple[str | None, list[str]],
    ) -> EmailMessage:
        """A message holding the headers only.

        Raises:
            Refusal: BAD_HEADER (an invalid address, a control character).
        """
        in_reply_to, references = thread
        try:
            message = EmailMessage()
            origin = AddressParser.parse(sender)
            message["From"] = origin
            message["To"] = [AddressParser.parse(raw) for raw in to]
            if cc:
                message["Cc"] = [AddressParser.parse(raw) for raw in cc]
            if bcc:
                message["Bcc"] = [AddressParser.parse(raw) for raw in bcc]
            message["Subject"] = HeaderText.checked(subject)
            message["Date"] = formatdate(localtime=True)
            message["Message-ID"] = make_msgid(domain=origin.domain)
            if in_reply_to:
                message["In-Reply-To"] = HeaderText.checked(in_reply_to)
            if references:
                message["References"] = " ".join(HeaderText.checked(ref) for ref in references)
        except HeaderValueError, ValueError, IndexError:
            raise Refusal(DraftCategory.BAD_HEADER) from None
        return message
