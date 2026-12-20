FROM python:3.12-slim AS dependencies

COPY --from=ghcr.io/astral-sh/uv:0.11.16 /uv /bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /srv/search

# 1. Dependencies, exactly as locked. INSTALL_DEV=1 adds the dev group (tests).
ARG INSTALL_DEV=0
COPY pyproject.toml uv.lock ./
RUN if [ "$INSTALL_DEV" = "1" ]; then uv sync --frozen; else uv sync --frozen --no-dev; fi

# Tests use deterministic vectors and a temporary LanceDB.
FROM dependencies AS test
COPY app ./app
RUN useradd --create-home --uid 1000 app
USER app

FROM dependencies AS runtime
# 2. The embedding model, at the revision written in app/config.py.
#    Only config.py is copied first, so a change of the other code
#    does not download the model again.
COPY app/__init__.py app/config.py ./app/
RUN python -c "\
from huggingface_hub import snapshot_download; \
from app.config import settings; \
snapshot_download( \
    repo_id=settings.model_name, \
    revision=settings.model_revision, \
    local_dir=settings.model_dir, \
    allow_patterns=['*.json', '*.safetensors', '*.py', '*.txt', '1_Pooling/*'], \
)"

# 3. The application code.
COPY app ./app

# 4. Run time: no access to the Hugging Face Hub, and not as root.
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1
RUN useradd --create-home --uid 1000 app && mkdir -p /data/lancedb && chown app:app /data/lancedb
USER app
