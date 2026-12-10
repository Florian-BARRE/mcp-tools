# ====== Code Summary ======
# LayoutSettings: the look of every draft (font, size, text colour, width), set per deployment,
# defaulting to Arial 14 px, the reader's own text colour, 680 px; LayoutSettingsReader checks
# each value against a closed form, so nothing set here can break out of the inline style.

# ====== Standard Library Imports ======
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

# ====== Third-Party Library Imports ======
from mcp_server_base import SettingsChecker

# ====== Constants ======
LAYOUT_PREFIX: Final[str] = "IMAP_MAIL_LAYOUT_"
DEFAULT_FONT: Final[str] = "Arial, Helvetica, sans-serif"
DEFAULT_FONT_SIZE_PX: Final[int] = 14
# No colour: the reading client picks it, so that a dark theme stays readable.
DEFAULT_TEXT_COLOR: Final[str] = ""
DEFAULT_MAX_WIDTH_PX: Final[int] = 680
FONT_SIZE_RANGE: Final[tuple[int, int]] = (10, 24)
MAX_WIDTH_RANGE: Final[tuple[int, int]] = (400, 1200)
_FONT: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9 ,'-]{1,100}")
_COLOR: Final[re.Pattern[str]] = re.compile(r"(?:#[0-9A-Fa-f]{6})?")


@dataclass(frozen=True)
class LayoutSettings:
    """The look of the drafts.

    Attributes:
        font_family (str): The CSS font list.
        font_size_px (int): The text size.
        text_color (str): `#rrggbb`, or empty for the reading client's own.
        max_width_px (int): The widest the text block gets.
    """

    font_family: str
    font_size_px: int
    text_color: str
    max_width_px: int


class LayoutSettingsReader:
    """Read the layout settings.

    Args:
        checker (SettingsChecker): The checker collecting the shared problems.
        raw (Mapping[str, str]): The raw settings, for the checks the checker lacks.
    """

    _checker: SettingsChecker
    _raw: Mapping[str, str]
    _problems: list[str]

    def __init__(self, checker: SettingsChecker, raw: Mapping[str, str]) -> None:
        self._checker = checker
        self._raw = raw
        self._problems = []

    # =======================
    #   Private Methods
    # =======================
    def _text(self, suffix: str, default: str, pattern: re.Pattern[str], reason: str) -> str:
        raw = self._raw.get(f"{LAYOUT_PREFIX}{suffix}")
        value = raw.strip() if isinstance(raw, str) and raw.strip() else default
        if not pattern.fullmatch(value):
            self._problems.append(f"{LAYOUT_PREFIX}{suffix} {reason}")
        return value

    def _number(self, suffix: str, default: int, bounds: tuple[int, int]) -> int:
        value = self._checker.positive_int(f"{LAYOUT_PREFIX}{suffix}", default)
        low, high = bounds
        if value and not low <= value <= high:
            self._problems.append(f"{LAYOUT_PREFIX}{suffix} must be between {low} and {high}")
        return value

    # =======================
    #   Public Methods
    # =======================
    @property
    def problems(self) -> list[str]:
        """The problems of the checks the shared checker lacks."""
        return list(self._problems)

    def read(self) -> LayoutSettings:
        """The layout (meaningless until both the checker and `problems` are clean)."""
        return LayoutSettings(
            font_family=self._text(
                "FONT", DEFAULT_FONT, _FONT, "holds letters, digits, spaces, commas, quotes, dashes"
            ),
            font_size_px=self._number("FONT_SIZE_PX", DEFAULT_FONT_SIZE_PX, FONT_SIZE_RANGE),
            text_color=self._text("TEXT_COLOR", DEFAULT_TEXT_COLOR, _COLOR, "is #rrggbb"),
            max_width_px=self._number("MAX_WIDTH_PX", DEFAULT_MAX_WIDTH_PX, MAX_WIDTH_RANGE),
        )
