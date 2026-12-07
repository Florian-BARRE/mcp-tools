# ====== Code Summary ======
# Image of imap-mail. Built from the repository root (the server depends on ../common by path):
#   docker build -f imap-mail/Dockerfile --build-arg APP_GID=<task folders gid> -t imap-mail .
# Stages: build (uv, the exact lock, no dev tools, common copied in, bytecode compiled) → server
# (slim Python, non-root fixed uid/gid, nothing writable but the task folders) → smoke (server plus
# the in-memory sample mailbox of tests/support: the image smoke test only, never published) →
# runtime (the production image, last so a build without --target gives it). Secrets come at run
# time, from files (Docker secrets), never from the image. Guide: docs/guides/docker.md.

# Python and uv pinned by digest; the Python release is the one of .python-version.
ARG PYTHON_IMAGE=python:3.15.2-slim-trixie@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f

FROM ${UV_IMAGE} AS uv

# ───── build: the virtual environment from the exact lock ─────
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /src
COPY common/ common/
COPY imap-mail/pyproject.toml imap-mail/uv.lock imap-mail/README.md imap-mail/.python-version imap-mail/
COPY imap-mail/src/ imap-mail/src/
WORKDIR /src/imap-mail
# --no-editable: common is copied into the environment, so /src is not needed at run time.
RUN uv sync --locked --no-dev --no-editable

# ───── server: what every runtime stage shares ─────
FROM ${PYTHON_IMAGE} AS server
# The gid of the host group that reads the task folders (the group of the task folders' users), so the files this
# server writes into the bind-mounted folders stay readable by that group.
ARG APP_UID=10001
ARG APP_GID=10001
RUN groupadd --gid "${APP_GID}" app \
    && useradd --uid "${APP_UID}" --gid "${APP_GID}" --no-create-home --home-dir /nonexistent \
       --shell /usr/sbin/nologin app \
    && mkdir -p /data/drop /data/outbox \
    && chown "${APP_UID}:${APP_GID}" /data/drop
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:${PATH} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    IMAP_MAIL_HOST=0.0.0.0 \
    IMAP_MAIL_PORT=8000 \
    IMAP_MAIL_DROP_ROOT=/data/drop \
    IMAP_MAIL_OUTBOX_ROOT=/data/outbox \
    IMAP_MAIL_MCP_TOKEN_FILE=/run/secrets/mcp_token
USER ${APP_UID}:${APP_GID}
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["imap-mail", "health"]
ENTRYPOINT ["imap-mail"]
CMD ["serve"]

# ───── smoke: the server on the in-memory sample mailbox (scripts/check_image.py only) ─────
FROM server AS smoke
COPY imap-mail/tests/support/__init__.py /opt/smoke/support/__init__.py
COPY imap-mail/tests/support/sample/ /opt/smoke/support/sample/
ENV PYTHONPATH=/opt/smoke
ENTRYPOINT ["python", "-m", "support.sample"]
CMD ["serve"]

# ───── runtime: the production image (the default target) ─────
FROM server AS runtime
