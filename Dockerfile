FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY app/ app/
COPY frontend/ frontend/

RUN uv sync --locked --all-packages

ENV PATH="/app/.venv/bin:$PATH"