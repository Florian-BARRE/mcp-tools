# ====== Code Summary ======
# RUNTIME_CONFIG: every environment variable of the server, read once, as raw strings. Nothing is
# cast here: the settings builder checks the values and reports every problem by name, never by
# value (a cast error of configplusplus would quote the value, which may be a secret).

# ====== Third-Party Library Imports ======
from configplusplus import EnvConfigLoader, env_optional


class RUNTIME_CONFIG(EnvConfigLoader):
    """The raw environment of dropbox (systemd, Docker, `uv run --env-file`)."""

    # ───── HTTP ─────
    DROPBOX_HOST = env_optional("DROPBOX_HOST", default="")
    DROPBOX_PORT = env_optional("DROPBOX_PORT", default="")
    DROPBOX_ALLOWED_HOSTS = env_optional("DROPBOX_ALLOWED_HOSTS", default="")

    # ───── Bearer keys (direct, or a file: Docker secret, root-only file) ─────
    DROPBOX_MCP_TOKEN = env_optional("DROPBOX_MCP_TOKEN", default="")
    DROPBOX_MCP_TOKEN_FILE = env_optional("DROPBOX_MCP_TOKEN_FILE", default="")
    DROPBOX_MCP_TOKEN_NEXT = env_optional("DROPBOX_MCP_TOKEN_NEXT", default="")
    DROPBOX_MCP_TOKEN_NEXT_FILE = env_optional("DROPBOX_MCP_TOKEN_NEXT_FILE", default="")

    # ───── Task folders ─────
    DROPBOX_DROP_ROOT = env_optional("DROPBOX_DROP_ROOT", default="")
    DROPBOX_MAX_FILE_MB = env_optional("DROPBOX_MAX_FILE_MB", default="")

    # ───── Dropbox account (secrets direct, or as files) ─────
    DROPBOX_APP_KEY = env_optional("DROPBOX_APP_KEY", default="")
    DROPBOX_APP_SECRET = env_optional("DROPBOX_APP_SECRET", default="")
    DROPBOX_APP_SECRET_FILE = env_optional("DROPBOX_APP_SECRET_FILE", default="")
    DROPBOX_REFRESH_TOKEN = env_optional("DROPBOX_REFRESH_TOKEN", default="")
    DROPBOX_REFRESH_TOKEN_FILE = env_optional("DROPBOX_REFRESH_TOKEN_FILE", default="")
    DROPBOX_ALLOWED_ROOTS = env_optional("DROPBOX_ALLOWED_ROOTS", default="")
    DROPBOX_TIMEOUT_S = env_optional("DROPBOX_TIMEOUT_S", default="")
