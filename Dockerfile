FROM python:3.14-slim

# uv 0.14.0
COPY --from=ghcr.io/astral-sh/uv@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /bin/

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    HF_HOME=/home/deskpilot/.cache/huggingface

COPY pyproject.toml uv.lock ./

RUN --mount=type=cache,target=/root/.cache/uv \
    UV_HTTP_TIMEOUT=300 UV_CONCURRENT_DOWNLOADS=4 \
    uv sync --locked --no-install-project --link-mode=copy

COPY app/ app/
COPY frontend2/public/ frontend2/public/
COPY evaluation/ evaluation/

RUN groupadd --system deskpilot \
    && useradd --system --gid deskpilot --create-home deskpilot \
    && mkdir -p "$HF_HOME" \
    && chown -R deskpilot:deskpilot /home/deskpilot

USER deskpilot

EXPOSE 8000 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
