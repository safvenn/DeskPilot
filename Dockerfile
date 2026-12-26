FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.4 /uv /uvx /bin/

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" \
    HF_HOME=/home/deskpilot/.cache/huggingface

COPY pyproject.toml uv.lock ./

# The retired Streamlit workspace remains in the repository metadata.
# Remove its declaration inside the image and use the existing frozen lock
# for the root project's dependencies only.
RUN python -c "from pathlib import Path; p=Path('pyproject.toml'); s=p.read_text(); start=s.index('[tool.uv.workspace]'); end=s.index('[tool.basedpyright]', start); p.write_text(s[:start]+s[end:])" \
    && uv sync --frozen --no-install-project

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
