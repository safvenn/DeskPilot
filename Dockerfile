FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY app/ app/
COPY frontend/ frontend/

RUN uv sync --locked --all-packages

COPY frontend2/public/ frontend2/public/

ENV PATH="/app/.venv/bin:$PATH"
