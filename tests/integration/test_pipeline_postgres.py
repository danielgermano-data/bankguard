"""Requires an explicitly disposable PostgreSQL database; the ETL rebuilds tables."""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app
from etl import run_pipeline
from etl.generate_demo_data import generate_demo_data


def test_full_pipeline_and_api(tmp_path, monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a disposable PostgreSQL database")
    generate_demo_data(tmp_path)
    monkeypatch.setattr(run_pipeline, "RAW_DIR", tmp_path)
    monkeypatch.setenv("DATABASE_URL", url)
    # Config is created on import; direct the API at the same isolated database.
    monkeypatch.setattr("app.core.database.settings.database_url", url)
    run_pipeline.run()
    with psycopg.connect(url) as conn:
        assert conn.execute("SELECT count(*) FROM dw.fato_transacoes").fetchone()[0] == 2
        assert (
            conn.execute("SELECT count(*) FROM auditoria.registros_rejeitados").fetchone()[0] == 2
        )
    with TestClient(app) as client:
        for path in [
            "/clientes",
            "/clientes/1",
            "/transacoes",
            "/transacoes/1",
            "/estatisticas",
            "/fraudes",
        ]:
            assert client.get(path).status_code == 200, path
        assert client.get("/clientes/999").status_code == 404
