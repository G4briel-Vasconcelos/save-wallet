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


# ----------------------------------------------------------------------
# Alertas de vencimento e agrupamento por dia
# ----------------------------------------------------------------------

from datetime import timedelta  # noqa: E402


def lanc(tipo="Despesa", valor="100.00", dias=0, pago=False, titulo="Conta", id=1):
    """Cria um lançamento com vencimento `dias` depois de HOJE."""
    return f.Lancamento(
        tipo=tipo,
        valor=Decimal(valor),
        data_vencimento=HOJE + timedelta(days=dias),
        pago=pago,
        titulo=titulo,
        id=id,
    )


def test_alertas_separa_vencidas_hoje_e_em_breve():
    lancamentos = [
        lanc(dias=-3, id=1, titulo="Luz", valor="120.50"),       # vencida
        lanc(dias=-1, id=2, titulo="Água", valor="80.00"),       # vencida
        lanc(dias=0, id=3, titulo="Internet", valor="99.90"),    # vence hoje
        lanc(dias=2, id=4, titulo="Streaming", valor="39.90"),   # em breve
        lanc(dias=5, id=5, titulo="Seguro", valor="200.00"),     # em breve (limite)
        lanc(dias=6, id=6, titulo="Aluguel", valor="900.00"),    # fora da janela
    ]
    alertas = f.classificar_alertas_vencimento(lancamentos, HOJE, dias_antecedencia=5)

    assert [i.titulo for i in alertas.vencidas.itens] == ["Luz", "Água"]  # mais antiga primeiro
    assert alertas.vencidas.total == Decimal("200.50")
    assert [i.titulo for i in alertas.vencem_hoje.itens] == ["Internet"]
    assert [i.titulo for i in alertas.vencem_em_breve.itens] == ["Streaming", "Seguro"]
    assert alertas.vencem_em_breve.total == Decimal("239.90")
    assert alertas.quantidade_total == 5
    assert alertas.total == Decimal("540.30")
    assert alertas.tem_alertas


def test_alertas_ignoram_receitas_pagas_e_sem_data():
    sem_data = f.Lancamento(tipo="Despesa", valor=Decimal("10"), data_vencimento=None)
    lancamentos = [
        lanc(tipo="Receita", dias=-2),  # receita nunca gera alerta
        lanc(dias=-2, pago=True),       # já paga
        sem_data,
    ]
    alertas = f.classificar_alertas_vencimento(lancamentos, HOJE)
    assert not alertas.tem_alertas
    assert alertas.total == Decimal("0.00")


def test_alertas_com_antecedencia_zero_nao_tem_em_breve():
    lancamentos = [lanc(dias=0, id=1), lanc(dias=1, id=2)]
    alertas = f.classificar_alertas_vencimento(lancamentos, HOJE, dias_antecedencia=0)
    assert alertas.vencem_hoje.quantidade == 1
    assert alertas.vencem_em_breve.quantidade == 0


def test_alertas_recusam_antecedencia_negativa():
    with pytest.raises(ValueError):
        f.classificar_alertas_vencimento([], HOJE, dias_antecedencia=-1)


def test_alertas_atravessam_virada_de_mes_e_ano():
    hoje = date(2026, 12, 29)
    em_breve = f.Lancamento(tipo="Despesa", valor=Decimal("50"), data_vencimento=date(2027, 1, 3), id=1)
    longe = f.Lancamento(tipo="Despesa", valor=Decimal("50"), data_vencimento=date(2027, 1, 4), id=2)
    alertas = f.classificar_alertas_vencimento([em_breve, longe], hoje, dias_antecedencia=5)
    assert alertas.vencem_em_breve.quantidade == 1  # 3/jan é hoje + 5; 4/jan já passa


def test_agrupar_por_dia_soma_em_decimal_e_ordena_itens():
    lancamentos = [
        lanc(tipo="Receita", valor="1500.00", dias=0, id=1, titulo="Salário"),
        lanc(valor="0.10", dias=0, id=2, titulo="B pago", pago=True),
        lanc(valor="0.20", dias=0, id=3, titulo="A pendente"),
        lanc(valor="0.20", dias=0, id=4, titulo="C pendente"),
        lanc(valor="30.00", dias=3, id=5, titulo="Outro dia"),
    ]
    dias = f.agrupar_lancamentos_por_dia(lancamentos)

    assert list(dias) == [HOJE, HOJE + timedelta(days=3)]  # só dias com lançamento, em ordem

    dia = dias[HOJE]
    assert dia.despesas_pendentes == Decimal("0.40")
    assert dia.despesas_pagas == Decimal("0.10")
    assert dia.receitas == Decimal("1500.00")
    assert [i.titulo for i in dia.itens] == ["A pendente", "C pendente", "B pago", "Salário"]
    assert dia.tem_despesa_pendente and dia.tem_despesa_paga and dia.tem_receita


def test_agrupar_ignora_lancamentos_sem_data_e_dia_vazio_tem_resumo_zerado():
    sem_data = f.Lancamento(tipo="Despesa", valor=Decimal("10"), data_vencimento=None)
    assert f.agrupar_lancamentos_por_dia([sem_data]) == {}

    vazio = f.resumo_do_dia({}, HOJE)
    assert vazio.itens == () and vazio.despesas_pendentes == Decimal("0.00")
    assert not vazio.tem_despesa_pendente


def test_situacao_de_pagamento():
    assert f.situacao_de_pagamento(lanc(tipo="Receita"), HOJE) == f.SITUACAO_RECEITA
    assert f.situacao_de_pagamento(lanc(dias=-9, pago=True), HOJE) == f.SITUACAO_PAGA
    assert f.situacao_de_pagamento(lanc(dias=-1), HOJE) == f.SITUACAO_VENCIDA
    assert f.situacao_de_pagamento(lanc(dias=0), HOJE) == f.SITUACAO_VENCE_HOJE
    assert f.situacao_de_pagamento(lanc(dias=4), HOJE) == f.SITUACAO_PENDENTE
