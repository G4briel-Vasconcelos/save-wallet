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

VENCIMENTOS (calendário e alertas)
----------------------------------
Só despesas pendentes geram alerta. Em relação a "hoje":
  - vencida:        data de vencimento anterior a hoje;
  - vence hoje:     data de vencimento igual a hoje;
  - vence em breve: depois de hoje, até hoje + N dias (padrão: 5).
Receitas e despesas pagas nunca geram alerta.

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
from datetime import date, timedelta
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


# ----------------------------------------------------------------------
# Lançamentos, alertas de vencimento e agrupamento por dia
# ----------------------------------------------------------------------

DIAS_ANTECEDENCIA_PADRAO = 5

SITUACAO_RECEITA = "receita"
SITUACAO_PAGA = "paga"
SITUACAO_VENCIDA = "vencida"
SITUACAO_VENCE_HOJE = "vence_hoje"
SITUACAO_PENDENTE = "pendente"


@dataclass(frozen=True)
class Lancamento:
    """
    Uma transação pronta para as telas: valor sempre POSITIVO e em Decimal.
    O tipo (Despesa/Receita) é que diz se o dinheiro entra ou sai.
    Não é um objeto do SQLAlchemy, então continua válido depois de um commit.
    """

    tipo: str
    valor: Decimal
    data_vencimento: date
    pago: bool = False
    titulo: str = ""
    id: int = 0
    categoria: str = None

    @property
    def eh_despesa(self) -> bool:
        return self.tipo == TIPO_DESPESA


@dataclass(frozen=True)
class GrupoAlerta:
    itens: tuple = ()
    total: Decimal = ZERO

    @property
    def quantidade(self) -> int:
        return len(self.itens)


@dataclass(frozen=True)
class AlertasVencimento:
    vencidas: GrupoAlerta
    vencem_hoje: GrupoAlerta
    vencem_em_breve: GrupoAlerta
    dias_antecedencia: int

    @property
    def quantidade_total(self) -> int:
        return self.vencidas.quantidade + self.vencem_hoje.quantidade + self.vencem_em_breve.quantidade

    @property
    def total(self) -> Decimal:
        return self.vencidas.total + self.vencem_hoje.total + self.vencem_em_breve.total

    @property
    def tem_alertas(self) -> bool:
        return self.quantidade_total > 0


@dataclass(frozen=True)
class ResumoDia:
    data: date
    despesas_pendentes: Decimal = ZERO
    despesas_pagas: Decimal = ZERO
    receitas: Decimal = ZERO
    itens: tuple = ()

    @property
    def tem_despesa_pendente(self) -> bool:
        return any(i.eh_despesa and not i.pago for i in self.itens)

    @property
    def tem_despesa_paga(self) -> bool:
        return any(i.eh_despesa and i.pago for i in self.itens)

    @property
    def tem_receita(self) -> bool:
        return any(not i.eh_despesa for i in self.itens)


def situacao_de_pagamento(lancamento: Lancamento, hoje: date) -> str:
    """Classifica um lançamento para o texto/cor que a tela vai mostrar."""
    if not lancamento.eh_despesa:
        return SITUACAO_RECEITA
    if lancamento.pago:
        return SITUACAO_PAGA
    if lancamento.data_vencimento is None:
        return SITUACAO_PENDENTE
    if lancamento.data_vencimento < hoje:
        return SITUACAO_VENCIDA
    if lancamento.data_vencimento == hoje:
        return SITUACAO_VENCE_HOJE
    return SITUACAO_PENDENTE


def _criar_grupo(itens) -> GrupoAlerta:
    # Mais antigas primeiro; empate resolvido pelo título e pelo id (ordem estável).
    ordenados = sorted(itens, key=lambda i: (i.data_vencimento, i.titulo or "", i.id))
    total = sum((i.valor for i in ordenados), ZERO)
    return GrupoAlerta(itens=tuple(ordenados), total=total)


def classificar_alertas_vencimento(
    lancamentos,
    hoje: date,
    dias_antecedencia: int = DIAS_ANTECEDENCIA_PADRAO,
) -> AlertasVencimento:
    """
    Separa as despesas pendentes em vencidas, que vencem hoje e que vencem
    em breve (até `dias_antecedencia` dias depois de hoje).

    Ignora receitas, despesas pagas e lançamentos sem data.
    """
    if dias_antecedencia < 0:
        raise ValueError("dias_antecedencia não pode ser negativo")

    limite = hoje + timedelta(days=dias_antecedencia)

    vencidas, vencem_hoje, vencem_em_breve = [], [], []

    for lancamento in lancamentos:
        if (
            lancamento.tipo != TIPO_DESPESA
            or lancamento.pago
            or lancamento.data_vencimento is None
        ):
            continue

        data = lancamento.data_vencimento

        if data < hoje:
            vencidas.append(lancamento)
        elif data == hoje:
            vencem_hoje.append(lancamento)
        elif data <= limite:
            vencem_em_breve.append(lancamento)

    return AlertasVencimento(
        vencidas=_criar_grupo(vencidas),
        vencem_hoje=_criar_grupo(vencem_hoje),
        vencem_em_breve=_criar_grupo(vencem_em_breve),
        dias_antecedencia=dias_antecedencia,
    )


