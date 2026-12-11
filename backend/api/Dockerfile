FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

FROM python:3.14-slim
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY backend/api/app/ backend/api/app/
COPY backend/utils/ backend/utils/
# Types et macros du modèle, rejoués au démarrage.
COPY pipeline/sql/20_model/legal/ pipeline/sql/20_model/legal/
ENV PATH="/app/.venv/bin:$PATH"
# Extensions (S3, DuckLake) installées à la construction : pas de téléchargement au démarrage.
RUN python -c "import duckdb; c = duckdb.connect(); [c.install_extension(e) for e in ('httpfs', 'ducklake', 'postgres')]"
EXPOSE 8000
CMD ["uvicorn", "backend.api.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
