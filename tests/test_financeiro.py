"""
Testes das regras financeiras (core/financeiro.py).

Rodar, na raiz do projeto:
    pip install pytest
    pytest
"""

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import financeiro as f  # noqa: E402
from core.utils import converter_valor, formatar_moeda  # noqa: E402

HOJE = date(2026, 11, 28)
PASSADO = date(2026, 5, 10)
FUTURO = date(2027, 1, 5)


def test_saldo_conta_receita_recebida_e_despesa_paga():
    linhas = [
        ("Receita", 1650.00, False, PASSADO),
        ("Despesa", -170.00, True, PASSADO),   # paga: sai do saldo
        ("Despesa", -100.00, False, PASSADO),  # pendente: não sai
    ]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("1480.00")


def test_receita_futura_nao_entra_no_saldo():
    assert f.calcular_saldo_em_caixa([("Receita", 900, False, FUTURO)], HOJE) == Decimal("0.00")


def test_precisao_decimal_evita_erro_de_float():
    linhas = [("Despesa", -0.1, True, PASSADO), ("Despesa", -0.2, True, PASSADO)]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("-0.30")


def test_valores_ausentes_nao_quebram():
    linhas = [
        ("Despesa", None, None, PASSADO),
        ("Receita", 100, False, None),  # sem data: não conta
        ("Receita", 50, False, PASSADO),
    ]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("50.00")


def test_a_pagar_soma_so_despesas_nao_pagas():
    linhas = [
        ("Despesa", -300, True, PASSADO),
        ("Despesa", -200, False, PASSADO),
        ("Despesa", -50.5, None, PASSADO),
        ("Receita", 1000, False, PASSADO),
    ]
    assert f.calcular_a_pagar(linhas) == Decimal("250.50")


def test_resumo_previsto_e_realizado():
    linhas = [
        ("Receita", 1000, False, date(2026, 11, 5)),
        ("Despesa", -300, True, PASSADO),
        ("Despesa", -200, False, PASSADO),
    ]
    r = f.calcular_resumo(linhas, HOJE)
    assert r.resultado_previsto == Decimal("500.00")
    assert r.resultado_realizado == Decimal("700.00")
    assert r.despesas_pendentes == Decimal("200.00")


def test_soma_dos_resultados_realizados_dos_meses_e_o_saldo_em_caixa():
    linhas = [
        ("Receita", 2000, False, date(2026, 4, 5)),
        ("Despesa", -300, True, date(2026, 4, 10)),
        ("Receita", 2000, False, date(2026, 5, 5)),
        ("Despesa", -450.75, True, date(2026, 5, 20)),
        ("Despesa", -99, False, date(2026, 5, 22)),
    ]
    total = Decimal("0.00")
    for ano, mes in [(2026, 4), (2026, 5)]:
        inicio, fim = f.intervalo_do_mes(ano, mes)
        do_mes = [l for l in linhas if inicio <= l[3] < fim]
        total += f.calcular_resumo(do_mes, HOJE).resultado_realizado
    assert total == f.calcular_saldo_em_caixa(linhas, HOJE)


def test_intervalo_do_mes_em_dezembro():
    assert f.intervalo_do_mes(2026, 12) == (date(2026, 12, 1), date(2027, 1, 1))


@pytest.mark.parametrize(
    "texto, esperado",
    [("35", 35.0), ("35,50", 35.5), ("35.50", 35.5), ("1.234,56", 1234.56), ("R$ 10,00", 10.0), ("10,999", 11.0)],
)
def test_converter_valor_aceita_formatos_comuns(texto, esperado):
    assert converter_valor(texto) == esperado


@pytest.mark.parametrize("texto", ["", "abc", None, "nan", "inf", "-inf", "1,2,3"])
def test_converter_valor_recusa_entradas_invalidas(texto):
    with pytest.raises(ValueError):
        converter_valor(texto)


def test_formatar_moeda_com_decimal():
    assert formatar_moeda(Decimal("-1234.5")) == "-R$ 1.234,50"
    assert formatar_moeda(None) == "R$ 0,00"
