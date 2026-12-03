import pytest

from core.formatacao import formatar_percentual


@pytest.mark.parametrize("valor,esperado", [
    (45.2, "45%"),
    (10, "10%"),
    (9.96, "10%"),        # arredonda para 10 e vira inteiro, não "10,0%"
    (3.46, "3,5%"),
    (0.5, "0,5%"),
    (0.1, "0,1%"),
    (0.04, "<0,1%"),
    (0, "0%"),
    (-1, "0%"),
    (100, "100%"),
    (99.96, "100%"),
])
def test_formatar_percentual(valor, esperado):
    assert formatar_percentual(valor) == esperado
