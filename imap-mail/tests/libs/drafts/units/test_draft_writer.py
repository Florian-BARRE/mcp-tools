# ====== Code Summary ======
# DraftWriter on the sample mailbox and real task folders: a reply draft carries its files, its
# inline images, the thread, « Re: », the quote and the signature before it; attached messages
# are .eml; the sender is one of the configured identities; the \Drafts folder is found; refused
# content or files stop before any connection; an unknown original, too many messages or a draft
# over a limit write nothing; the answer never carries a file's content.

# ====== Standard Library Imports ======
from email import message_from_bytes, policy
from pathlib import Path

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.drafts import DraftCategory, DraftLimits, DraftRequest, MessageRef
from imap_mail.libs.mailbox_access import MailboxCategory
from mcp_server_base import CommonCategory, Refusal
from support.builders import SampleMessages
from support.drafts import DraftKit


def _request(**changes) -> DraftRequest:
    values = {
        "to": ["Sandy <sandy@example.com>"],
        "subject": "CR",
        "body": "Bonjour Sandy,\n\n- **point** un\n- point deux",
        "attachments": ["drop/m/Devis.pdf"],
    }
    values.update(changes)
    return DraftRequest(**values)


def _parts(raw: bytes):
    draft = message_from_bytes(raw, policy=policy.default)
    html = draft.get_body(preferencelist=("html",)).get_content()
    text = draft.get_body(preferencelist=("plain",)).get_content().replace("\r\n", "\n")
    return draft, html, text


def test_a_reply_with_files_quote_and_signature(tmp_path: Path):
    kit = DraftKit(tmp_path)
    answer = kit.writer.create(
        "t1",
        _request(
            cc=["Copie <copie@example.com>"],
            html_body='<p>Bonjour</p><img src="cid:schema-1.png" width="10" height="10">',
            inline_images=["outbox/schema-1.png"],
            reply_to=MessageRef("INBOX", "7"),
        ),
    )
    assert answer["saved"] is True and answer["folder"] == "Brouillons"
    assert answer["subject"] == "Re: CR" and answer["quoted"] and answer["signature"]
    assert [a["filename"] for a in answer["attachments"]] == ["Devis.pdf"]
    assert "data" not in answer["attachments"][0]
    stored = kit.drafts()[answer["draft_uid"]]
    assert stored.draft is True and stored.seen is True
    draft, html, text = _parts(stored.raw)
    original = message_from_bytes(SampleMessages.report(), policy=policy.default)
    assert draft["In-Reply-To"] == original["Message-ID"]
    assert draft["Subject"] == "Re: CR" and draft["Cc"] == "Copie <copie@example.com>"
    assert html.index("Bonjour") < html.index("Prénom Nom") < html.index("a écrit")
    assert text.index("-- \nPrénom Nom") < text.index("a écrit :")
    images = [part for part in draft.walk() if part.get_content_type() == "image/png"]
    assert len(images) == 2


def test_the_light_markup_and_no_signature(tmp_path: Path):
    kit = DraftKit(tmp_path)
    answer = kit.writer.create("t1", _request(signature=False))
    _draft, html, text = _parts(kit.drafts()[answer["draft_uid"]].raw)
    assert "<li><strong>point</strong> un</li>" in html and "Prénom" not in html
    assert text == "Bonjour Sandy,\n\n- point un\n- point deux\n"
    assert answer["signature"] is False and answer["quoted"] is False


def test_a_mailbox_without_signature_ignores_the_argument(tmp_path: Path):
    kit = DraftKit(tmp_path, with_signature=False)
    assert kit.writer.create("t1", _request())["signature"] is False


def test_a_reply_without_quote(tmp_path: Path):
    kit = DraftKit(tmp_path)
    answer = kit.writer.create(
        "t1", _request(subject="RE: CR", reply_to=MessageRef("INBOX", "7"), quote_original=False)
    )
    assert answer["subject"] == "RE: CR" and answer["quoted"] is False


def test_messages_are_attached_as_eml(tmp_path: Path):
    kit = DraftKit(tmp_path)
    answer = kit.writer.create(
        "t1", _request(attachments=[], attach_messages=[MessageRef("INBOX", "8")])
    )
    (attached,) = answer["attached_messages"]
    assert attached["filename"].endswith(".eml") and attached["uid"] == "8"
    draft, _html, _text = _parts(kit.drafts()[answer["draft_uid"]].raw)
    parts = [part for part in draft.iter_attachments()]
    assert [part.get_content_type() for part in parts] == ["message/rfc822"]
    assert kit.mailbox.folders["INBOX"].messages["8"].seen is True