def _ordem_no_dia(lancamento: Lancamento):
    # Despesas pendentes primeiro (são as que pedem ação), depois as pagas, depois as receitas.
    if lancamento.eh_despesa and not lancamento.pago:
        grupo = 0
    elif lancamento.eh_despesa:
        grupo = 1
    else:
        grupo = 2
    return (grupo, lancamento.titulo or "", lancamento.id)


def agrupar_lancamentos_por_dia(lancamentos) -> dict:
    """
    {data: ResumoDia} com os totais e os itens de cada dia, em ordem de data.
    Dias sem lançamento não aparecem no dicionário. Lançamentos sem data são ignorados.
    """
    por_dia = {}

    for lancamento in lancamentos:
        if lancamento.data_vencimento is not None:
            por_dia.setdefault(lancamento.data_vencimento, []).append(lancamento)

    resultado = {}

    for data in sorted(por_dia):
        itens = sorted(por_dia[data], key=_ordem_no_dia)

        despesas_pendentes = sum((i.valor for i in itens if i.eh_despesa and not i.pago), ZERO)
        despesas_pagas = sum((i.valor for i in itens if i.eh_despesa and i.pago), ZERO)
        receitas = sum((i.valor for i in itens if not i.eh_despesa), ZERO)

        resultado[data] = ResumoDia(
            data=data,
            despesas_pendentes=despesas_pendentes,
            despesas_pagas=despesas_pagas,
            receitas=receitas,
            itens=tuple(itens),
        )

    return resultado


def resumo_do_dia(dias: dict, data: date) -> ResumoDia:
    """Resumo de uma data; devolve um resumo vazio se não houver lançamentos."""
    return dias.get(data) or ResumoDia(data=data)


# ======================================================================
# 2) CONSULTAS (buscam no banco e chamam as regras)
# ======================================================================

def _buscar(session, colunas, inicio=None, fim=None, tipo=None, pendentes=False):
    # Importado aqui para as regras acima poderem ser testadas sem o banco.
    from sqlalchemy import or_

    from core.models import Produto

    consulta = session.query(*[getattr(Produto, nome) for nome in colunas])

    if tipo is not None:
        consulta = consulta.filter(Produto.tipo == tipo)
    if inicio is not None:
        consulta = consulta.filter(Produto.data_vencimento >= inicio)
    if fim is not None:
        consulta = consulta.filter(Produto.data_vencimento < fim)
    if pendentes:
        consulta = consulta.filter(or_(Produto.pago.is_(False), Produto.pago.is_(None)))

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


COLUNAS_LANCAMENTO = ("id", "titulo", "tipo", "preco", "pago", "data_vencimento", "categoria")


def buscar_lancamentos(session, inicio=None, fim=None, tipo=None, pendentes=False) -> list:
    """Busca transações como `Lancamento` (valor positivo em Decimal)."""
    linhas = _buscar(session, COLUNAS_LANCAMENTO, inicio, fim, tipo, pendentes)

    return [
        Lancamento(
            id=id_,
            titulo=titulo or "",
            tipo=tipo_,
            valor=abs(para_decimal(preco)),
            pago=bool(pago),
            data_vencimento=data,
            categoria=categoria,
        )
        for id_, titulo, tipo_, preco, pago, data, categoria in linhas
    ]


def alertas_de_vencimento(
    session,
    hoje: date = None,
    dias_antecedencia: int = DIAS_ANTECEDENCIA_PADRAO,
) -> AlertasVencimento:
    """Alertas de despesas vencidas, que vencem hoje e que vencem em breve."""
    if dias_antecedencia < 0:
        raise ValueError("dias_antecedencia não pode ser negativo")

    hoje = hoje or date.today()

    # Só traz do banco o que pode importar: despesas pendentes até o fim da janela.
    # O fim é exclusivo; lançamentos sem data ficam de fora automaticamente.
    fim = hoje + timedelta(days=dias_antecedencia + 1)

    lancamentos = buscar_lancamentos(session, fim=fim, tipo=TIPO_DESPESA, pendentes=True)

    return classificar_alertas_vencimento(lancamentos, hoje, dias_antecedencia)


def calendario_do_mes(session, ano: int, mes: int) -> dict:
    """{data: ResumoDia} de todos os lançamentos do mês (despesas e receitas)."""
    inicio, fim = intervalo_do_mes(ano, mes)
    return agrupar_lancamentos_por_dia(buscar_lancamentos(session, inicio, fim))
