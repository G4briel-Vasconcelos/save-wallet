"""
Regras financeiras do Save Wallet: a fonte única da verdade dos números.

Todas as telas (home, lista de gastos, gráficos) devem pedir seus valores
aqui, em vez de somar por conta própria. Assim o mesmo período mostra
sempre o mesmo valor, em qualquer lugar do app.

CONCEITOS
---------
Realizado (dinheiro que de fato se moveu):
  - receita recebida: receita com data de recebimento até a data de
    referência (por padrão, hoje);
  - despesa paga: despesa marcada como paga.

Pendente / a pagar:
  - despesas que ainda não foram marcadas como pagas.

Previsto (visão completa do período):
  - todas as receitas e todas as despesas com data dentro do período,
    pagas ou não, recebidas ou não.

Saldo em caixa  = receitas recebidas - despesas pagas
Resultado do mês (previsto)  = receitas previstas - despesas previstas
Resultado do mês (realizado) = receitas recebidas - despesas pagas

PRECISÃO
--------
O banco guarda os valores em Float. Para não acumular erro de ponto
flutuante, cada valor é convertido para Decimal (arredondado em centavos)
e todas as somas são feitas em Decimal. As telas só convertem para float
na hora de desenhar gráficos.

O módulo está dividido em duas partes:
  1. regras puras, que trabalham sobre uma lista de linhas
     (tipo, preco, pago, data), sem banco, fáceis de testar;
  2. consultas, que buscam as linhas no banco e chamam as regras.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from core.utils import TIPO_DESPESA, TIPO_RECEITA

ZERO = Decimal("0.00")
CENTAVOS = Decimal("0.01")


def para_decimal(valor) -> Decimal:
    """Converte o valor guardado no banco para Decimal em centavos."""
    if valor is None:
        return ZERO
    return Decimal(str(valor)).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def intervalo_do_mes(ano: int, mes: int):
    """Devolve (início, fim) do mês; o fim é o primeiro dia do mês seguinte."""
    inicio = date(ano, mes, 1)
    fim = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
    return inicio, fim


@dataclass(frozen=True)
class ResumoPeriodo:
    receitas_previstas: Decimal
    receitas_recebidas: Decimal
    despesas_previstas: Decimal
    despesas_pagas: Decimal
    despesas_pendentes: Decimal
    resultado_previsto: Decimal
    resultado_realizado: Decimal


# ======================================================================
# 1) REGRAS PURAS (trabalham sobre linhas: tipo, preco, pago, data)
# ======================================================================

def calcular_saldo_em_caixa(linhas, ate: date) -> Decimal:
    """Receitas recebidas até `ate` menos despesas pagas."""
    total = ZERO

    for tipo, preco, pago, data in linhas:
        valor = abs(para_decimal(preco))

        if tipo == TIPO_RECEITA and data is not None and data <= ate:
            total += valor
        elif tipo == TIPO_DESPESA and pago:
            total -= valor

    return total


def calcular_a_pagar(linhas) -> Decimal:
    """Soma das despesas que ainda não foram pagas."""
    total = ZERO

    for tipo, preco, pago, _data in linhas:
        if tipo == TIPO_DESPESA and not pago:
            total += abs(para_decimal(preco))

    return total


def calcular_resumo(linhas, hoje: date) -> ResumoPeriodo:
    """Resumo previsto x realizado das linhas informadas (já filtradas pelo período)."""
    receitas_previstas = ZERO
    receitas_recebidas = ZERO
    despesas_previstas = ZERO
    despesas_pagas = ZERO

    for tipo, preco, pago, data in linhas:
        valor = abs(para_decimal(preco))

        if tipo == TIPO_RECEITA:
            receitas_previstas += valor
            if data is not None and data <= hoje:
                receitas_recebidas += valor

        elif tipo == TIPO_DESPESA:
            despesas_previstas += valor
            if pago:
                despesas_pagas += valor

    return ResumoPeriodo(
        receitas_previstas=receitas_previstas,
        receitas_recebidas=receitas_recebidas,
        despesas_previstas=despesas_previstas,
        despesas_pagas=despesas_pagas,
        despesas_pendentes=despesas_previstas - despesas_pagas,
        resultado_previsto=receitas_previstas - despesas_previstas,
        resultado_realizado=receitas_recebidas - despesas_pagas,
    )


def somar_por_chave(itens) -> dict:
    """Soma (chave, preco) em Decimal, sempre em valor absoluto."""
    totais = {}

    for chave, preco in itens:
        totais[chave] = totais.get(chave, ZERO) + abs(para_decimal(preco))

    return totais


# ======================================================================
# 2) CONSULTAS (buscam no banco e chamam as regras)
# ======================================================================

def _buscar(session, colunas, inicio=None, fim=None, tipo=None):
    # Importado aqui para as regras acima poderem ser testadas sem o banco.
    from core.models import Produto

    consulta = session.query(*[getattr(Produto, nome) for nome in colunas])

    if tipo is not None:
        consulta = consulta.filter(Produto.tipo == tipo)
    if inicio is not None:
        consulta = consulta.filter(Produto.data_vencimento >= inicio)
    if fim is not None:
        consulta = consulta.filter(Produto.data_vencimento < fim)

    return consulta.all()


COLUNAS_BASE = ("tipo", "preco", "pago", "data_vencimento")


def saldo_em_caixa(session, ate: date = None) -> Decimal:
    """Saldo em caixa (realizado). É o valor mostrado na home e na lista de gastos."""
    return calcular_saldo_em_caixa(_buscar(session, COLUNAS_BASE), ate or date.today())


def a_pagar(session, inicio: date = None, fim: date = None) -> Decimal:
    """Despesas pendentes, no total ou dentro de um período."""
    return calcular_a_pagar(_buscar(session, COLUNAS_BASE, inicio, fim))


def resumo_do_periodo(session, inicio: date, fim: date, hoje: date = None) -> ResumoPeriodo:
    return calcular_resumo(_buscar(session, COLUNAS_BASE, inicio, fim), hoje or date.today())


def resumo_do_mes(session, ano: int, mes: int, hoje: date = None) -> ResumoPeriodo:
    inicio, fim = intervalo_do_mes(ano, mes)
    return resumo_do_periodo(session, inicio, fim, hoje)


def despesas_por_mes_e_subcategoria(session, ano: int) -> dict:
    """{mes: {prioridade: total}} das despesas previstas do ano."""
    linhas = _buscar(
        session,
        ("sub_categoria", "preco", "data_vencimento"),
        inicio=date(ano, 1, 1),
        fim=date(ano + 1, 1, 1),
        tipo=TIPO_DESPESA,
    )

    dados = {}

    for sub_categoria, preco, data in linhas:
        if data is None:
            continue

        sub = sub_categoria or "Sem subcategoria"
        por_sub = dados.setdefault(data.month, {})
        por_sub[sub] = por_sub.get(sub, ZERO) + abs(para_decimal(preco))

    return dados


def despesas_por_categoria(session, ano: int, mes: int) -> dict:
    """{categoria: total} das despesas previstas do mês, da maior para a menor."""
    inicio, fim = intervalo_do_mes(ano, mes)

    linhas = _buscar(
        session,
        ("categoria", "preco"),
        inicio=inicio,
        fim=fim,
        tipo=TIPO_DESPESA,
    )

    totais = somar_por_chave((categoria or "Sem categoria", preco) for categoria, preco in linhas)

    return {
        nome: total
        for nome, total in sorted(totais.items(), key=lambda item: item[1], reverse=True)
        if total
    }
