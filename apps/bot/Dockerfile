# Built from the workspace root: docker build -f apps/bot/Dockerfile .

ARG PYTHON_IMAGE=python:3.13-slim

FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /src
# Third-party packages first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
COPY apps/bot/pyproject.toml apps/bot/
COPY libs/sprint-reports/pyproject.toml libs/sprint-reports/
RUN uv sync --frozen --no-dev --no-install-workspace --package marcolongol-bot
COPY apps/bot apps/bot
COPY libs/sprint-reports libs/sprint-reports
RUN uv sync --frozen --no-dev --no-editable --package marcolongol-bot

# Not on PyPI. Keep the commit equal to the one in flake.nix (a test checks it).
FROM scratch AS webex
ADD https://github.com/marksull/err-backend-cisco-webex-teams.git#675c480dae283473dc795a85db1522174bfe0c66 /

FROM ${PYTHON_IMAGE}
# Links the package to this repo on GHCR.
LABEL org.opencontainers.image.source=https://github.com/marcolongol/marcolongol-bot
RUN useradd --uid 1000 --no-create-home bot && install -d -o bot -g bot /data
COPY --from=webex /CiscoWebexTeams.py /CiscoWebexTeams.plug /LICENSE /app/webex/
COPY --from=build /app/.venv /app/.venv
COPY apps/bot/config.py /app/
ENV PATH=/app/.venv/bin:$PATH \
    BOT_BACKEND=CiscoWebexTeams \
    BOT_DATA_DIR=/data \
    WEBEX_BACKEND_DIR=/app/webex \
    MPLCONFIGDIR=/tmp/matplotlib \
    PYTHONUNBUFFERED=1
WORKDIR /app
USER 1000:1000
# Errbot shuts down cleanly on Ctrl+C, but ignores the usual stop signal.
STOPSIGNAL SIGINT
CMD ["errbot", "-c", "/app/config.py"]
