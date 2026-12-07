# ====== Code Summary ======
# AddressParser and SenderIdentities: valid addresses parse; control characters and non-addresses
# are refused; the configured identity is returned, matched by address whatever the case.

# ====== Third-Party Library Imports ======
import pytest
from imap_mail.libs.addresses import AddressParser, HeaderValueError, SenderIdentities


@pytest.mark.parametrize("raw", ["a@example.com\r\nBcc: x@y", "no address", "@example.com", 5])
def test_refused_addresses(raw):
    with pytest.raises(HeaderValueError):
        AddressParser.parse(raw)


def test_identities():
    identities = SenderIdentities("Owner <owner@example.com>", ("Alias <alias@example.com>",))
    assert identities.resolve(None) == "Owner <owner@example.com>"
    assert identities.resolve("ALIAS@example.com") == "Alias <alias@example.com>"
    with pytest.raises(HeaderValueError):
        identities.resolve("boss@evil.example")
    with pytest.raises(HeaderValueError):
        SenderIdentities("not an address")
