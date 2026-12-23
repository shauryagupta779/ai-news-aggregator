FROM ghcr.io/astral-sh/uv:0.13.16 AS uv

FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Docling's document conversion stack needs these shared libraries at runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=uv /uv /uvx /bin/
COPY pyproject.toml uv.lock README.md ./
COPY app ./app
COPY main.py ./main.py
COPY src ./src

RUN uv sync --frozen --no-dev --no-cache

# Render's Cron Job runs this command once per schedule. Tables are created
# idempotently before collection; --send-email opts into Gmail delivery.
CMD ["sh", "-c", "python -m app.database.create_tables && exec python main.py --hours 24 --digest-limit 10 --send-email"]
