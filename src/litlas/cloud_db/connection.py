"""
litlas.cloud_db.connection
PostgreSQL connection handling for cloud-hosted Litlas.
"""
import tomllib
from pathlib import Path

import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


def database_url() -> str:
    """Return the PostgreSQL connection URL."""

    # 1. Deployment environment
    url = os.environ.get("DATABASE_URL", "").strip()

    if url:
        return url

    # 2. Local Streamlit secrets
    project_root = Path(__file__).resolve().parents[3]
    secrets_path = project_root / ".streamlit" / "secrets.toml"

    if secrets_path.is_file():
        with secrets_path.open("rb") as f:
            secrets = tomllib.load(f)

        url = secrets.get("DATABASE_URL", "").strip()

        if url:
            return url

    raise RuntimeError(
        "DATABASE_URL is not configured in the environment "
        "or .streamlit/secrets.toml."
    )


@contextmanager
def connect():
    """Open a PostgreSQL connection with transaction handling."""
    connection = psycopg.connect(
        conninfo=database_url(),
        row_factory=dict_row,
        connect_timeout=10,
    )

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
