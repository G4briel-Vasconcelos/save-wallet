"""Metas e reserva de emergência (core/metas.py)."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import financeiro as f
from core import metas as m
from core import planejamento as pl
from core.database import Base
from core.models import Produto

HOJE = date(2026, 12, 3)


# ---------- regras puras ----------
def test_guardado_soma_aportes_pagos_e_tira_resgates():
    mov = [("Despesa", -500, True), ("Despesa", -200, False), ("Receita", 100, True)]
    assert m.guardado(mov) == Decimal("400.00")


def test_custo_essencial_media_dos_ultimos_3_meses_completos():
    linhas = [
        (date(2026, 9, 10), -1000), (date(2026, 10, 10), -1200),
        (date(2026, 11, 10), -1400), (date(2026, 11, 20), -100),
        (date(2026, 8, 10), -9999),   # fora da janela
        (date(2026, 12, 1), -5000),   # mês atual: não entra
        (None, -1),
    ]
    assert m.custo_essencial_mensal(linhas, HOJE) == Decimal("1233.33")


def test_custo_essencial_ignora_meses_sem_uso_e_usa_mes_atual_sem_historico():
    assert m.custo_essencial_mensal([(date(2026, 11, 5), -900)], HOJE) == Decimal("900.00")
    assert m.custo_essencial_mensal([(date(2026, 12, 5), -700)], HOJE) == Decimal("700.00")
    assert m.custo_essencial_mensal([], HOJE) == Decimal("0.00")


@pytest.mark.parametrize("inicio,fim,esperado", [
    (date(2026, 12, 3), date(2027, 6, 3), 7),
    (date(2026, 12, 3), date(2027, 6, 2), 6),
    (date(2026, 12, 3), date(2026, 12, 20), 1),
    (date(2026, 12, 3), date(2026, 12, 1), 1),
])
def test_meses_entre(inicio, fim, esperado):
    assert m.meses_entre(inicio, fim) == esperado


def test_progresso_com_prazo():
    p = m.ProgressoMeta(id=1, nome="Viagem", tipo=m.TIPO_OBJETIVO, alvo=Decimal("6000"),
                        guardado=Decimal("1800"), prazo=date(2027, 6, 3), hoje=HOJE)
    assert p.falta == Decimal("4200") and p.fracao == pytest.approx(0.3)
    assert p.meses_restantes == 7 and p.aporte_mensal == Decimal("600.00")
    assert not p.concluida and not p.atrasada


def test_progresso_concluida_atrasada_e_sem_prazo():
    ok = m.ProgressoMeta(1, "x", m.TIPO_OBJETIVO, Decimal("100"), Decimal("150"), date(2026, 1, 1), HOJE)
    assert ok.concluida and ok.fracao == 1.0 and ok.aporte_mensal == 0 and not ok.atrasada
    atrasada = m.ProgressoMeta(1, "x", m.TIPO_OBJETIVO, Decimal("100"), Decimal("10"), date(2026, 1, 1), HOJE)
    assert atrasada.atrasada and atrasada.aporte_mensal is None
    sem = m.ProgressoMeta(1, "x", m.TIPO_OBJETIVO, Decimal("100"), Decimal("10"), None, HOJE)
    assert sem.aporte_mensal is None


def test_reserva_meses_cobertos_e_alvo():
    assert m.alvo_da_reserva(Decimal("1500"), 6) == Decimal("9000.00")
    assert m.alvo_da_reserva(Decimal("1500"), 6, Decimal("5000")) == Decimal("5000.00")
    r = m.ProgressoMeta(1, "Reserva", m.TIPO_RESERVA, Decimal("9000"), Decimal("3000"),
                        hoje=HOJE, custo_essencial=Decimal("1500"))
    assert r.meses_cobertos == pytest.approx(2.0)


# ---------- banco ----------
@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def test_fluxo_de_meta_no_banco(session, congelar_hoje):
    congelar_hoje(HOJE)
    session.add_all([
        Produto(titulo="Salário", preco=5000, tipo="Receita", pago=True, data_vencimento=date(2026, 12, 1)),
        Produto(titulo="Aluguel", preco=1500, tipo="Despesa", sub_categoria="Essencial", pago=True,
                data_vencimento=date(2026, 11, 5)),
    ])
    session.commit()

    viagem = m.salvar_meta(session, "Viagem", valor_alvo=Decimal("6000"), prazo=date(2027, 6, 3))
    reserva = m.salvar_meta(session, "Reserva de emergência", tipo=m.TIPO_RESERVA)

    m.movimentar(session, viagem.id, Decimal("1000"), HOJE)
    m.movimentar(session, reserva.id, Decimal("3000"), HOJE)
    m.movimentar(session, viagem.id, Decimal("200"), HOJE, resgate=True)

    # Guardar sai do saldo; resgatar volta. 5000 - 1500 - 1000 - 3000 + 200
    assert f.saldo_em_caixa(session, HOJE) == Decimal("-300.00")

    r, v = m.listar_metas(session, HOJE)  # reserva primeiro
    assert r.tipo == m.TIPO_RESERVA and r.alvo == Decimal("9000.00") and r.guardado == Decimal("3000.00")
    assert r.meses_cobertos == pytest.approx(2.0)
    assert v.guardado == Decimal("800.00") and v.aporte_mensal == Decimal("742.86")

    # Aporte conta como "Guardei" no Planejamento.
    o = pl.orcamento_do_mes(session, 2026, 12)
    assert o.guardado == Decimal("4000.00")


def test_validacoes_de_meta(session):
    with pytest.raises(ValueError):
        m.salvar_meta(session, " ", valor_alvo=Decimal("1"))
    with pytest.raises(ValueError):
        m.salvar_meta(session, "Carro")  # objetivo sem valor
    m.salvar_meta(session, "Reserva", tipo=m.TIPO_RESERVA)
    with pytest.raises(ValueError):
        m.salvar_meta(session, "Outra reserva", tipo=m.TIPO_RESERVA)
    with pytest.raises(ValueError):
        m.salvar_meta(session, "R", tipo=m.TIPO_RESERVA, meses_reserva=30)


def test_nao_resgata_mais_que_o_guardado(session):
    meta = m.salvar_meta(session, "Carro", valor_alvo=Decimal("100"))
    m.movimentar(session, meta.id, Decimal("50"), HOJE)
    with pytest.raises(ValueError):
        m.movimentar(session, meta.id, Decimal("60"), HOJE, resgate=True)
    with pytest.raises(ValueError):
        m.movimentar(session, meta.id, Decimal("0"), HOJE)


def test_arquivar_meta(session):
    meta = m.salvar_meta(session, "Carro", valor_alvo=Decimal("100"))
    m.arquivar_meta(session, meta.id)
    assert m.listar_metas(session, HOJE) == []
