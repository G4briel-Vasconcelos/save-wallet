from datetime import date
from decimal import Decimal

import pytest

from core import financeiro as f
from core.utils import TIPO_DESPESA as D, TIPO_RECEITA as R

HOJE = date(2026, 11, 29)


def L(id_, tipo, valor, venc, pago=False, titulo="x"):
    return f.Lancamento(id=id_, tipo=tipo, valor=Decimal(str(valor)),
                        data_vencimento=venc, pago=pago, titulo=titulo)


# ---------- precisão ----------
def test_floats_nao_acumulam_erro():
    linhas = [(D, -0.1, True, HOJE), (D, -0.2, True, HOJE)]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("-0.30")


def test_sinal_do_preco_e_irrelevante():
    assert f.calcular_a_pagar([(D, 50.0, False, HOJE), (D, -50.0, False, HOJE)]) == Decimal("100.00")


# ---------- saldo em caixa ----------
def test_saldo_receita_recebida_menos_despesa_paga():
    linhas = [
        (R, 1000, True, date(2026, 11, 5)),    # receita recebida: conta
        (R, 500, False, date(2026, 12, 5)),    # receita futura: não conta
        (D, -300, True, date(2026, 11, 10)),   # despesa paga: conta
        (D, -200, False, date(2026, 11, 20)),  # despesa pendente: não conta
    ]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("700.00")


def test_receita_atrasada_nao_confirmada_nao_entra_no_saldo():
    """Salário com data passada, mas ainda não marcado como recebido."""
    linhas = [(R, 1000, False, date(2026, 11, 5))]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("0.00")


def test_saldo_historico_respeita_data_de_pagamento():
    # Paga em 15/11 uma conta que vence em 01/12.
    linhas = [(D, -100, True, date(2026, 12, 1), date(2026, 11, 15))]
    assert f.calcular_saldo_em_caixa(linhas, date(2026, 11, 1)) == Decimal("0.00")
    assert f.calcular_saldo_em_caixa(linhas, date(2026, 11, 20)) == Decimal("-100.00")


def test_saldo_historico_sem_data_de_pagamento_usa_vencimento():
    linhas = [(D, -100, True, date(2026, 12, 1))]
    assert f.calcular_saldo_em_caixa(linhas, date(2026, 11, 1)) == Decimal("0.00")
    assert f.calcular_saldo_em_caixa(linhas, date(2026, 12, 1)) == Decimal("-100.00")


def test_receitas_a_confirmar():
    itens = [
        L(1, R, 1000, date(2026, 11, 5)),             # atrasada: confirmar
        L(2, R, 500, HOJE),                           # hoje: confirmar
        L(3, R, 500, date(2026, 12, 5)),              # futura: ainda não
        L(4, R, 500, date(2026, 11, 1), pago=True),   # recebida
        L(5, D, 500, date(2026, 11, 1)),              # despesa: ignora
    ]
    g = f.receitas_a_confirmar(itens, HOJE)
    assert [i.id for i in g.itens] == [1, 2] and g.total == Decimal("1500")


def test_situacao_das_receitas():
    assert f.situacao_de_pagamento(L(1, R, 1, HOJE, pago=True), HOJE) == f.SITUACAO_RECEITA
    assert f.situacao_de_pagamento(L(1, R, 1, HOJE), HOJE) == f.SITUACAO_RECEITA_A_CONFIRMAR
    assert f.situacao_de_pagamento(L(1, R, 1, date(2026, 12, 5)), HOJE) == f.SITUACAO_RECEITA_PREVISTA


# ---------- resumo ----------
def test_resumo_previsto_x_realizado():
    linhas = [
        (R, 1000, True, date(2026, 11, 5)),
        (R, 500, False, date(2026, 11, 30)),
        (D, -300, True, date(2026, 11, 10)),
        (D, -200, False, date(2026, 11, 28)),
    ]
    r = f.calcular_resumo(linhas, HOJE)
    assert r.receitas_previstas == Decimal("1500.00")
    assert r.receitas_recebidas == Decimal("1000.00")
    assert r.despesas_pendentes == Decimal("200.00")
    assert r.resultado_previsto == Decimal("1000.00")
    assert r.resultado_realizado == Decimal("700.00")


