# ====== Code Summary ======
# ReplyQuote: the original message quoted under a reply, « Le <date>, <expéditeur> a écrit : »
# then its text (bounded), as an HTML fragment (escaped, in a bordered one-cell table, as Outlook
# draws it) and as `> ` lines. The original is untrusted: it is only ever escaped text, never
# markup.

# ====== Standard Library Imports ======
from __future__ import annotations

import html
from typing import Final

# ====== Local Project Imports ======
from ..mailbox_access import RawMessage
from ..mime import MessageText
from .rendered_body import RenderedBody

# ====== Constants ======
MAX_QUOTED_CHARS: Final[int] = 20_000
_CUT: Final[str] = "[…]"
# A bordered one-cell table: Outlook's Word engine draws no border on a blockquote.
_QUOTE_OPEN: Final[str] = (
    '<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
    'style="border-collapse:collapse;"><tr>'
    '<td style="border-left:3px solid #cccccc;padding:0 0 0 12px;color:#555555;">'
)
_QUOTE_CLOSE: Final[str] = "</td></tr></table>"


class ReplyQuote:
    """Quote an original message."""

    @staticmethod
    def _intro(message: RawMessage) -> str:
        when = message.date.strftime("%d/%m/%Y à %H:%M") if message.date else "à une date inconnue"
        sender = message.sender or "l'expéditeur"
        return f"Le {when}, {sender} a écrit :"

    def quote(self, message: RawMessage) -> RenderedBody:
        """The quote of `message`."""
        _source, body = MessageText.body(MessageText.parse(message.raw))
        body = body.strip()
        if len(body) > MAX_QUOTED_CHARS:
            body = f"{body[:MAX_QUOTED_CHARS]}\n{_CUT}"
        lines = body.replace("\r\n", "\n").split("\n")
        intro = self._intro(message)
        quoted_html = "<br>".join(html.escape(line) for line in lines)
        return RenderedBody(
            html=(
                f'<p style="margin:0 0 8px 0;">{html.escape(intro)}</p>'
                f"{_QUOTE_OPEN}{quoted_html}{_QUOTE_CLOSE}"
            ),
            text="\n".join([intro, *(f"> {line}" if line else ">" for line in lines)]),
        )
