# ====== Code Summary ======
# HtmlBodyChecker: validates an HTML fragment (a client's html_body, the mailbox's signature) with
# the standard library's HTML tokenizer (attribute values decoded as a browser decodes them) and
# allowlists of tags, attributes, URL schemes and CSS properties, then rebuilds the fragment from
# the tokens it accepted: what goes into the draft is exactly what was checked, every text and
# attribute value escaped again. Refused: any tag, attribute or CSS property outside the lists,
# comments and declarations, links other than https, http and mailto, images other than cid:
# with width and height, CSS values with functions, escapes or URLs, and flex or grid layouts
# (Outlook desktop's Word engine ignores them). Nothing loads a remote resource or runs code when
# the draft is opened.

# ====== Standard Library Imports ======
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import Final

# ====== Constants ======
_VOID_TAGS: Final[frozenset[str]] = frozenset({"br", "hr", "img"})
_TAGS: Final[frozenset[str]] = _VOID_TAGS | frozenset(
    {
        "a", "b", "blockquote", "caption", "code", "div", "em", "font", "h1", "h2", "h3", "h4",
        "h5", "h6", "i", "li", "ol", "p", "pre", "s", "small", "span", "strong", "sub", "sup",
        "table", "tbody", "td", "tfoot", "th", "thead", "tr", "u", "ul",
    }
)  # fmt: skip
_NUMBER: Final[re.Pattern[str]] = re.compile(r"\d{1,4}%?")
_COLOR: Final[re.Pattern[str]] = re.compile(r"#[0-9A-Fa-f]{3,6}|[A-Za-z]{1,20}")
_FACE: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9 ,'\"-]{1,100}")
_CID_SRC: Final[re.Pattern[str]] = re.compile(r"cid:[A-Za-z0-9._@-]{1,200}")
_LINK_SCHEMES: Final[tuple[str, ...]] = ("https://", "http://", "mailto:")
_ANY_TEXT: Final[re.Pattern[str]] = re.compile(r"[^\x00-\x1f\x7f]{0,500}")
# Attribute name -> the form of its value; a tag outside _TAG_ATTRIBUTES has only the common ones.
_COMMON_ATTRIBUTES: Final[dict[str, re.Pattern[str] | frozenset[str] | None]] = {
    "style": None,  # checked as CSS
    "align": frozenset({"left", "center", "right", "justify"}),
    "valign": frozenset({"top", "middle", "bottom", "baseline"}),
    "width": _NUMBER,
    "height": _NUMBER,
    "title": _ANY_TEXT,
    "bgcolor": _COLOR,
    "border": _NUMBER,
    "cellpadding": _NUMBER,
    "cellspacing": _NUMBER,
    "colspan": _NUMBER,
    "rowspan": _NUMBER,
    "dir": frozenset({"ltr", "rtl"}),
}
_TAG_ATTRIBUTES: Final[dict[str, dict[str, re.Pattern[str] | None]]] = {
    "a": {"href": None},  # checked as a link
    "img": {"src": _CID_SRC, "alt": _ANY_TEXT},
    "font": {"color": _COLOR, "face": _FACE, "size": _NUMBER},
}
_CSS_PROPERTIES: Final[frozenset[str]] = frozenset(
    {
        "color", "background-color", "font-family", "font-size", "font-weight", "font-style",
        "font-variant", "text-align", "text-decoration", "text-transform", "text-indent",
        "line-height", "letter-spacing", "vertical-align", "white-space", "width", "max-width",
        "min-width", "height", "margin", "margin-top", "margin-right", "margin-bottom",
        "margin-left", "padding", "padding-top", "padding-right", "padding-bottom",
        "padding-left", "border", "border-top", "border-right", "border-bottom", "border-left",
        "border-color", "border-style", "border-width", "border-collapse", "border-spacing",
        "border-radius", "display", "list-style-type", "mso-line-height-rule", "table-layout",
    }
)  # fmt: skip
# No parenthesis (no url(), expression() or var()), no backslash escape, no colon, no comment.
_CSS_VALUE: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9#%., '\"-]{1,200}")
_DISPLAY: Final[frozenset[str]] = frozenset(
    {"block", "inline", "inline-block", "none", "table", "table-row", "table-cell"}
)