@pytest.mark.parametrize("ano,mes,inicio,fim", [
    (2026, 1, date(2026, 1, 1), date(2026, 2, 1)),
    (2026, 12, date(2026, 12, 1), date(2027, 1, 1)),
])
def test_intervalo_do_mes(ano, mes, inicio, fim):
    assert f.intervalo_do_mes(ano, mes) == (inicio, fim)


# ---------- alertas ----------
def test_alertas_classificam_e_respeitam_limite_inclusivo():
    itens = [
        L(1, D, 10, date(2026, 11, 20)),   # vencida
        L(2, D, 10, HOJE),                 # hoje
        L(3, D, 10, date(2026, 12, 4)),    # hoje+5: dentro
        L(4, D, 10, date(2026, 12, 5)),    # hoje+6: fora
        L(5, D, 10, date(2026, 11, 20), pago=True),  # paga: ignora
        L(6, R, 10, date(2026, 11, 20)),   # receita: ignora
    ]
    a = f.classificar_alertas_vencimento(itens, HOJE)
    assert [i.id for i in a.vencidas.itens] == [1]
    assert [i.id for i in a.vencem_hoje.itens] == [2]
    assert [i.id for i in a.vencem_em_breve.itens] == [3]
    assert a.total == Decimal("30")


def test_alerta_vencida_de_anos_atras_nunca_some():
    """Documenta o comportamento: conta antiga não paga alerta para sempre."""
    a = f.classificar_alertas_vencimento([L(1, D, 10, date(2023, 1, 1))], HOJE)
    assert a.vencidas.quantidade == 1


def test_antecedencia_negativa_levanta_erro():
    with pytest.raises(ValueError):
        f.classificar_alertas_vencimento([], HOJE, dias_antecedencia=-1)


# ---------- agrupamento por dia ----------
def test_dia_ordena_pendente_pago_receita():
    d = date(2026, 11, 10)
    itens = [L(1, R, 5, d, titulo="a"), L(2, D, 5, d, pago=True, titulo="b"), L(3, D, 5, d, titulo="c")]
    dia = f.agrupar_lancamentos_por_dia(itens)[d]
    assert [i.id for i in dia.itens] == [3, 2, 1]
    assert dia.despesas_pendentes == Decimal("5") and dia.receitas == Decimal("5")


# ======================================================================
# Saldo inicial
# ======================================================================
def test_saldo_inicial_soma_ao_saldo():
    linhas = [(R, 1000, True, date(2026, 11, 5)), (D, -300, True, date(2026, 11, 10))]
    assert f.calcular_saldo_em_caixa(linhas, HOJE, Decimal("3200.00")) == Decimal("3900.00")


def test_saldo_inicial_pode_ser_negativo():
    assert f.calcular_saldo_em_caixa([], HOJE, Decimal("-150.00")) == Decimal("-150.00")


def test_saldo_inicial_padrao_zero_mantem_comportamento_antigo():
    linhas = [(R, 100, True, HOJE)]
    assert f.calcular_saldo_em_caixa(linhas, HOJE) == Decimal("100.00")


# ======================================================================
# interpretar_valor
# ======================================================================
@pytest.mark.parametrize("texto,esperado", [
    ("3200", "3200.00"),
    ("3.200,00", "3200.00"),
    ("3,200.00", "3200.00"),
    ("R$ 3.200,00", "3200.00"),
    ("35,5", "35.50"),
    ("35.50", "35.50"),
    ("1.234", "1234.00"),          # milhar brasileiro
    ("1.234.567", "1234567.00"),
    ("0.500", "0.50"),             # zero antes: é decimal, não milhar
    ("-150,5", "-150.50"),
    ("  42 ", "42.00"),
    ("35,505", "35.51"),           # arredonda para cima em centavos
    ("-0", "0.00"),
])
def test_interpretar_valor_aceita(texto, esperado):
    assert f.interpretar_valor(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["", "   ", None, "abc", "1,2,3", "--5", "12.", ".5", "NaN", "1e5", "R$"])
