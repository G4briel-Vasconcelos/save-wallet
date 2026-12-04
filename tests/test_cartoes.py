"""Regras de fatura do cartão de crédito (core/cartoes.py)."""

from datetime import date
from decimal import Decimal

import pytest

from core import cartoes as c
from core.financeiro import Lancamento


# Cartão típico: fecha dia 3, vence dia 10.
@pytest.mark.parametrize("compra,esperado", [
    (date(2026, 12, 1), date(2026, 12, 10)),   # antes do fechamento: fatura deste mês
    (date(2026, 12, 2), date(2026, 12, 10)),
    (date(2026, 12, 3), date(2027, 1, 10)),    # no fechamento: próxima fatura
    (date(2026, 12, 20), date(2027, 1, 10)),
    (date(2026, 12, 31), date(2027, 1, 10)),
])
def test_vencimento_fecha_3_vence_10(compra, esperado):
    assert c.vencimento_da_parcela(compra, 3, 10) == esperado


# Fecha dia 25, vence dia 5 do mês seguinte.
@pytest.mark.parametrize("compra,esperado", [
    (date(2026, 12, 24), date(2027, 1, 5)),
    (date(2026, 12, 25), date(2027, 2, 5)),
    (date(2026, 1, 10), date(2026, 2, 5)),
])
def test_vencimento_no_mes_seguinte(compra, esperado):
    assert c.vencimento_da_parcela(compra, 25, 5) == esperado


def test_parcelas_caem_em_faturas_seguidas():
    vencs = [c.vencimento_da_parcela(date(2026, 12, 20), 3, 10, i) for i in range(4)]
    assert vencs == [date(2027, 1, 10), date(2027, 2, 10), date(2027, 3, 10), date(2027, 4, 10)]


def test_dia_31_vira_ultimo_dia_do_mes():
    # Fecha dia 30, vence dia 31: em fevereiro fecha 28 e vence 28 (mesmo dia ajustado).
    assert c.fechamento_da_compra(date(2027, 2, 10), 30) == date(2027, 2, 28)
    assert c.vencimento_da_parcela(date(2027, 1, 31), 30, 31, 0) == date(2027, 2, 28)


@pytest.mark.parametrize("fecha,vence", [(0, 10), (32, 10), (3, 3), ("3", 10)])
def test_dias_invalidos(fecha, vence):
    with pytest.raises(ValueError):
        c.vencimento_da_parcela(date(2026, 1, 1), fecha, vence)


@pytest.mark.parametrize("venc,fecha,vence,esperado", [
    (date(2027, 1, 10), 3, 10, date(2027, 1, 3)),
    (date(2027, 1, 5), 25, 5, date(2026, 12, 25)),
])
def test_fechamento_da_fatura(venc, fecha, vence, esperado):
    assert c.fechamento_da_fatura(venc, fecha, vence) == esperado


def _l(id_, venc, valor, pago=False, compra=None):
    return Lancamento(id=id_, tipo="Despesa", valor=Decimal(valor), data_vencimento=venc,
                      pago=pago, titulo=f"c{id_}", cartao_id=1, data_compra=compra)


def test_montar_faturas_e_situacao():
    itens = [
        _l(1, date(2026, 12, 10), "100", pago=True),
        _l(2, date(2026, 12, 10), "50", pago=True),
        _l(3, date(2027, 1, 10), "30", compra=date(2026, 12, 20)),
        _l(4, date(2027, 1, 10), "20", compra=date(2026, 12, 5)),
    ]
    dez, jan = c.montar_faturas(itens, 3, 10)

    assert dez.total == Decimal("150") and dez.paga
    assert dez.situacao(date(2026, 12, 15)) == c.SITUACAO_PAGA
    assert [i.id for i in jan.itens] == [4, 3]  # ordem pela data da compra
    assert jan.total_pendente == Decimal("50")
    assert jan.fechamento == date(2027, 1, 3)
    assert jan.situacao(date(2026, 12, 20)) == c.SITUACAO_ABERTA
    assert jan.situacao(date(2027, 1, 5)) == c.SITUACAO_FECHADA
    assert jan.situacao(date(2027, 1, 11)) == c.SITUACAO_VENCIDA
    assert c.fatura_atual([dez, jan], date(2026, 12, 20)) is jan
    assert c.fatura_atual([dez, jan], date(2027, 2, 1)) is None


