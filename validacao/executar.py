"""Confere os depósitos e saques em dinheiro de uma conta da base PKDD'99."""

import csv
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import uuid
from zipfile import ZipFile

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from etl import run_pipeline as etl
from etl.generate_demo_data import generate_demo_data
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings

SHA = "affa4477572e9d8f2de6beff8a525d37c056d5d8e4a9670dd8c7636208c002ce"


@contextmanager
def banco_temporario():
    """Cria um banco exclusivo para esta execução e remove apenas esse banco."""
    admin = os.environ["POSTGRES_ADMIN_DSN"]
    nome = "validacao_" + uuid.uuid4().hex
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nome)))
        try:
            yield psycopg.conninfo.make_conninfo(admin, dbname=nome)
        finally:
            conn.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(nome))
            )


def selecionar(arquivo):
    if hashlib.sha256(arquivo.read_bytes()).hexdigest() != SHA:
        raise ValueError(
            "Arquivo diferente da distribuição PKDD'99 usada nesta avaliação"
        )
    with ZipFile(arquivo) as z, z.open("trans.asc") as f:
        return [
            r
            for r in csv.DictReader(
                io.TextIOWrapper(f, encoding="latin1"), delimiter=";"
            )
            if r["account_id"] == "1"
            and (r["type"], r["operation"]) in {("PRIJEM", "VKLAD"), ("VYDAJ", "VYBER")}
            and Decimal(r["amount"]) > 0
        ]


def executar(arquivo):
    linhas = selecionar(arquivo)
    with TemporaryDirectory() as tmp, banco_temporario() as dsn:
        pasta = Path(tmp)
        generate_demo_data(pasta)
        # Só a conta técnica válida recebe os lançamentos da amostra.
        for nome in ("clientes.csv", "contas.csv"):
            p = pasta / nome
            with p.open(encoding="utf-8") as f:
                primeira = next(csv.DictReader(f))
            with p.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=primeira)
                w.writeheader()
                w.writerow(primeira)
        p = pasta / "transacoes.csv"
        with p.open(encoding="utf-8") as f:
            modelo = next(csv.DictReader(f))
        with p.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=modelo)
            w.writeheader()
            for r in linhas:
                credito = r["type"] == "PRIJEM"
                w.writerow(
                    modelo
                    | dict(
                        transacao_id=r["trans_id"],
                        codigo_transacao=str(
                            uuid.uuid5(uuid.NAMESPACE_URL, "pkdd99:" + r["trans_id"])
                        ),
                        conta_origem_id="" if credito else 1,
                        conta_destino_id=1 if credito else "",
                        tipo_transacao="DEPOSITO" if credito else "SAQUE",
                        canal="AGENCIA",
                        moeda="CZK",
                        valor=r["amount"],
                        data_hora_transacao=datetime.strptime(
                            r["date"], "%y%m%d"
                        ).strftime("%Y-%m-%d 12:00:00"),
                        descricao="PKDD 1999",
                    )
                )
        with (
            patch.object(etl, "RAW_DIR", pasta),
            patch.dict(os.environ, {"DATABASE_URL": dsn}),
        ):
            etl.run()
            etl.run()
        with psycopg.connect(dsn) as c:
            esperado = sum(Decimal(r["amount"]) for r in linhas)
            n, soma = c.execute(
                "SELECT count(*), sum(valor) FROM dw.fato_transacoes"
            ).fetchone()
            op = c.execute(
                "SELECT count(*), sum(valor) FROM operacional.tabela_transacoes WHERE moeda='CZK'"
            ).fetchone()
            erros = c.execute(
                "SELECT count(*) FROM auditoria.registros_rejeitados"
            ).fetchone()[0]
            assert (
                n == len(linhas) > 1
                and soma == esperado
                and op == (n, esperado)
                and erros == 0
            )
            with (
                patch.object(settings, "database_url", dsn),
                TestClient(app) as cliente,
            ):
                resposta = cliente.get("/estatisticas")
                resposta.raise_for_status()
                resumo = resposta.json()["resumo"]
                assert (
                    resumo["total_transacoes"] == n
                    and Decimal(str(resumo["valor_total"])) == esperado
                )
            return dict(
                fonte_sha256=SHA,
                conta_publica="1",
                lancamentos=n,
                creditos=sum(r["type"] == "PRIJEM" for r in linhas),
                movimento_bruto_czk=str(soma),
                rejeitados=erros,
                execucoes_etl=2,
                duplicados_na_reexecucao=0,
                http_estatisticas=resposta.status_code,
            )


if __name__ == "__main__":
    print(json.dumps(executar(Path(sys.argv[1])), indent=2))
