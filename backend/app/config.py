"""Environment configuration; connection syntax is validated by Psycopg."""

import os
from pathlib import Path


def recommendation_artifacts():
    """Resolve the matched LightGCN bundle independently of the working directory."""
    default = Path(__file__).resolve().parents[2] / "ml/artifacts/lightgcn"
    return Path(os.getenv("RECOMMENDATION_ARTIFACTS", str(default))).resolve()


def recommendation_demo_enabled():
    """Explicit opt-in: arbitrary dataset IDs are a demo tool, not authentication."""
    return os.getenv("RECOMMENDATION_DEMO_ENABLED", "false").lower() == "true"


def gru_artifacts():
    default = Path(__file__).resolve().parents[2] / 'ml/artifacts/gru4rec'
    return Path(os.getenv('GRU4REC_ARTIFACTS', str(default))).resolve()


def database_settings():
    """Return the DSN and options, preserving DATABASE_URL precedence."""
    options = {"connect_timeout": 5,
               "options": "-c statement_timeout=10000"}
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        options.update(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=os.getenv("PGPORT", "5432"),
            dbname=os.getenv("PGDATABASE", os.getenv("POSTGRES_DB", "recommendation")),
            user=os.getenv("PGUSER", os.getenv("POSTGRES_USER", "recommendation")),
            password=os.getenv("PGPASSWORD", os.getenv("POSTGRES_PASSWORD", "")),
        )
    return dsn or "", options


def cors_origins():
    """Return the configured frontend origin allowlist."""
    return [origin.strip() for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if origin.strip()]