class _RefusedHtmlError(Exception):
    """A token outside the allowlists."""


class _Rebuilder(HTMLParser):
    """Tokenizes a fragment and rebuilds it from the accepted tokens."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _css(value: str) -> str:
        """The declarations of a style attribute, rebuilt, or a refusal."""
        rebuilt = []
        for declaration in value.split(";"):
            if not declaration.strip():
                continue
            name, colon, raw = declaration.partition(":")
            name, raw = name.strip().lower(), raw.strip()
            if not colon or name not in _CSS_PROPERTIES or not _CSS_VALUE.fullmatch(raw):
                raise _RefusedHtmlError
            if name == "display" and raw.lower() not in _DISPLAY:
                raise _RefusedHtmlError
            rebuilt.append(f"{name}:{raw};")
        return "".join(rebuilt)

    @staticmethod
    def _link(value: str) -> str:
        """An href: https, http or mailto only, no control character or space before it."""
        if value != value.strip() or not value.lower().startswith(_LINK_SCHEMES):
            raise _RefusedHtmlError
        if any(ord(char) < 0x20 or ord(char) == 0x7F for char in value):
            raise _RefusedHtmlError
        return value

    def _attribute(self, tag: str, name: str, value: str | None) -> str:
        """One attribute, checked and rebuilt."""
        forms = {**_COMMON_ATTRIBUTES, **_TAG_ATTRIBUTES.get(tag, {})}
        if name not in forms or value is None:
            raise _RefusedHtmlError
        form = forms[name]
        if name == "style":
            value = self._css(value)
        elif name == "href":
            value = self._link(value)
        elif isinstance(form, frozenset):
            if value.lower() not in form:
                raise _RefusedHtmlError
        elif form is not None and not form.fullmatch(value):
            raise _RefusedHtmlError
        return f' {name}="{html.escape(value, quote=True)}"'

    def _start(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in _TAGS:
            raise _RefusedHtmlError
        names = [name for name, _ in attrs]
        if len(names) != len(set(names)):
            raise _RefusedHtmlError
        if tag == "img" and not {"src", "width", "height"} <= set(names):
            raise _RefusedHtmlError
        rendered = "".join(self._attribute(tag, name, value) for name, value in attrs)
        self.out.append(f"<{tag}{rendered}>")

    # =======================
    #   Public Methods
    # =======================
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._start(tag, attrs)
        if tag not in _VOID_TAGS:
            self.out.append(f"</{tag}>")

    def handle_endtag(self, tag: str) -> None:
        if tag not in _TAGS or tag in _VOID_TAGS:
            raise _RefusedHtmlError
        self.out.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        self.out.append(html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        raise _RefusedHtmlError

    def handle_decl(self, decl: str) -> None:
        raise _RefusedHtmlError

    def handle_pi(self, data: str) -> None:
        raise _RefusedHtmlError

    def unknown_decl(self, data: str) -> None:
        raise _RefusedHtmlError


class HtmlBodyChecker:
    """Check HTML fragments against the allowlists."""

    @staticmethod
    def rebuild(fragment: str) -> str | None:
        """The fragment rebuilt from its accepted tokens, or None when anything is refused.

        Args:
            fragment (str): An HTML fragment.

        Returns:
            str | None: The HTML to use in place of `fragment`; None when refused.
        """
        parser = _Rebuilder()
        try:
            parser.feed(fragment)
            parser.close()
        except _RefusedHtmlError:
            return None
        return "".join(parser.out)

    @classmethod
    def is_allowed(cls, fragment: str) -> bool:
        """True when `fragment` passes the allowlists."""
        return cls.rebuild(fragment) is not None
