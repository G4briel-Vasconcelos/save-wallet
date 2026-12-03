"""
Testes com SQLite em memória (precisam de sqlalchemy e flet instalados).
Cobrem o saldo inicial gravado na tabela `configuracao`.
"""
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import financeiro as f
from core.database import Base
from core.models import Produto

HOJE = date(2026, 11, 29)


@pytest.fixture
def session():
    from core import models  # noqa: F401  (registra as tabelas no Base)

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def _add(session, tipo, preco, venc, pago=False):
    session.add(Produto(titulo="x", preco=preco, data_vencimento=venc,
                        categoria="casa", tipo=tipo, pago=pago))
    session.commit()


def test_saldo_inicial_padrao_e_zero(session):
    assert f.saldo_inicial(session) == Decimal("0.00")


def test_definir_e_ler_saldo_inicial(session):
    f.definir_saldo_inicial(session, Decimal("3200.50"))
    assert f.saldo_inicial(session) == Decimal("3200.50")
    f.definir_saldo_inicial(session, Decimal("-10"))  # atualiza, não duplica
    assert f.saldo_inicial(session) == Decimal("-10.00")


def test_ajustar_saldo_faz_o_saldo_bater_com_o_banco(session):
    _add(session, "Receita", 1000, date(2026, 11, 5))
    _add(session, "Despesa", 300, date(2026, 11, 10), pago=True)
    f.ajustar_saldo_para(session, Decimal("5000.00"), HOJE)
    assert f.saldo_em_caixa(session, HOJE) == Decimal("5000.00")


def test_ajustar_duas_vezes_nao_acumula(session):
    f.ajustar_saldo_para(session, Decimal("100"), HOJE)
    f.ajustar_saldo_para(session, Decimal("250"), HOJE)
    assert f.saldo_em_caixa(session, HOJE) == Decimal("250.00")


def test_painel_usa_saldo_inicial_e_resumo_do_mes(session):
    f.definir_saldo_inicial(session, Decimal("1000"))
    _add(session, "Receita", 3000, date(2026, 12, 5))
    _add(session, "Despesa", 400, date(2026, 12, 2))
    p = f.painel_do_mes(session, HOJE)
    assert p.saldo == Decimal("1000.00")
    assert p.disponivel.livre == Decimal("600.00")


def test_pago_vazio_vira_false_e_sinal_segue_o_tipo(session):
    p = Produto(titulo="x", preco=50, data_vencimento=date(2026, 11, 1),
                categoria="casa", tipo="Despesa", pago=None)
    session.add(p)
    session.commit()
    assert p.pago is False
    assert p.preco == Decimal("-50.00")

    p.tipo, p.preco = "Receita", -80
    session.commit()
    assert p.preco == 80



def test_core_nao_depende_do_flet():
    """O domínio (core/) não pode importar Flet: ícones e cores ficam em views/tema.py."""
    import ast
    from pathlib import Path

    for arquivo in (Path(__file__).resolve().parent.parent / "core").glob("*.py"):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            nomes = (
                [a.name for a in no.names] if isinstance(no, ast.Import)
                else [no.module or ""] if isinstance(no, ast.ImportFrom)
                else []
            )
            assert not any(n.split(".")[0] == "flet" for n in nomes), arquivo.name



def test_valor_fica_em_centavos_inteiros(session):
    from sqlalchemy import text

    session.add(Produto(titulo="x", preco=Decimal("0.1") + Decimal("0.2"), tipo="Receita",
                        data_vencimento=date(2026, 11, 1)))
    session.add(Produto(titulo="y", preco=35.099999999, tipo="Despesa",
                        data_vencimento=date(2026, 11, 1)))
    session.commit()
    brutos = session.execute(text('SELECT valor_centavos FROM "Produto" ORDER BY id')).scalars().all()
    assert brutos == [30, -3510]
    assert [p.preco for p in session.query(Produto).order_by(Produto.id)] == [
        Decimal("0.30"), Decimal("-35.10")
    ]


def test_data_de_pagamento_preenchida_e_apagada(session):
    p = Produto(titulo="x", preco=10, tipo="Despesa", data_vencimento=date(2026, 11, 1))
    session.add(p)
    session.commit()
    assert p.data_pagamento is None

    p.pago = True
    session.commit()
    assert p.data_pagamento == date.today()

    p.pago = False
    session.commit()
    assert p.data_pagamento is None


def test_excluir_serie_no_banco(session):
    from core import servicos

    for dados in servicos.gerar_lancamentos("TV", Decimal("100"), date(2026, 1, 10), "Despesa",
                                            "Casa", "Essencial", parcelas=4):
        session.add(Produto(**dados))
    session.add(Produto(titulo="avulso", preco=5, tipo="Despesa", data_vencimento=date(2026, 2, 1)))
    session.commit()

    ids = [p.id for p in session.query(Produto).order_by(Produto.data_vencimento) if p.serie_id]
    assert servicos.excluir_lancamento(session, ids[2], servicos.ESCOPO_ESTE_E_PROXIMOS) == 2
    assert servicos.excluir_lancamento(session, ids[0], servicos.ESCOPO_SERIE) == 2
    assert [p.titulo for p in session.query(Produto)] == ["avulso"]
    assert servicos.excluir_lancamento(session, 999) == 0