def test_limite_usado_conta_so_o_que_nao_foi_pago():
    itens = [_l(1, date(2026, 12, 10), "100", pago=True), _l(2, date(2027, 1, 10), "30"),
             _l(3, date(2027, 2, 10), "30")]
    assert c.limite_usado(itens) == Decimal("60")


# ======================================================================
# Serviços e banco
# ======================================================================
from types import SimpleNamespace  # noqa: E402

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from core import financeiro as f  # noqa: E402
from core import planejamento as pl  # noqa: E402
from core import servicos  # noqa: E402
from core.database import Base  # noqa: E402
from core.models import Produto  # noqa: E402

NUBANK = SimpleNamespace(id=7, dia_fechamento=3, dia_vencimento=10)
HOJE = date(2026, 12, 3)


def _gerar(**kw):
    base = dict(nome="Fone", valor=Decimal("300"), data_base=date(2026, 12, 20), tipo="Despesa",
                categoria="Lazer", sub_categoria="Não Essencial", cartao=NUBANK, hoje=HOJE)
    base.update(kw)
    return servicos.gerar_lancamentos(**base)


def test_compra_parcelada_no_cartao():
    itens = _gerar(parcelas=3, valor_e_total=True, ja_pago=True)
    assert [i["data_vencimento"] for i in itens] == [date(2027, 1, 10), date(2027, 2, 10), date(2027, 3, 10)]
    assert {i["data_compra"] for i in itens} == {date(2026, 12, 20)}
    assert [i["preco"] for i in itens] == [Decimal("-100.00")] * 3
    assert not any(i["pago"] for i in itens)            # paga com a fatura
    assert {i["cartao_id"] for i in itens} == {7}


def test_assinatura_fixa_no_cartao():
    itens = _gerar(fixo=True, data_base=date(2026, 12, 2))
    assert [i["data_compra"] for i in itens[:2]] == [date(2026, 12, 2), date(2027, 1, 2)]
    assert [i["data_vencimento"] for i in itens[:2]] == [date(2026, 12, 10), date(2027, 1, 10)]


def test_receita_no_cartao_e_recusada():
    with pytest.raises(servicos.ErroDeValidacao):
        _gerar(tipo="Receita")


def test_juntar_compras_em_faturas():
    itens = [
        _l(1, date(2027, 1, 10), "30"), _l(2, date(2027, 1, 10), "20", pago=True),
        Lancamento(id=9, tipo="Despesa", valor=Decimal("5"), data_vencimento=date(2027, 1, 10)),
    ]
    r = c.juntar_compras_em_faturas(itens, {1: "Nubank"})
    fatura = [x for x in r if x.id == 0][0]
    assert fatura.titulo == "Fatura Nubank" and fatura.valor == Decimal("50") and not fatura.pago
    assert [x.id for x in r if x.id] == [9]
    assert c.rota_do_lancamento(fatura) == "/fatura/1/2027-01-10"
    assert c.rota_do_lancamento(itens[2], "/calendario") == "/detalhes/9/calendario"


@pytest.mark.parametrize("rota,esperado", [
    ("/fatura/2/2027-01-10", (2, date(2027, 1, 10))),
    ("/fatura/2", (2, None)),
    ("/fatura/x", (None, None)),
    ("/fatura/2/ontem", (None, None)),
    ("/detalhes/2", (None, None)),
])
def test_interpretar_rota_da_fatura(rota, esperado):
    assert c.interpretar_rota_da_fatura(rota) == esperado


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def _cartao(session, **kw):
    dados = dict(nome="Nubank", dia_fechamento=3, dia_vencimento=10, limite=Decimal("1000"))
    dados.update(kw)
    return c.salvar_cartao(session, **dados)


