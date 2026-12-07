"""Generate deterministic fictional CSVs for a reproducible local demonstration."""

import argparse
import csv
from pathlib import Path

from etl.run_pipeline import RAW_DIR


def generate_demo_data(destination: Path) -> None:
    destination = Path(destination)
    tables = {
        "agencias.csv": [
            {
                "agencia_id": 1,
                "codigo_agencia": "0001",
                "nome_agencia": "Agencia Demo",
                "tipo_agencia": "DIGITAL",
                "endereco": "",
                "cidade": "Sao Paulo",
                "estado": "SP",
                "ativa": "true",
            }
        ],
        "produtos.csv": [
            {
                "produto_id": 1,
                "codigo_produto": "DEMO",
                "nome_produto": "Conta Demo",
                "categoria_produto": "CONTA",
                "descricao": "Dados ficticios",
                "ativo": "true",
            }
        ],
        "clientes.csv": [
            {
                "cliente_id": 1,
                "cpf": "12345678909",
                "nome_completo": "Pessoa Ficticia Demo",
                "data_nascimento": "1990-01-01",
                "email": "demo@example.invalid",
                "telefone": "",
                "renda_mensal": 5000,
                "score_risco": 20,
                "status_cliente": "ATIVO",
                "data_cadastro": "2026-01-01",
            },
            {
                "cliente_id": 2,
                "cpf": "11111111111",
                "nome_completo": "Registro Invalido",
                "data_nascimento": "1990-01-01",
                "email": "",
                "telefone": "",
                "renda_mensal": 0,
                "score_risco": 0,
                "status_cliente": "ATIVO",
                "data_cadastro": "2026-01-01",
            },
        ],
        "contas.csv": [
            {
                "conta_id": 1,
                "cliente_id": 1,
                "agencia_id": 1,
                "produto_id": 1,
                "numero_conta": "DEMO0001",
                "digito_conta": "0",
                "saldo_atual": 1000,
                "limite_credito": 0,
                "status_conta": "ATIVA",
                "data_abertura": "2026-01-01",
                "data_encerramento": "",
            }
        ],
        "transacoes.csv": [
            {
                "transacao_id": i,
                "codigo_transacao": f"00000000-0000-4000-8000-{i:012d}",
                "conta_origem_id": 1,
                "conta_destino_id": "",
                "tipo_transacao": "SAQUE",
                "canal": "ATM",
                "valor": amount,
                "moeda": "BRL",
                "data_hora_transacao": "2026-01-02 12:00:00",
                "status_transacao": "APROVADA",
                "codigo_autorizacao": "",
                "descricao": "Transacao ficticia",
                "ip_origem": "",
                "dispositivo_id": "",
            }
            for i, amount in [(1, 100), (2, 25000), (3, -10)]
        ],
    }
    existing = [name for name in tables if (destination / name).exists()]
    if existing:
        raise FileExistsError("Refusing to overwrite CSVs: " + ", ".join(existing))
    destination.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (destination / name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RAW_DIR)
    generate_demo_data(parser.parse_args().output)
