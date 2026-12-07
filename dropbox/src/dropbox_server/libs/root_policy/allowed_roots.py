# ====== Code Summary ======
# AllowedRoots: the access decision of the folder guard, made on Dropbox's own canonical paths
# (`path_lower`, as Dropbox returns it) and on whole path components. The declared roots are
# resolved once through Dropbox into their canonical form; until then nothing is allowed (fail
# closed). With no root declared, the whole account is readable.

# ====== Standard Library Imports ======
from __future__ import annotations

# ====== Third-Party Library Imports ======
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..public_models import DropboxCategory
from .path_syntax import ROOT, PathSyntax


class AllowedRoots:
    """The Dropbox folders the tools may read.

    Args:
        declared (tuple[str, ...]): The roots as configured ('/Clients/ACME'); empty, or one of
            them the top ('/'), means the whole account.

    Raises:
        Refusal: BAD_PATH if a declared root is not a plain Dropbox path.
    """

    _declared: tuple[str, ...]
    _canonical: tuple[str, ...] | None

    def __init__(self, declared: tuple[str, ...]) -> None:
        normal = tuple(PathSyntax.normalize(root) for root in declared)
        self._declared = () if ROOT in normal else normal
        # The canonical lower paths, set once Dropbox has resolved every declared root.
        self._canonical = None if self._declared else ()

    # =======================
    #   Private Methods
    # =======================
    @staticmethod
    def _valid_lower(path_lower: object) -> bool:
        """A canonical path as Dropbox returns it: absolute, whole components, no trailing '/'."""
        if not isinstance(path_lower, str) or not path_lower.startswith("/"):
            return False
        try:
            return PathSyntax.normalize(path_lower) == path_lower
        except Refusal:
            return False

    # =======================
    #   Public Methods
    # =======================
    @property
    def declared(self) -> tuple[str, ...]:
        """The roots as configured; empty when everything is readable."""
        return self._declared

    @property
    def resolved(self) -> bool:
        """Whether the canonical roots are known."""
        return self._canonical is not None

    @property
    def canonical(self) -> tuple[str, ...]:
        """The canonical lower paths of the roots (empty for the whole account).

        Raises:
            Refusal: DROPBOX_UNAVAILABLE while they are not resolved (nothing is allowed then).
        """
        if self._canonical is None:
            raise Refusal(DropboxCategory.DROPBOX_UNAVAILABLE)
        return self._canonical

    def set_canonical(self, lowers: list[str]) -> None:
        """Record the canonical lower path of every declared root, as Dropbox returned it.

        Raises:
            Refusal: BAD_PATH if one of them is not a canonical absolute path.
        """
        if len(lowers) != len(self._declared) or not all(map(self._valid_lower, lowers)):
            raise Refusal(DropboxCategory.BAD_PATH)
        self._canonical = tuple(lowers)

    def contains(self, path_lower: object) -> bool:
        """Whether a canonical path lies in (or is) one of the roots.

        Returns:
            bool: False for a missing or malformed path.

        Raises:
            Refusal: DROPBOX_UNAVAILABLE while the roots are not resolved.
        """
        if not self._valid_lower(path_lower):
            return False
        roots = self.canonical
        return not roots or any(
            path_lower == root or str(path_lower).startswith(root + "/") for root in roots
        )

    def folder_allowed(self, folder_lower: str) -> bool:
        """Whether a listed folder may be listed: the top only for the whole account."""
        if folder_lower == ROOT:
            return not self.canonical
        return self.contains(folder_lower)
