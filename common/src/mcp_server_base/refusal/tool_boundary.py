# ====== Code Summary ======
# ToolBoundary: the boundary of every MCP tool. It narrates each call (START / END with a run id),
# turns a Refusal into its public sentence and any other exception into internal_error with a
# reference; the log gets the exception's type and the reference only, never its text, a path or a
# secret.

# ====== Standard Library Imports ======
from __future__ import annotations

import functools
import secrets
from collections.abc import Callable
from typing import Any, Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass
from mcp.server.mcpserver.exceptions import ToolError

# ====== Local Project Imports ======
from .common_category import CommonCategory
from .refusal import Refusal

# ====== Constants ======
_RUN_ID_BYTES: Final[int] = 4


class ToolBoundary(LoggerClass):
    """Wrap tool functions so that only public categories ever reach the client."""

    def __init__(self) -> None:
        LoggerClass.__init__(self)

    # =======================
    #   Public Methods
    # =======================
    def wrap(self, fn: Callable[..., Any]) -> Callable[..., Any]:
        """Return `fn` guarded by the boundary, with the same name, signature and docstring.

        Args:
            fn (Callable[..., Any]): The tool function (its signature becomes the
                tool's input schema).

        Returns:
            Callable[..., Any]: The guarded function.
        """

        @functools.wraps(fn)
        def guarded(*args: Any, **kwargs: Any) -> Any:
            run_id = secrets.token_hex(_RUN_ID_BYTES)
            self.logger.info(f"START tool (name={fn.__name__}, run_id={run_id})")
            try:
                result = fn(*args, **kwargs)
            except Refusal as refusal:
                self.logger.info(
                    f"END tool (name={fn.__name__}, run_id={run_id}, "
                    f"refused={refusal.category.value})"
                )
                raise ToolError(refusal.public_text()) from None
            except Exception as err:  # noqa: BLE001 - the boundary: logged by type, answered by category
                self.logger.error(
                    f"END tool (name={fn.__name__}, run_id={run_id}, "
                    f"unexpected={type(err).__name__})"
                )
                public = Refusal(CommonCategory.INTERNAL_ERROR).public_text()
                raise ToolError(f"{public} (ref {run_id})") from None
            self.logger.info(f"END tool (name={fn.__name__}, run_id={run_id}, outcome=ok)")
            return result

        return guarded
