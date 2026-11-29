"""Testes dos auxiliares de datas (core/calendario.py) e de rotas (core/rotas.py)."""

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import calendario as c  # noqa: E402
from core import rotas as r  # noqa: E402


@pytest.mark.parametrize(
    "ano, mes, ultimo_dia",
    [(2026, 2, 28), (2028, 2, 29), (2026, 4, 30), (2026, 12, 31)],
)
def test_grade_cobre_todos_os_dias_do_mes_uma_vez(ano, mes, ultimo_dia):
    semanas = c.semanas_do_mes(ano, mes)
    dias = [d for semana in semanas for d in semana if d is not None]

    assert all(len(semana) == 7 for semana in semanas)
    assert dias == [date(ano, mes, n) for n in range(1, ultimo_dia + 1)]


def test_grade_comeca_na_segunda_e_posiciona_os_dias_certos():
    # 1º de novembro de 2026 é domingo: a primeira semana tem 6 vazios e o dia 1 no fim.
    primeira = c.semanas_do_mes(2026, 11)[0]
    assert primeira[:6] == [None] * 6
    assert primeira[6] == date(2026, 11, 1)

    # 29/11/2026 é domingo e fecha uma semana.
    assert any(semana[6] == date(2026, 11, 29) for semana in c.semanas_do_mes(2026, 11))


def test_navegacao_entre_meses_atravessa_o_ano():
    assert c.mes_anterior(2026, 1) == (2025, 12)
    assert c.mes_anterior(2026, 5) == (2026, 4)
    assert c.proximo_mes(2026, 12) == (2027, 1)
    assert c.proximo_mes(2026, 5) == (2026, 6)


def test_ajustar_dia_respeita_o_tamanho_do_mes():
    assert c.ajustar_dia(2026, 2, 31) == date(2026, 2, 28)
    assert c.ajustar_dia(2028, 2, 31) == date(2028, 2, 29)
    assert c.ajustar_dia(2026, 4, 31) == date(2026, 4, 30)
    assert c.ajustar_dia(2026, 5, 15) == date(2026, 5, 15)


def test_limites_de_ano_e_nome_do_dia():
    assert c.ano_valido(2026)
    assert not c.ano_valido(1999) and not c.ano_valido(2101)
    assert c.nome_do_dia(date(2026, 11, 29)) == "Domingo, 29/11/2026"


def test_rotas_com_origem():
    assert r.interpretar_rota_de_registro("/detalhes/12", "/detalhes") == (12, None)
    assert r.interpretar_rota_de_registro("/detalhes/12/calendario", "/detalhes") == (12, "calendario")
    assert r.interpretar_rota_de_registro("/editar/7/calendario", "/editar") == (7, "calendario")
    assert r.interpretar_rota_de_registro("/detalhes/12/lixo", "/detalhes") == (12, None)
    assert r.interpretar_rota_de_registro("/detalhes/abc", "/detalhes") == (None, None)
    assert r.interpretar_rota_de_registro("/gastos", "/detalhes") == (None, None)


def test_destino_de_volta_e_sufixo():
    assert r.destino_de_volta("calendario") == "/calendario"
    assert r.destino_de_volta(None) == "/gastos"
    assert r.destino_de_volta("qualquer") == "/gastos"
    assert r.sufixo_origem("calendario") == "/calendario"
    assert r.sufixo_origem(None) == ""
    assert r.origem_da_rota("/detalhes/3/calendario") == "calendario"
    assert r.origem_da_rota("/detalhes/3") is None
