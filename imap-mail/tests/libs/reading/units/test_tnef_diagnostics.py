# ====== Code Summary ======
# A winmail.dat the TNEF parser complains about, read through get_message: the parser's own
# records (a checksum, the version bytes 7e512a6d read from the file) reach neither the standard
# library's logging nor the standard error, and the message is still answered.

# ====== Standard Library Imports ======
import logging

# ====== Third-Party Library Imports ======
from imap_mail.libs import AttachmentExtractor, MessageView, TnefUnpacker
from imap_mail.libs.reading import MessageReader
from support.builders import SampleMessages
from support.sample import SampleFolder, SampleMailbox, SampleMessage


def test_the_parser_logs_nothing_from_the_file(caplog, capsys):
    mailbox = SampleMailbox(
        {"INBOX": SampleFolder(messages={"1": SampleMessage(SampleMessages.odd_winmail())})}
    )
    reader = MessageReader(mailbox, MessageView(AttachmentExtractor(TnefUnpacker())))
    with caplog.at_level(logging.DEBUG):
        message = reader.get_message("INBOX", "1", 1000, 0)
    captured = capsys.readouterr()
    assert message["attachments"][0]["filename"] == "winmail.dat"
    assert not [record for record in caplog.records if record.name.startswith("tnefparse")]
    for text in (caplog.text, captured.err, captured.out):
        assert "7e512a6d" not in text and "Checksum" not in text
