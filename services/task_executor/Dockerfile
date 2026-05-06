# Stage 1 — Install runtime dependencies
FROM python:3.12-slim AS builder

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir --user \
    fastapi uvicorn[standard] \
    "sqlalchemy[asyncio]" asyncpg \
    "passlib[bcrypt]" pyjwt httpx pydantic

# Stage 2 — Runtime image
FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy shared library + this service
COPY shared/ shared/
# Copy entire services folder so sibling packages (e.g. agent_core) are available
COPY services/ services/

EXPOSE 8000

CMD ["uvicorn", "services.task_executor.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
