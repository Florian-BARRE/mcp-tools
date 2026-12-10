# ====== Code Summary ======
# Structure check of the drafts' HTML for Outlook desktop (Word engine): a draft rendered with
# every piece (markup of every kind, the example signature with its logo, a quoted original) uses
# only a safe subset: known tags, inline styles in pixels, no <style>, class, flex, grid or em
# units, every table with an explicit width or as a presentation cell, every image cid: with width
# and height. Targets the layout this server writes, not a client's own html_body.

# ====== Standard Library Imports ======
import re
from datetime import datetime
from html.parser import HTMLParser

# ====== Third-Party Library Imports ======
from imap_mail.libs.drafts import (
    DraftComposer,
    DraftLayout,
    DraftRenderer,
    DraftStyle,
    LightMarkupRenderer,
    RelatedImage,
    ReplyQuote,
)
from imap_mail.libs.mailbox_access import RawMessage
from support.builders import SampleMessages
from support.drafts import DraftKit

SAFE_TAGS = {
    "html", "head", "meta", "body", "table", "tr", "td", "p", "br", "ul", "ol", "li",
    "strong", "em", "b", "i", "a", "img", "span", "th", "s",
}  # fmt: skip
BODY = (
    "# Titre\n\n## Sous-titre\n\nBonjour,\n\nVoici :\n"
    "- **un**\n   - sous `code`\n- *deux* ~~non~~\n\n"
    "3. trois\n\n> cité\n[lien](https://example.com)\n\n| a | b |\n|---|--:|\n| 1 | 2 |\n\n---\n\n"
    "```\nx = 1\n```"
)


class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[str, dict[str, str]]] = []

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, {name: value or "" for name, value in attrs}))


def _rendered_html() -> str:
    renderer = DraftRenderer(
        LightMarkupRenderer(), DraftLayout(DraftStyle()), ReplyQuote(), DraftKit.signature()
    )
    prepared = renderer.prepare(BODY, None, [], True, "example.com")
    original = RawMessage(
        uid="7",
        folder="INBOX",
        raw=SampleMessages.report(),
        subject="CR",
        sender="Sandy <sandy@example.com>",
        date=datetime(2026, 11, 20, 10, 0),
    )
    assert prepared.related, "the signature's logo is a related image"
    return renderer.finish(prepared, original).html


def test_the_rendered_html_stays_in_the_outlook_safe_subset():
    html = _rendered_html()
    parser = _Tags()
    parser.feed(html)
    tags = parser.found
    assert {tag for tag, _ in tags} <= SAFE_TAGS
    assert "<style" not in html.lower() and "class=" not in html.lower()
    assert not re.search(r"display\s*:\s*(flex|grid)", html, re.IGNORECASE)
    assert not re.search(r"\d(\.\d+)?em\b", html), "pixels only"
    for tag, attributes in tags:
        if tag == "table":
            assert attributes.get("cellpadding") == "0" and attributes.get("border") == "0"
        if tag == "img":
            assert attributes["src"].startswith("cid:")
            assert attributes.get("width") and attributes.get("height")
    outer = next(attributes for tag, attributes in tags if tag == "table")
    assert outer["width"] == "100%" and "max-width:680px" in outer["style"]
    cells = [attributes for tag, attributes in tags if tag in ("td", "th")]
    assert all("font-family:" in cell["style"] or "border-left" in cell["style"] for cell in cells)
    assert "mso-line-height-rule:exactly" in html


def test_the_cid_rewrite_keeps_the_image_sizes():
    image = DraftKit.signature().images[0]
    related = RelatedImage(cid=image.name, filename=image.name, kind=image.kind, data=image.data)
    html, _ = DraftComposer.rewrite_cids(
        '<img src="cid:logo.png" width="120" height="40">', [related], "example.com"
    )
    assert 'width="120" height="40"' in html and "cid:logo.png" not in html


def test_no_colour_is_forced_so_that_a_dark_theme_stays_readable():
    html = _rendered_html()
    assert not re.search(r"(?<![-a-z])color\s*:", html)
    assert "background" not in html and "bgcolor" not in html
