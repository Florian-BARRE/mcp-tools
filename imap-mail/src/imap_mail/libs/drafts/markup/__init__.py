# ====== Code Summary ======
# The Markdown of a draft's body: a parser that cuts it into blocks, and the blocks, each rendering
# itself to Outlook-safe HTML and to plain text.

# --------------------- Blocks --------------------- #
from .markup_block import MarkupBlock

# --------------------- Parsing -------------------- #
from .block_parser import BlockParser

# ------------------- Public API ------------------- #
__all__ = ["MarkupBlock", "BlockParser"]
