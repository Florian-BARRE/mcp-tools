# ====== Code Summary ======
# RUNTIME_CONFIG: every environment variable of the server (IMAP_MAIL_*), read once, as raw
# strings. Nothing is cast here: the settings builder checks the values and reports every problem
# by name, never by value.

# ====== Third-Party Library Imports ======
from configplusplus import EnvConfigLoader, env_optional


class RUNTIME_CONFIG(EnvConfigLoader):
    """The raw environment of imap-mail (systemd, Docker, `uv run --env-file`)."""

    # ───── HTTP ─────
    IMAP_MAIL_HOST = env_optional("IMAP_MAIL_HOST", default="")
    IMAP_MAIL_PORT = env_optional("IMAP_MAIL_PORT", default="")
    IMAP_MAIL_ALLOWED_HOSTS = env_optional("IMAP_MAIL_ALLOWED_HOSTS", default="")

    # ───── Bearer keys (direct, or a file: Docker secret, root-only file) ─────
    IMAP_MAIL_MCP_TOKEN = env_optional("IMAP_MAIL_MCP_TOKEN", default="")
    IMAP_MAIL_MCP_TOKEN_FILE = env_optional("IMAP_MAIL_MCP_TOKEN_FILE", default="")
    IMAP_MAIL_MCP_TOKEN_NEXT = env_optional("IMAP_MAIL_MCP_TOKEN_NEXT", default="")
    IMAP_MAIL_MCP_TOKEN_NEXT_FILE = env_optional("IMAP_MAIL_MCP_TOKEN_NEXT_FILE", default="")

    # ───── Task folders and their limits ─────
    IMAP_MAIL_DROP_ROOT = env_optional("IMAP_MAIL_DROP_ROOT", default="")
    IMAP_MAIL_OUTBOX_ROOT = env_optional("IMAP_MAIL_OUTBOX_ROOT", default="")
    IMAP_MAIL_MAX_FILE_MB = env_optional("IMAP_MAIL_MAX_FILE_MB", default="")
    IMAP_MAIL_MAX_TOTAL_MB = env_optional("IMAP_MAIL_MAX_TOTAL_MB", default="")
    IMAP_MAIL_MAX_FILES = env_optional("IMAP_MAIL_MAX_FILES", default="")

    # ───── Messages and drafts ─────
    IMAP_MAIL_MAX_MESSAGE_MB = env_optional("IMAP_MAIL_MAX_MESSAGE_MB", default="")
    IMAP_MAIL_DRAFT_FILE_MB = env_optional("IMAP_MAIL_DRAFT_FILE_MB", default="")
    IMAP_MAIL_DRAFT_TOTAL_MB = env_optional("IMAP_MAIL_DRAFT_TOTAL_MB", default="")
    IMAP_MAIL_DRAFT_MESSAGE_MB = env_optional("IMAP_MAIL_DRAFT_MESSAGE_MB", default="")

    # ───── The mailbox account ─────
    IMAP_MAIL_ACCOUNT_HOST = env_optional("IMAP_MAIL_ACCOUNT_HOST", default="")
    IMAP_MAIL_ACCOUNT_PORT = env_optional("IMAP_MAIL_ACCOUNT_PORT", default="")
    IMAP_MAIL_ACCOUNT_USER = env_optional("IMAP_MAIL_ACCOUNT_USER", default="")
    IMAP_MAIL_ACCOUNT_PASSWORD = env_optional("IMAP_MAIL_ACCOUNT_PASSWORD", default="")
    IMAP_MAIL_ACCOUNT_PASSWORD_FILE = env_optional("IMAP_MAIL_ACCOUNT_PASSWORD_FILE", default="")
    IMAP_MAIL_IMAP_TIMEOUT_S = env_optional("IMAP_MAIL_IMAP_TIMEOUT_S", default="")
    IMAP_MAIL_DRAFTS_FOLDER = env_optional("IMAP_MAIL_DRAFTS_FOLDER", default="")
    IMAP_MAIL_FROM_ADDRESS = env_optional("IMAP_MAIL_FROM_ADDRESS", default="")
    IMAP_MAIL_FROM_ADDRESSES = env_optional("IMAP_MAIL_FROM_ADDRESSES", default="")

    # ───── The drafts' signature and layout ─────
    IMAP_MAIL_SIGNATURE_DIR = env_optional("IMAP_MAIL_SIGNATURE_DIR", default="")
    IMAP_MAIL_LAYOUT_FONT = env_optional("IMAP_MAIL_LAYOUT_FONT", default="")
    IMAP_MAIL_LAYOUT_FONT_SIZE_PX = env_optional("IMAP_MAIL_LAYOUT_FONT_SIZE_PX", default="")
    IMAP_MAIL_LAYOUT_TEXT_COLOR = env_optional("IMAP_MAIL_LAYOUT_TEXT_COLOR", default="")
    IMAP_MAIL_LAYOUT_MAX_WIDTH_PX = env_optional("IMAP_MAIL_LAYOUT_MAX_WIDTH_PX", default="")
