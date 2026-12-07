# ====== Code Summary ======
# AddressParser: turns « Name <user@host> » or a bare address into a validated
# email.headerregistry.Address, refusing control characters, a missing @ and anything the
# standard library cannot represent. The only parser of addresses in this server.

# ====== Standard Library Imports ======
from __future__ import annotations

from email.headerregistry import Address
from email.utils import parseaddr

# ====== Local Project Imports ======
from .header_text import HeaderText, HeaderValueError


class AddressParser:
    """Parse e-mail addresses."""

    @staticmethod
    def parse(raw: str) -> Address:
        """The address `raw` names.

        Raises:
            HeaderValueError: Not a single valid address.
        """
        if not isinstance(raw, str):
            raise HeaderValueError("an address is a string")
        HeaderText.checked(raw)
        name, spec = parseaddr(raw)
        local, at, domain = spec.rpartition("@")
        if not at or not local or not domain:
            raise HeaderValueError("not an address")
        try:
            return Address(display_name=name, addr_spec=spec)
        except ValueError, IndexError:
            raise HeaderValueError("not an address") from None
