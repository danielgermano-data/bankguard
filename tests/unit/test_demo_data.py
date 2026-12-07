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


def test_blank_csv_fields_are_python_none(tmp_path, monkeypatch):
    generate_demo_data(tmp_path)
    monkeypatch.setattr(run_pipeline, "RAW_DIR", tmp_path)
    customer = run_pipeline.read_csv("clientes.csv").iloc[1].to_dict()
    assert customer["email"] is None
    assert customer["telefone"] is None


def test_rejected_payload_converts_missing_values_to_json_null():
    import json
    from unittest.mock import Mock

    import pandas as pd

    connection = Mock()
    run_pipeline.reject_record(
        connection,
        "demo.csv",
        2,
        "invalid",
        {
            "email": float("nan"),
            "telefone": pd.NA,
            "name": "Demo",
        },
    )
    payload = connection.execute.call_args.args[1][3]
    assert json.loads(payload) == {"email": None, "telefone": None, "name": "Demo"}
    assert "NaN" not in payload
