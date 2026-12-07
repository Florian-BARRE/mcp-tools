# ====== Code Summary ======
# RUNTIME_CONFIG: every environment variable of the server, read once, as raw strings. Nothing is
# cast here: the settings builder checks the values and reports every problem by name, never by
# value (a cast error of configplusplus would quote the value, which may be a secret).

# ====== Third-Party Library Imports ======
from configplusplus import EnvConfigLoader, env_optional


class RUNTIME_CONFIG(EnvConfigLoader):
    """The raw environment of server-template (systemd, Docker, `uv run --env-file`)."""

    # ───── HTTP ─────
    SERVER_TEMPLATE_HOST = env_optional("SERVER_TEMPLATE_HOST", default="")
    SERVER_TEMPLATE_PORT = env_optional("SERVER_TEMPLATE_PORT", default="")
    SERVER_TEMPLATE_ALLOWED_HOSTS = env_optional("SERVER_TEMPLATE_ALLOWED_HOSTS", default="")

    # ───── Bearer keys (direct, or a file: Docker secret, root-only file) ─────
    SERVER_TEMPLATE_MCP_TOKEN = env_optional("SERVER_TEMPLATE_MCP_TOKEN", default="")
    SERVER_TEMPLATE_MCP_TOKEN_FILE = env_optional("SERVER_TEMPLATE_MCP_TOKEN_FILE", default="")
    SERVER_TEMPLATE_MCP_TOKEN_NEXT = env_optional("SERVER_TEMPLATE_MCP_TOKEN_NEXT", default="")
    SERVER_TEMPLATE_MCP_TOKEN_NEXT_FILE = env_optional(
        "SERVER_TEMPLATE_MCP_TOKEN_NEXT_FILE", default=""
    )

    # ───── Task folders ─────
    SERVER_TEMPLATE_DROP_ROOT = env_optional("SERVER_TEMPLATE_DROP_ROOT", default="")
    SERVER_TEMPLATE_OUTBOX_ROOT = env_optional("SERVER_TEMPLATE_OUTBOX_ROOT", default="")
    SERVER_TEMPLATE_MAX_FILE_MB = env_optional("SERVER_TEMPLATE_MAX_FILE_MB", default="")
    SERVER_TEMPLATE_MAX_TOTAL_MB = env_optional("SERVER_TEMPLATE_MAX_TOTAL_MB", default="")
    SERVER_TEMPLATE_MAX_FILES = env_optional("SERVER_TEMPLATE_MAX_FILES", default="")
