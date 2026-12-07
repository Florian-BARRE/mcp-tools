# ====== Code Summary ======
# DropboxCall: runs one request of the Dropbox SDK and turns every failure into a Refusal with a
# public category. The log gets fixed fields only (the operation, the category, an exception
# type), never a remote message, a path or a secret.

# ====== Standard Library Imports ======
from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final, TypeVar

# ====== Third-Party Library Imports ======
import requests
from dropbox import exceptions, files
from loggerplusplus import LoggerClass
from mcp_server_base import Refusal

# ====== Local Project Imports ======
from ..public_models import DropboxCategory

# ====== Constants ======
# The OAuth error codes of a refused token refresh (RFC 6749 §5.2).
OAUTH_REFUSALS: Final[tuple[str, ...]] = ("invalid_grant", "invalid_client", "unauthorized_client")
T = TypeVar("T")


class DropboxCall(LoggerClass):
    """Run SDK requests behind public categories."""

    def __init__(self) -> None:
        LoggerClass.__init__(self)

    # =======================
    #   Private Methods
    # =======================
    def _refused(self, operation: str, category: DropboxCategory) -> Refusal:
        """Log one line of fixed fields and return the refusal to raise.

        Nothing Dropbox sent is logged, not even its request id: the call is found by the run id
        the shared tool boundary logs around it.
        """
        self.logger.warning(f"dropbox {operation}: {category.value}")
        return Refusal(category)

    @staticmethod
    def _route_category(error: Any) -> DropboxCategory:
        """The public category of a route error: not found, not a folder or file, else refused."""
        is_path = getattr(error, "is_path", None)
        lookup = error.get_path() if callable(is_path) and is_path() else None
        if not isinstance(lookup, files.LookupError):
            return DropboxCategory.DROPBOX_REFUSED
        if lookup.is_not_found():
            return DropboxCategory.NOT_FOUND
        if lookup.is_not_folder():
            return DropboxCategory.NOT_A_FOLDER
        if lookup.is_not_file():
            return DropboxCategory.NOT_A_FILE
        return DropboxCategory.DROPBOX_REFUSED

    # =======================
    #   Public Methods
    # =======================
    def run(self, operation: str, request: Callable[[], T]) -> T:
        """Run one SDK request.

        Args:
            operation (str): A fixed name of the operation, for the log.
            request (Callable[[], T]): The request.

        Returns:
            T: What the SDK returned.

        Raises:
            Refusal: A DropboxCategory for any failure of Dropbox, the network or the answer.
        """
        try:
            return request()
        except exceptions.ApiError as err:
            raise self._refused(operation, self._route_category(err.error)) from None
        except exceptions.AuthError:
            category = DropboxCategory.DROPBOX_AUTH_REFUSED
            raise self._refused(operation, category) from None
        except exceptions.RateLimitError:
            raise self._refused(operation, DropboxCategory.RATE_LIMITED) from None
        except exceptions.BadInputError as err:
            # A refused refresh (unknown app, revoked or wrong refresh token) is a 400 with an
            # OAuth code; the message itself is remote text and is only matched, never kept.
            refused = any(code in str(err.message) for code in OAUTH_REFUSALS)
            category = (
                DropboxCategory.DROPBOX_AUTH_REFUSED if refused else DropboxCategory.DROPBOX_REFUSED
            )
            raise self._refused(operation, category) from None
        except exceptions.HttpError, requests.RequestException:
            category = DropboxCategory.DROPBOX_UNAVAILABLE
            raise self._refused(operation, category) from None
        except (ValueError, KeyError, TypeError, AttributeError) as err:
            # A malformed answer (a refresh without its token, unreadable JSON, a broken metadata
            # object): the SDK's own exception may quote remote text, so only its type is logged.
            self.logger.warning(f"dropbox {operation}: malformed answer ({type(err).__name__})")
            raise Refusal(DropboxCategory.DROPBOX_UNAVAILABLE) from None
