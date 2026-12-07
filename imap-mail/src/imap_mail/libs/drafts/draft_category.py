# ====== Code Summary ======
# DraftCategory: the refusal reasons of create_draft, added to the shared ones. Labels are fixed:
# they never quote an address, a file name or a header the client sent.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import RefusalCategory


class DraftCategory(RefusalCategory):
    """Why a draft was refused, as the client sees it."""

    NO_RECIPIENT = ("no_recipient", "to must hold at least one recipient")
    BAD_HEADER = (
        "bad_header",
        "an address is invalid or a header holds forbidden characters (to, cc, bcc, subject)",
    )
    SENDER_NOT_ALLOWED = (
        "sender_not_allowed",
        "from_address is not one of the sender identities configured for this mailbox",
    )
    SUBJECT_TOO_LONG = ("subject_too_long", "the subject is longer than 500 characters")
    BODY_TOO_LONG = ("body_too_long", "body or html_body is longer than 500000 characters")
    HTML_REFUSED = (
        "html_refused",
        "html_body holds a refused tag (script, iframe, form, style...), an on...= attribute, a "
        "javascript: URL, a flex or grid layout, or an image that is not cid: with width and "
        "height attributes (no remote image)",
    )
    BAD_MESSAGE_REF = (
        "bad_message_ref",
        'each entry of attach_messages and the reply are {"folder": ..., "uid": ...}',
    )
    TOO_MANY_MESSAGES = ("too_many_messages", "attach_messages holds at most 5 messages")
    BAD_AREA = (
        "bad_area",
        "a draft file is 'outbox/<path>' or 'drop/<path>', the path inside that task folder",
    )
    FILE_TYPE_REFUSED = (
        "file_type_refused",
        "allowed: pdf, png, jpg, gif, webp, docx, xlsx, pptx, odt, ods, odp, doc, xls, ppt, "
        "zip, txt, csv, md, ics",
    )
    NOT_INLINE_IMAGE = ("not_inline_image", "an inline image is a png, jpg, gif or webp file")
    CONTENT_MISMATCH = ("content_mismatch", "a file's content does not match its extension")
    DUPLICATE_INLINE = ("duplicate_inline", "two inline images have the same name")
    INLINE_WITHOUT_HTML = (
        "inline_without_html",
        'inline_images need an html_body that shows them with <img src="cid:<name>">',
    )
    CID_MISSING = ("cid_missing", "html_body shows a cid: image not given in inline_images")
    CID_UNUSED = ("cid_unused", 'an inline image is not shown by html_body (src="cid:<name>")')
    TOTAL_TOO_LARGE = ("total_too_large", "the files of this draft are over the total limit")
    DRAFT_TOO_LARGE = (
        "draft_too_large",
        "the encoded draft is over the message limit: attach fewer or smaller files",
    )
