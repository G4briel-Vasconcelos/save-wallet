from datetime import date

import pytest

from core import mes


@pytest.mark.parametrize("ano,m,esperado", [
    (2026, 11, (2026, 10)),
    (2026, 1, (2025, 12)),
])
def test_mes_anterior(ano, m, esperado):
    assert mes.mes_anterior(ano, m) == esperado


@pytest.mark.parametrize("ano,m,esperado", [
    (2026, 11, (2026, 12)),
    (2026, 12, (2027, 1)),
])
def test_mes_seguinte(ano, m, esperado):
    assert mes.mes_seguinte(ano, m) == esperado


def test_ida_e_volta_atravessando_o_ano():
    ano, m = 2026, 12
    for _ in range(14):
        ano, m = mes.mes_seguinte(ano, m)
    for _ in range(14):
        ano, m = mes.mes_anterior(ano, m)
    assert (ano, m) == (2026, 12)


def test_rotulo_e_mes_atual():
    assert mes.rotulo_mes(2026, 3) == "Março 2026"
    assert mes.rotulo_mes(2026, 12) == "Dezembro 2026"
    assert mes.mes_atual(date(2026, 11, 29)) == (2026, 11)
