# ====== Code Summary ======
# Image of dropbox. Built from the repository root (the server depends on ../common by path):
#   docker build -f dropbox/Dockerfile --build-arg APP_GID=<clients gid> -t dropbox .
# Stages: build (uv, the exact lock, no dev tools, common copied in, bytecode compiled) → server (slim
# Python, non-root fixed uid/gid, nothing writable but the drop folder) → smoke (test only: the
# server over a fake Dropbox, built with --target smoke by the image smoke test) → runtime (the
# production image: the server stage as is, and the default target). Secrets come at run time, from
# files (Docker secrets), never from the image. Guide: docs/deployment.md.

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
COPY dropbox/pyproject.toml dropbox/uv.lock dropbox/README.md dropbox/.python-version dropbox/
COPY dropbox/src/ dropbox/src/
WORKDIR /src/dropbox
# --no-editable: common is copied into the environment, so /src is not needed at run time.
RUN uv sync --locked --no-dev --no-editable

# ───── server: what runs, shared by the smoke and production images ─────
FROM ${PYTHON_IMAGE} AS server
# The gid of the host group that reads the task folders (the clients' group), so the files this server
# writes into the bind-mounted drop folder stay readable by the clients.
ARG APP_UID=10001
ARG APP_GID=10001
RUN groupadd --gid "${APP_GID}" app \
    && useradd --uid "${APP_UID}" --gid "${APP_GID}" --no-create-home --home-dir /nonexistent \
       --shell /usr/sbin/nologin app \
    && mkdir -p /data/drop \
    && chown "${APP_UID}:${APP_GID}" /data/drop
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:${PATH} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DROPBOX_HOST=0.0.0.0 \
    DROPBOX_PORT=8000 \
    DROPBOX_DROP_ROOT=/data/drop \
    DROPBOX_MCP_TOKEN_FILE=/run/secrets/mcp_token
USER ${APP_UID}:${APP_GID}
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["dropbox", "health"]
ENTRYPOINT ["dropbox"]
CMD ["serve"]

# ───── smoke: test only, never published (the image smoke test builds it with --target smoke) ─────
FROM server AS smoke
# The fake Dropbox and the smoke command, from the server's tests (Dockerfile.dockerignore lets
# tests/support/ into this build's context); the command line is the real one.
COPY dropbox/tests/support/__init__.py /opt/smoke/support/__init__.py
COPY dropbox/tests/support/fakes/ /opt/smoke/support/fakes/
COPY dropbox/tests/support/smoke/ /opt/smoke/support/smoke/
ENV PYTHONPATH=/opt/smoke
ENTRYPOINT ["python", "-m", "support.smoke.smoke_server"]
CMD ["serve"]

# ───── runtime: the production image (the default target) ─────
FROM server AS runtime