def test_a_configured_identity_only(tmp_path: Path):
    kit = DraftKit(tmp_path)
    answer = kit.writer.create("t1", _request(from_address="alias@example.com"))
    assert "alias@example.com" in answer["from"]
    with pytest.raises(Refusal) as caught:
        kit.writer.create("t1", _request(from_address="boss@evil.example"))
    assert caught.value.category is DraftCategory.SENDER_NOT_ALLOWED


@pytest.mark.parametrize(
    ("changes", "category"),
    [
        ({"to": []}, DraftCategory.NO_RECIPIENT),
        ({"subject": "x" * 501}, DraftCategory.SUBJECT_TOO_LONG),
        ({"attachments": ["outbox/missing.pdf"]}, CommonCategory.NOT_FOUND),
        ({"attachments": ["/absolute/path/example.pdf"]}, DraftCategory.BAD_AREA),
        ({"html_body": "<script>x</script>"}, DraftCategory.HTML_REFUSED),
        ({"html_body": '<img src="https://t.example/p.gif">'}, DraftCategory.HTML_REFUSED),
        ({"attach_messages": [MessageRef("INBOX", "8")] * 6}, DraftCategory.TOO_MANY_MESSAGES),
        (
            {
                "attachments": ["drop/m/Devis.pdf"] * 9,
                "attach_messages": [MessageRef("INBOX", "8")] * 2,
            },
            CommonCategory.TOO_MANY_FILES,
        ),
        ({"inline_images": ["outbox/schema-1.png"]}, DraftCategory.INLINE_WITHOUT_HTML),
    ],
)
def test_a_refused_draft_stops_before_any_connection(tmp_path: Path, changes, category):
    kit = DraftKit(tmp_path)
    with pytest.raises(Refusal) as caught:
        kit.writer.create("t1", _request(**changes))
    assert caught.value.category is category
    assert kit.mailbox.opened == 0


def test_bad_task_stops_first(tmp_path: Path):
    kit = DraftKit(tmp_path)
    with pytest.raises(Refusal) as task:
        kit.writer.create("t/1", _request())
    assert task.value.category is CommonCategory.BAD_TASK
    assert kit.mailbox.opened == 0


@pytest.mark.parametrize(
    "changes",
    [{"reply_to": MessageRef("INBOX", "99")}, {"attach_messages": [MessageRef("INBOX", "99")]}],
)
def test_an_unknown_message_writes_nothing(tmp_path: Path, changes):
    kit = DraftKit(tmp_path)
    with pytest.raises(Refusal) as caught:
        kit.writer.create("t1", _request(**changes))
    assert caught.value.category is MailboxCategory.MESSAGE_NOT_FOUND
    assert kit.drafts() == {}


def test_attached_messages_count_in_the_total(tmp_path: Path):
    kit = DraftKit(tmp_path, limits=DraftLimits(1_000_000, 100, 10))
    with pytest.raises(Refusal) as caught:
        kit.writer.create(
            "t1", _request(attachments=[], attach_messages=[MessageRef("INBOX", "7")])
        )
    assert caught.value.category is DraftCategory.TOTAL_TOO_LARGE
    assert kit.drafts() == {} and kit.mailbox.bodies_read == []


def test_a_message_over_the_remaining_budget_is_never_read(tmp_path: Path):
    plain = len(SampleMessages.plain())
    kit = DraftKit(tmp_path, limits=DraftLimits(1_000_000, plain + 100, 10))
    with pytest.raises(Refusal) as caught:
        kit.writer.create(
            "t1",
            _request(
                attachments=[],
                attach_messages=[MessageRef("INBOX", "8"), MessageRef("INBOX", "7")],
            ),
        )
    assert caught.value.category is DraftCategory.TOTAL_TOO_LARGE
    assert kit.mailbox.bodies_read == [("INBOX", "8")] and kit.drafts() == {}


def test_a_message_over_the_file_limit_is_never_read(tmp_path: Path):
    kit = DraftKit(tmp_path, limits=DraftLimits(100, 1_000_000, 10))
    with pytest.raises(Refusal) as caught:
        kit.writer.create(
            "t1", _request(attachments=[], attach_messages=[MessageRef("INBOX", "7")])
        )
    assert caught.value.category is CommonCategory.TOO_LARGE
    assert kit.mailbox.bodies_read == [] and kit.drafts() == {}


def test_a_draft_over_the_message_limit_is_never_written(tmp_path: Path):
    kit = DraftKit(tmp_path, max_message_bytes=3000)
    (kit.outbox / "t1" / "big.pdf").write_bytes(b"%PDF-" + b"x" * 5000)
    with pytest.raises(Refusal) as caught:
        kit.writer.create("t1", _request(attachments=["outbox/big.pdf"]))
    assert caught.value.category is DraftCategory.DRAFT_TOO_LARGE
    assert kit.drafts() == {}
