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
