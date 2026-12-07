from unittest.mock import patch

import pytest

from etl import run_pipeline
from etl.generate_demo_data import generate_demo_data


def test_demo_contains_valid_and_rejected_inputs(tmp_path, monkeypatch):
    generate_demo_data(tmp_path)
    monkeypatch.setattr(run_pipeline, "RAW_DIR", tmp_path)
    assert len(run_pipeline.read_csv("transacoes.csv")) == 3
    assert len(run_pipeline.read_csv("clientes.csv")) == 2
    with pytest.raises(FileExistsError):
        generate_demo_data(tmp_path)


def test_missing_inputs_do_not_touch_database(tmp_path, monkeypatch):
    monkeypatch.setattr(run_pipeline, "RAW_DIR", tmp_path)
    with patch.object(run_pipeline.psycopg, "connect") as connect:
        with pytest.raises(FileNotFoundError, match="generate_demo_data"):
            run_pipeline.run()
        connect.assert_not_called()
