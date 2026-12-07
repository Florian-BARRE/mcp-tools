# ====== Code Summary ======
# DraftComposer: the MIME tree of a draft with related images, files and an attached message;
# fresh valid Content-IDs, distinct maps for two fragments; the cid: checks refused by category.

# ====== Standard Library Imports ======
import re
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.policy import SMTP

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import (
    AttachedFile,
    DraftCategory,
    DraftComposer,
    FileKind,
    RelatedImage,
    RenderedBody,
)
from mcp_server_base import Refusal
from support.builders import SampleMessages

PNG = b"\x89PNG\r\n\x1a\nimage"
DOMAIN = "example.com"


def _image(cid: str = "schema-1.png") -> RelatedImage:
    return RelatedImage(cid=cid, filename=cid, kind=FileKind.PNG, data=PNG)


def _headers() -> EmailMessage:
    message = EmailMessage()
    message["From"] = "owner@example.com"
    message["To"] = "sandy@example.com"
    message["Subject"] = "s"
    return message


def _tree(part):
    if part.is_multipart():
        return (part.get_content_type(), [_tree(child) for child in part.iter_parts()])
    return part.get_content_type()


def _compose(related=(), files=(), messages=()):
    html, pairs = DraftComposer.rewrite_cids(
        '<p>x</p><img src="cid:schema-1.png">' if related else "<p>x</p>", related, DOMAIN
    )
    draft = DraftComposer().compose(
        _headers(), RenderedBody(html=html, text="x\n"), pairs, list(files), list(messages)
    )
    return message_from_bytes(draft.as_bytes(policy=SMTP), policy=policy.default)


def test_the_full_tree():
    attached = message_from_bytes(SampleMessages.report(), policy=policy.default)
    msg = _compose(
        [_image()],
        [AttachedFile("Devis.pdf", FileKind.PDF, b"%PDF-1.7")],
        [("CR.eml", attached)],
    )
    assert _tree(msg) == (
        "multipart/mixed",
        [
            (
                "multipart/alternative",
                ["text/plain", ("multipart/related", ["text/html", "image/png"])],
            ),
            "application/pdf",
            ("message/rfc822", [_tree(attached)]),
        ],
    )
    related = msg.get_payload()[0].get_payload()[1]
    assert related.get_param("type") == "text/html"
    image = related.get_payload()[1]
    content_id = image["Content-ID"].strip("<>")
    assert re.fullmatch(r"[0-9a-f]{32}@example\.com", content_id)
    assert f"cid:{content_id}" in related.get_payload()[0].get_content()
    assert msg.get_payload()[2].get_filename() == "CR.eml"


def test_a_text_and_html_draft_without_files_is_an_alternative():
    assert _tree(_compose()) == ("multipart/alternative", ["text/plain", "text/html"])


def test_content_ids_are_fresh_and_maps_are_separate():
    first, pairs_one = DraftComposer.rewrite_cids(
        'src="cid:logo.png"', [_image("logo.png")], DOMAIN
    )
    second, pairs_two = DraftComposer.rewrite_cids(
        'src="cid:logo.png"', [_image("logo.png")], DOMAIN
    )
    assert first != second and pairs_one[0][0] != pairs_two[0][0]


@pytest.mark.parametrize(
    ("fragment", "images", "category"),
    [
        (None, [_image()], DraftCategory.INLINE_WITHOUT_HTML),
        ('<img src="cid:other.png">', [_image()], DraftCategory.CID_MISSING),
        ("<p>no image</p>", [_image()], DraftCategory.CID_UNUSED),
    ],
)
def test_cid_refusals(fragment, images, category):
    with pytest.raises(Refusal) as caught:
        DraftComposer.check_cids(fragment, images)
    assert caught.value.category is category
