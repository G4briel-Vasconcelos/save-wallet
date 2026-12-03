"""Migração do esquema antigo (preco Float) para a versão 2."""

import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import financeiro as f
from core.database import init_db
from core.migracoes import VERSAO_ATUAL

HOJE = date(2026, 12, 3)

ESQUEMA_ANTIGO = """
CREATE TABLE "Produto" (
    id INTEGER NOT NULL, titulo VARCHAR, preco FLOAT, data_vencimento DATE,
    categoria VARCHAR, sub_categoria VARCHAR, tipo VARCHAR, pago BOOLEAN,
    PRIMARY KEY (id)
);
CREATE TABLE configuracao (chave VARCHAR NOT NULL, valor VARCHAR, PRIMARY KEY (chave));
INSERT INTO configuracao VALUES ('saldo_inicial', '-110.00');
"""

LINHAS = [
    # id, titulo, preco, data, categoria, tipo, pago
    (1, "Salário", 1700.0, "2026-11-01", "Salário", "Receita", 0),
    (2, "Salário", 1700.0, "2026-12-01", "Salário", "Receita", 0),
    (3, "Salário", 1700.0, "2027-01-01", "Salário", "Receita", 0),
    (4, "TV (1/3)", -35.1, "2026-11-10", "Casa", "Despesa", 1),
    (5, "TV (2/3)", -35.1, "2026-12-10", "Casa", "Despesa", None),
    (6, "TV (3/3)", -35.1, "2027-01-10", "Casa", "Despesa", 0),
    (7, "Padaria", -10.0, "2026-12-10", "Alimentação", "Despesa", 1),  # paga adiantada
    (8, "Uber", -20.0, "2026-11-28", "Transporte", "Despesa", 1),
    (9, "Uber", -20.0, "2026-11-29", "Transporte", "Despesa", 0),       # mesmo mês: não é fixo
]


@pytest.fixture
def banco_antigo(tmp_path):
    caminho = tmp_path / "save_wallet.db"
    con = sqlite3.connect(caminho)
    con.executescript(ESQUEMA_ANTIGO)
    con.executemany(
        'INSERT INTO "Produto" (id, titulo, preco, data_vencimento, categoria, tipo, pago) '
        "VALUES (?, ?, ?, ?, ?, ?, ?)", LINHAS,
    )
    con.commit()
    con.close()
    return caminho


def _migrar(caminho):
    from core import migracoes

    engine = create_engine(f"sqlite:///{caminho.as_posix()}")
    from core import models  # noqa: F401
    from core.database import Base

    Base.metadata.create_all(engine)
    migracoes.migrar(engine, caminho, hoje=HOJE)
    return engine


def _linhas(caminho):
    con = sqlite3.connect(caminho)
    con.row_factory = sqlite3.Row
    return {r["id"]: dict(r) for r in con.execute('SELECT * FROM "Produto"')}


def test_migra_valores_series_e_pagamentos(banco_antigo):
    _migrar(banco_antigo)
    r = _linhas(banco_antigo)

    assert [r[i]["valor_centavos"] for i in (1, 4, 7)] == [170000, -3510, -1000]

    # Receitas: passadas viram recebidas; futura fica a confirmar.
    assert [r[i]["pago"] for i in (1, 2, 3)] == [1, 1, 0]
    assert r[1]["data_pagamento"] == "2026-11-01"

    # Parcelas ligadas e numeradas; pago vazio virou 0.
    assert r[4]["serie_id"] == r[5]["serie_id"] == r[6]["serie_id"] is not None
    assert [(r[i]["parcela_numero"], r[i]["parcela_total"]) for i in (4, 5, 6)] == [(1, 3), (2, 3), (3, 3)]
    assert r[5]["pago"] == 0

    # Salário em meses diferentes = fixo. Uber duas vezes no mesmo mês = avulso.
    assert r[1]["serie_id"] == r[3]["serie_id"] and r[1]["recorrente"] == 1
    assert r[8]["serie_id"] is None and r[9]["serie_id"] is None

    # Paga adiantada: data de pagamento = hoje, não o vencimento futuro.
    assert r[7]["data_pagamento"] == HOJE.isoformat()

    # v3: colunas do cartão criadas e vazias (nada antigo era de cartão).
    assert all(x["cartao_id"] is None and x["data_compra"] is None for x in r.values())


def test_saldo_igual_antes_e_depois(banco_antigo):
    # Antes: receitas com data até hoje + saldo inicial - despesas pagas.
    antes = Decimal("-110") + 1700 + 1700 - Decimal("35.10") - 10 - 20

    engine = _migrar(banco_antigo)
    session = sessionmaker(bind=engine)()
    assert f.saldo_em_caixa(session, HOJE) == antes


def test_faz_backup_e_e_idempotente(banco_antigo):
    _migrar(banco_antigo)
    backups = list((banco_antigo.parent / "backups").glob("*.db"))
    assert len(backups) == 1

    antes = _linhas(banco_antigo)
    _migrar(banco_antigo)  # de novo: não muda nada nem faz outro backup
    assert _linhas(banco_antigo) == antes
    assert len(list((banco_antigo.parent / "backups").glob("*.db"))) == 1

    con = sqlite3.connect(banco_antigo)
    assert con.execute("SELECT valor FROM configuracao WHERE chave='schema_version'").fetchone()[0] == str(VERSAO_ATUAL)


def test_banco_novo_nao_faz_backup(tmp_path):
    caminho = tmp_path / "novo.db"
    engine = create_engine(f"sqlite:///{caminho.as_posix()}")
    init_db(engine, caminho)
    assert not (tmp_path / "backups").exists()
    con = sqlite3.connect(caminho)
    colunas = {r[1] for r in con.execute('PRAGMA table_info("Produto")')}
    assert "valor_centavos" in colunas and "preco" not in colunas
    assert {"cartao_id", "data_compra", "meta_id"} <= colunas