def _comprar(session, cartao, **kw):
    for d in _gerar(cartao=cartao, **kw):
        session.add(Produto(**d))
    session.commit()


def test_fluxo_completo_do_cartao(session, congelar_hoje):
    congelar_hoje(HOJE)
    nu = _cartao(session)
    session.add(Produto(titulo="Salário", preco=3000, tipo="Receita", pago=True,
                        data_vencimento=date(2026, 12, 1)))
    session.commit()
    _comprar(session, nu, nome="Mercado", valor=Decimal("200"), data_base=date(2026, 12, 1))  # fatura 10/12
    _comprar(session, nu, parcelas=3, valor_e_total=True)                                     # jan, fev, mar

    # Compra no cartão não sai do saldo na hora...
    assert f.saldo_em_caixa(session, HOJE) == Decimal("3000.00")

    # ...mas a fatura vira uma conta só nos alertas.
    alertas = f.alertas_de_vencimento(session, HOJE, dias_antecedencia=10)
    [fat] = alertas.vencem_em_breve.itens
    assert fat.titulo == "Fatura Nubank" and fat.valor == Decimal("200.00")

    faturas = c.faturas_do_cartao(session, nu)
    assert [x.vencimento for x in faturas] == [date(2026, 12, 10), date(2027, 1, 10),
                                               date(2027, 2, 10), date(2027, 3, 10)]
    assert c.limite_usado(c.compras_do_cartao(session, nu.id)) == Decimal("500.00")

    # Pagar a fatura de dezembro: sai do saldo e some dos alertas.
    assert servicos.pagar_fatura(session, nu.id, date(2026, 12, 10)) == 1
    assert f.saldo_em_caixa(session, HOJE) == Decimal("2800.00")
    assert not f.alertas_de_vencimento(session, HOJE, dias_antecedencia=10).tem_alertas

    # Compromissos futuros enxergam as parcelas do cartão.
    comp = pl.compromissos_futuros(session, HOJE, meses=4)
    assert [x.total for x in comp] == [0, Decimal("100.00"), Decimal("100.00"), Decimal("100.00")]

    # Compra à vista no cartão também é compromisso (até a fatura ser paga).
    _comprar(session, nu, nome="Jantar", valor=Decimal("80"), data_base=date(2026, 12, 3))
    comp = pl.compromissos_futuros(session, HOJE, meses=2)
    assert comp[1].cartao == Decimal("80.00") and comp[1].total == Decimal("180.00")


def test_mudar_ciclo_move_compras_pendentes(session):
    nu = _cartao(session)
    _comprar(session, nu, data_base=date(2026, 12, 20))  # fecha 3 -> vence 10/01
    _cartao(session, cartao_id=nu.id, dia_fechamento=25, dia_vencimento=5)
    [p] = session.query(Produto).all()
    assert p.data_vencimento == date(2027, 1, 5)  # comprou antes do dia 25 -> vence 05/01


def test_validacoes_do_cartao(session):
    for kw in ({"nome": " "}, {"dia_fechamento": 0}, {"dia_vencimento": "x"},
               {"dia_fechamento": 10, "dia_vencimento": 10}, {"limite": Decimal("-1")}):
        with pytest.raises(ValueError):
            _cartao(session, **kw)


def test_arquivar_cartao(session):
    nu = _cartao(session)
    c.arquivar_cartao(session, nu.id)
    assert c.listar_cartoes(session) == []
    assert c.nomes_dos_cartoes(session) == {nu.id: "Nubank"}


def test_renovar_assinatura_no_cartao(session):
    nu = _cartao(session)
    _comprar(session, nu, nome="Streaming", valor=Decimal("40"), fixo=True, data_base=date(2026, 1, 31))
    serie = session.query(Produto).first().serie_id
    servicos.renovar_serie(session, serie, meses=2)
    ultimos = session.query(Produto).order_by(Produto.data_compra.desc()).limit(2).all()
    assert [(p.data_compra, p.data_vencimento) for p in ultimos] == [
        (date(2027, 2, 28), date(2027, 3, 10)), (date(2027, 1, 31), date(2027, 2, 10))
    ]
