"""Testes de core/planejamento.py e dos serviços de lote/renovação."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import planejamento as pl
from core import servicos
from core.database import Base
from core.models import Produto

HOJE = date(2026, 12, 3)
E, NE, INV = pl.ESSENCIAL, pl.NAO_ESSENCIAL, pl.INVESTIMENTOS


# ---------- orçamento ----------
def test_orcamento_50_30_20():
    o = pl.calcular_orcamento(Decimal("4000"), {E: 1500, NE: 1300, INV: 400})
    linhas = {l.prioridade: l for l in o.linhas}

    assert linhas[E].limite == Decimal("2000.00") and linhas[E].situacao == "ok"
    assert linhas[E].restante == Decimal("500.00")
    assert linhas[NE].limite == Decimal("1200.00") and linhas[NE].situacao == "estourou"
    assert linhas[NE].excesso == Decimal("100.00")
    assert linhas[INV].limite == Decimal("800.00") and linhas[INV].situacao == "falta"
    assert linhas[INV].restante == Decimal("400.00")
    assert o.taxa_poupanca == pytest.approx(0.10)
    assert o.consumo == Decimal("2800.00") and o.guardado == Decimal("400.00")


def test_orcamento_atencao_a_partir_de_80_por_cento():
    o = pl.calcular_orcamento(Decimal("1000"), {E: 400})
    assert o.linhas[0].situacao == "atencao"  # 400 de 500


def test_meta_de_investimento_batida():
    o = pl.calcular_orcamento(Decimal("1000"), {INV: 250})
    assert o.linhas[2].situacao == "ok" and o.linhas[2].excesso == Decimal("50.00")


def test_orcamento_sem_renda_nao_divide_por_zero():
    o = pl.calcular_orcamento(Decimal("0"), {E: 100})
    assert o.taxa_poupanca == 0.0 and o.linhas[0].fracao == 1.0
    assert o.linhas[0].situacao == "estourou"


def test_gasto_sem_prioridade_entra_no_consumo():
    o = pl.calcular_orcamento(Decimal("1000"), {"Sem prioridade": 70, E: 30})
    assert o.sem_prioridade == Decimal("70.00") and o.consumo == Decimal("100.00")


def test_percentuais_personalizados():
    o = pl.calcular_orcamento(Decimal("1000"), {}, {E: 60, NE: 20, INV: 20})
    assert [l.limite for l in o.linhas] == [Decimal("600.00"), Decimal("200.00"), Decimal("200.00")]


@pytest.mark.parametrize("p", [
    {E: 60, NE: 30, INV: 20},   # 110%
    {E: -1, NE: 30, INV: 20},
    {E: "x", NE: 30, INV: 20},
    {E: 101, NE: 0, INV: 0},
])
def test_percentuais_invalidos(p):
    with pytest.raises(ValueError):
        pl.validar_percentuais(p)


# ---------- compromissos ----------
def test_compromissos_por_mes():
    linhas = [
        (date(2026, 12, 10), -100, False, True, None),   # fixo
        (date(2026, 12, 15), -50, False, False, 3),      # parcela
        (date(2027, 1, 15), -50, False, False, 3),
        (date(2027, 1, 10), -100, True, True, None),     # já paga: não conta
        (date(2028, 1, 10), -100, False, True, None),    # fora da janela
        (None, -10, False, True, None),
    ]
    c = pl.calcular_compromissos(linhas, HOJE, meses=3)
    assert [(x.ano, x.mes) for x in c] == [(2026, 12), (2027, 1), (2027, 2)]
    assert [(x.parcelas, x.fixos) for x in c] == [
        (Decimal("50.00"), Decimal("100.00")), (Decimal("50.00"), Decimal("0.00")), (0, 0)
    ]
    assert c[0].total == Decimal("150.00")


# ---------- fixos acabando ----------
def test_series_acabando():
    linhas = [
        ("a", "Aluguel", "Despesa", -1200, date(2026, 12, 10)),
        ("a", "Aluguel", "Despesa", -1200, date(2027, 1, 10)),    # acaba em 38 dias
        ("b", "Internet", "Despesa", -100, date(2027, 6, 10)),    # longe
        ("c", "Academia", "Despesa", -90, date(2026, 10, 10)),    # já acabou
    ]
    r = pl.series_acabando(linhas, HOJE)
    assert [(s.titulo, s.ultima_data) for s in r] == [("Aluguel", date(2027, 1, 10))]
    assert r[0].valor == Decimal("1200.00")


# ---------- divisão do valor total ----------
@pytest.mark.parametrize("total,partes,esperado", [
    ("100", 3, ["33.34", "33.33", "33.33"]),
    ("90", 3, ["30.00", "30.00", "30.00"]),
    ("0.05", 2, ["0.03", "0.02"]),
])
def test_dividir_valor(total, partes, esperado):
    r = servicos.dividir_valor(Decimal(total), partes)
    assert r == [Decimal(x) for x in esperado] and sum(r) == Decimal(total)


def test_parcelas_com_valor_total():
    itens = servicos.gerar_lancamentos(
        "TV", Decimal("1000"), date(2026, 1, 10), "Despesa", "Casa", "Essencial",
        parcelas=3, valor_e_total=True, hoje=HOJE,
    )
    assert [i["preco"] for i in itens] == [Decimal("-333.34"), Decimal("-333.33"), Decimal("-333.33")]


# ---------- banco: lote, renovação, orçamento ----------
@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def test_marcar_pagos_em_lote(session):
    for d in (1, 2, 3):
        session.add(Produto(titulo=f"c{d}", preco=10, tipo="Despesa", data_vencimento=date(2026, 11, d)))
    session.commit()
    ids = [p.id for p in session.query(Produto).order_by(Produto.id)][:2]

    assert servicos.marcar_pagos(session, ids) == 2
    assert [p.pago for p in session.query(Produto).order_by(Produto.id)] == [True, True, False]
    assert all(p.data_pagamento for p in session.query(Produto).filter(Produto.pago.is_(True)))
    assert servicos.marcar_pagos(session, []) == 0


def test_renovar_fixo_mantem_o_dia(session):
    for dados in servicos.gerar_lancamentos("Aluguel", Decimal("1200"), date(2026, 1, 31), "Despesa",
                                            "Casa", "Essencial", fixo=True, hoje=HOJE):
        session.add(Produto(**dados))
    session.commit()
    serie = session.query(Produto).first().serie_id

    assert servicos.renovar_serie(session, serie, meses=3) == 3
    datas = [p.data_vencimento for p in session.query(Produto).order_by(Produto.data_vencimento)]
    assert datas[-4:] == [date(2026, 12, 31), date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]
    assert session.query(Produto).filter(Produto.serie_id == serie).count() == 15
    assert servicos.renovar_serie(session, "nao-existe") == 0


def test_renovar_nao_mexe_em_parcelas(session):
    for dados in servicos.gerar_lancamentos("TV", Decimal("100"), date(2026, 1, 10), "Despesa",
                                            "Casa", "Essencial", parcelas=2, hoje=HOJE):
        session.add(Produto(**dados))
    session.commit()
    assert servicos.renovar_serie(session, session.query(Produto).first().serie_id) == 0


def test_orcamento_e_percentuais_no_banco(session):
    session.add_all([
        Produto(titulo="sal", preco=3000, tipo="Receita", data_vencimento=date(2026, 12, 1)),
        Produto(titulo="ap", preco=1000, tipo="Despesa", sub_categoria=E, data_vencimento=date(2026, 12, 5)),
        Produto(titulo="inv", preco=300, tipo="Despesa", sub_categoria=INV, data_vencimento=date(2026, 12, 6)),
        Produto(titulo="nov", preco=999, tipo="Despesa", sub_categoria=E, data_vencimento=date(2026, 11, 6)),
    ])
    session.commit()

    assert pl.ler_percentuais(session) == pl.PERCENTUAIS_PADRAO
    pl.gravar_percentuais(session, {E: 60, NE: 20, INV: 20})
    o = pl.orcamento_do_mes(session, 2026, 12)
    assert o.renda == Decimal("3000.00")
    assert [(l.limite, l.usado) for l in o.linhas] == [
        (Decimal("1800.00"), Decimal("1000.00")), (Decimal("600.00"), 0), (Decimal("600.00"), Decimal("300.00"))
    ]
    assert o.taxa_poupanca == pytest.approx(0.10)


def test_compromissos_e_fixos_acabando_no_banco(session):
    for dados in servicos.gerar_lancamentos("Net", Decimal("100"), date(2026, 1, 10), "Despesa",
                                            "Casa", "Essencial", fixo=True, hoje=HOJE):
        session.add(Produto(**dados))
    session.commit()
    c = pl.compromissos_futuros(session, HOJE, meses=2)
    assert [x.fixos for x in c] == [Decimal("100.00"), 0]  # a série termina em dez/2026
    assert [s.titulo for s in pl.fixos_acabando(session, HOJE)] == ["Net"]
