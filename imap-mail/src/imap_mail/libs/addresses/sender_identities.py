# ====== Code Summary ======
# SenderIdentities: the From identities a draft may use, from the configuration only. A requested
# sender is matched by address (case ignored, display name ignored) and the configured entry is
# returned, display name included: the From header never comes from a client's free text.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Local Project Imports ======
from .address_parser import AddressParser
from .header_text import HeaderValueError


class SenderIdentities:
    """The configured sender identities, the first one being the default.

    Args:
        default (str): The default identity.
        others (tuple[str, ...]): The other identities a client may pick.

    Raises:
        HeaderValueError: An identity is not a valid address.
    """

    _identities: tuple[str, ...]

    def __init__(self, default: str, others: tuple[str, ...] = ()) -> None:
        self._identities = (default, *others)
        for identity in self._identities:
            AddressParser.parse(identity)

    @property
    def default(self) -> str:
        """The default identity."""
        return self._identities[0]

    def resolve(self, requested: str | None) -> str:
        """The configured identity matching `requested`, or the default for None.

        Raises:
            HeaderValueError: `requested` is not an address or not a configured identity.
        """
        if requested is None:
            return self.default
        wanted = AddressParser.parse(requested).addr_spec.lower()
        for identity in self._identities:
            if AddressParser.parse(identity).addr_spec.lower() == wanted:
                return identity
        raise HeaderValueError("sender not configured")
