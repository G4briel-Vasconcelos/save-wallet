import pytest
from core import rotas


@pytest.mark.parametrize("rota,esperado", [
    ("/detalhes/12", (12, None)),
    ("/detalhes/12/calendario", (12, "calendario")),
    ("/detalhes/12/inexistente", (12, None)),
    ("/detalhes/abc", (None, None)),
    ("/detalhes/", (None, None)),
    ("/detalhesX/12", (None, None)),
    ("/outra/12", (None, None)),
])
def test_interpretar_rota(rota, esperado):
    assert rotas.interpretar_rota_de_registro(rota, "/detalhes") == esperado


def test_ida_e_volta():
    assert rotas.sufixo_origem("calendario") == "/calendario"
    assert rotas.sufixo_origem(None) == ""
    assert rotas.destino_de_volta("calendario") == "/calendario"
    assert rotas.destino_de_volta(None) == "/gastos"


@pytest.mark.parametrize("rota,esperado", [
    ("/detalhes/12/calendario", "calendario"),
    ("/detalhes/12/calendario/", "calendario"),
    ("/detalhes/12", None),
])
def test_origem_da_rota(rota, esperado):
    assert rotas.origem_da_rota(rota) == esperado


@pytest.mark.parametrize("rota,esperado", [
    ("/editar/12/calendario", "/detalhes/12/calendario"),
    ("/editar/12", "/detalhes/12"),
    ("/detalhes/12/calendario", "/calendario"),
    ("/detalhes/12", "/gastos"),
    ("/gastos", "/"),
    ("/calendario", "/"),
    ("/", "/"),
    ("/editar/abc", "/"),
    ("/fatura/2/2027-01-10", "/cartoes"),
])
def test_rota_de_volta(rota, esperado):
    assert rotas.rota_de_volta(rota) == esperado