def test_interpretar_valor_rejeita(texto):
    with pytest.raises(ValueError):
        f.interpretar_valor(texto)


# ======================================================================
# Quanto posso gastar
# ======================================================================
def test_disponivel_ate_a_proxima_renda():
    linhas = [
        (R, 3000, False, date(2026, 12, 5)),   # próxima renda (futura)
        (D, -400, False, date(2026, 12, 2)),   # antes da renda: conta
        (D, -900, False, date(2026, 12, 5)),   # no dia da renda: NÃO conta
        (D, -700, False, date(2026, 12, 20)),  # depois da renda: NÃO conta
        (D, -100, True, date(2026, 12, 1), date(2026, 11, 28)),  # paga adiantada: já saiu
    ]
    d = f.calcular_disponivel(linhas, HOJE, Decimal("1000.00"))
    assert d.ate_proxima_renda is True and d.horizonte == date(2026, 12, 5)
    assert d.saldo == Decimal("900.00")        # 1000 inicial - 100 paga
    assert d.comprometido == Decimal("400.00")
    assert d.livre == Decimal("500.00")
    assert d.dias == 6
    assert d.por_dia == Decimal("83.33")


def test_disponivel_sem_renda_futura_usa_fim_do_mes():
    linhas = [
        (D, -200, False, date(2026, 11, 30)),  # ainda neste mês: conta
        (D, -500, False, date(2026, 12, 1)),   # mês seguinte: não conta
    ]
    d = f.calcular_disponivel(linhas, HOJE, Decimal("1000.00"))
    assert d.ate_proxima_renda is False and d.horizonte == date(2026, 12, 1)
    assert d.livre == Decimal("800.00")
    assert d.dias == 2


def test_disponivel_inclui_conta_vencida_de_meses_anteriores():
    linhas = [(D, -300, False, date(2026, 9, 10))]
    d = f.calcular_disponivel(linhas, HOJE, Decimal("1000.00"))
    assert d.comprometido == Decimal("300.00") and d.livre == Decimal("700.00")


def test_disponivel_negativo_zera_por_dia():
    linhas = [(D, -500, False, date(2026, 11, 30))]
    d = f.calcular_disponivel(linhas, HOJE, Decimal("100.00"))
    assert d.livre == Decimal("-400.00") and d.por_dia == Decimal("0.00")


def test_disponivel_renda_muito_distante_cai_para_fim_do_mes():
    linhas = [(R, 3000, False, date(2027, 3, 5))]  # > 45 dias
    d = f.calcular_disponivel(linhas, HOJE, Decimal("0.00"))
    assert d.ate_proxima_renda is False


def test_disponivel_ultimo_dia_do_mes_tem_ao_menos_1_dia():
    d = f.calcular_disponivel([], date(2026, 11, 30), Decimal("100.00"))
    assert d.dias == 1 and d.por_dia == Decimal("100.00")


def test_disponivel_escolhe_a_renda_mais_proxima_e_ignora_receita_de_hoje():
    linhas = [
        (R, 100, True, HOJE),                  # hoje e já recebida
        (R, 100, False, date(2026, 12, 20)),
        (R, 100, False, date(2026, 12, 10)),
    ]
    d = f.calcular_disponivel(linhas, HOJE)
    assert d.horizonte == date(2026, 12, 10) and d.saldo == Decimal("100.00")


def test_disponivel_receita_atrasada_nao_vira_horizonte():
    linhas = [(R, 3000, False, date(2026, 11, 25))]  # data passou, não confirmada
    d = f.calcular_disponivel(linhas, HOJE, Decimal("100.00"))
    assert d.ate_proxima_renda is False and d.saldo == Decimal("100.00")


def test_disponivel_ignora_despesa_sem_data():
    d = f.calcular_disponivel([(D, -50, False, None)], HOJE, Decimal("10.00"))
    assert d.comprometido == Decimal("0.00")
