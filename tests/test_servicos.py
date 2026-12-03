"""Testes de core/servicos.py: leitura do valor digitado e geração de parcelas."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from core import servicos as s
from core.mes import adicionar_meses
from core.utils import TIPO_DESPESA, TIPO_RECEITA


# ---------- valor digitado ----------
@pytest.mark.parametrize("texto,esperado", [
    ("1.500", "1500.00"),        # antes virava R$ 1,50
    ("1.234", "1234.00"),
    ("3,200.00", "3200.00"),     # antes virava R$ 3,20
    ("1.234,56", "1234.56"),
    ("35,50", "35.50"),
    ("35.50", "35.50"),
    ("R$ 35,50", "35.50"),
    ("0,99", "0.99"),
])
def test_ler_valor_positivo(texto, esperado):
    assert s.ler_valor_positivo(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["", None, "abc", "nan", "inf", "0", "0,00", "-10", "1,2,3"])
def test_ler_valor_positivo_rejeita(texto):
    with pytest.raises(s.ErroDeValidacao):
        s.ler_valor_positivo(texto)


@pytest.mark.parametrize("texto,esperado", [("", 1), (None, 1), ("1", 1), (" 12 ", 12), ("120", 120)])
def test_ler_quantidade_parcelas(texto, esperado):
    assert s.ler_quantidade_parcelas(texto) == esperado


@pytest.mark.parametrize("texto", ["0", "121", "-1", "dois", "1.5"])
def test_ler_quantidade_parcelas_rejeita(texto):
    with pytest.raises(s.ErroDeValidacao):
        s.ler_quantidade_parcelas(texto)


# ---------- datas ----------
@pytest.mark.parametrize("inicio,meses,esperado", [
    (date(2026, 1, 31), 1, date(2026, 2, 28)),
    (date(2028, 1, 31), 1, date(2028, 2, 29)),
    (date(2026, 1, 31), 3, date(2026, 4, 30)),
    (date(2026, 11, 15), 2, date(2027, 1, 15)),
    (date(2026, 5, 10), 0, date(2026, 5, 10)),
    (date(2026, 12, 31), 12, date(2027, 12, 31)),
])
def test_adicionar_meses(inicio, meses, esperado):
    assert adicionar_meses(inicio, meses) == esperado


# ---------- geração de lançamentos ----------
def _gerar(**kw):
    base = dict(
        nome="TV", valor=Decimal("150.00"), data_base=date(2026, 1, 31),
        tipo=TIPO_DESPESA, categoria="Casa", sub_categoria="Não Essencial",
        hoje=date(2026, 1, 15),
    )
    base.update(kw)
    return s.gerar_lancamentos(**base)


def test_despesa_simples():
    [l] = _gerar()
    assert l == {
        "titulo": "TV", "preco": Decimal("-150.00"), "data_vencimento": date(2026, 1, 31),
        "categoria": "Casa", "sub_categoria": "Não Essencial",
        "tipo": TIPO_DESPESA, "pago": False,
        "serie_id": None, "parcela_numero": None, "parcela_total": None,
        "recorrente": False, "cartao_id": None, "data_compra": None, "meta_id": None,
    }


def test_parcelas_numeradas_e_no_fim_do_mes():
    itens = _gerar(parcelas=3)
    assert [i["titulo"] for i in itens] == ["TV (1/3)", "TV (2/3)", "TV (3/3)"]
    assert [i["data_vencimento"] for i in itens] == [
        date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)
    ]
    assert all(i["preco"] == -150.0 for i in itens)


def test_so_a_primeira_parcela_nasce_paga():
    itens = _gerar(parcelas=3, ja_pago=True)
    assert [i["pago"] for i in itens] == [True, False, False]


def test_gasto_fixo_repete_12_meses_sem_numerar():
    itens = _gerar(fixo=True, parcelas=5)  # fixo ignora parcelas
    assert len(itens) == s.MESES_FIXO
    assert {i["titulo"] for i in itens} == {"TV"}


def test_receita_futura_sem_prioridade_fica_a_confirmar():
    [l] = _gerar(tipo=TIPO_RECEITA, categoria="Salário", parcelas=4, ja_pago=True)
    assert l["preco"] == 150
    assert l["sub_categoria"] is None
    assert l["pago"] is False  # 31/01 é depois de "hoje" (15/01)


def test_receita_com_data_ate_hoje_nasce_recebida():
    [l] = _gerar(tipo=TIPO_RECEITA, data_base=date(2026, 1, 15))
    assert l["pago"] is True


def test_receita_fixa_so_os_meses_passados_nascem_recebidos():
    itens = _gerar(tipo=TIPO_RECEITA, fixo=True, data_base=date(2025, 12, 5))
    assert [i["pago"] for i in itens[:3]] == [True, True, False]


def test_parcelas_compartilham_serie_e_numeracao():
    itens = _gerar(parcelas=3)
    assert len({i["serie_id"] for i in itens}) == 1 and itens[0]["serie_id"]
    assert [(i["parcela_numero"], i["parcela_total"]) for i in itens] == [(1, 3), (2, 3), (3, 3)]
    assert not any(i["recorrente"] for i in itens)


def test_fixo_e_recorrente_sem_numeracao():
    itens = _gerar(fixo=True)
    assert all(i["recorrente"] and i["parcela_numero"] is None for i in itens)
    assert len({i["serie_id"] for i in itens}) == 1


def test_cada_cadastro_ganha_uma_serie_nova():
    assert _gerar(parcelas=2)[0]["serie_id"] != _gerar(parcelas=2)[0]["serie_id"]


def test_receita_fixa():
    itens = _gerar(tipo=TIPO_RECEITA, fixo=True)
    assert len(itens) == s.MESES_FIXO
    assert all(i["preco"] > 0 for i in itens)


def test_aceita_datetime_do_datepicker():
    [l] = _gerar(data_base=datetime(2026, 3, 5, 14, 30))
    assert l["data_vencimento"] == date(2026, 3, 5)


@pytest.mark.parametrize("kw", [
    {"nome": "  "},
    {"data_base": None},
    {"valor": Decimal("0")},
    {"tipo": "Outro"},
    {"parcelas": 0},
    {"parcelas": s.MAX_PARCELAS + 1},
])
def test_gerar_rejeita(kw):
    with pytest.raises(s.ErroDeValidacao):
        _gerar(**kw)


# ---------- exclusão de séries ----------
class _Item:
    def __init__(self, id_, venc, serie="s1"):
        self.id, self.data_vencimento, self.serie_id = id_, venc, serie


SERIE = [_Item(1, date(2026, 1, 10)), _Item(2, date(2026, 2, 10)), _Item(3, date(2026, 3, 10))]


@pytest.mark.parametrize("escopo,esperado", [
    (s.ESCOPO_SO_ESTE, [2]),
    (s.ESCOPO_ESTE_E_PROXIMOS, [2, 3]),
    (s.ESCOPO_SERIE, [1, 2, 3]),
])
def test_ids_para_excluir(escopo, esperado):
    assert s.ids_para_excluir(SERIE[1], SERIE, escopo) == esperado


def test_sem_serie_so_apaga_ele_mesmo():
    avulso = _Item(9, date(2026, 1, 1), serie=None)
    assert s.ids_para_excluir(avulso, [avulso], s.ESCOPO_SERIE) == [9]


def test_escopo_invalido():
    with pytest.raises(ValueError):
        s.ids_para_excluir(SERIE[0], SERIE, "tudo")
