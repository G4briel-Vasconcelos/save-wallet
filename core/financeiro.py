"""
Regras financeiras do Save Wallet: a fonte única da verdade dos números.

Todas as telas (home, lista de gastos, gráficos) devem pedir seus valores
aqui, em vez de somar por conta própria. Assim o mesmo período mostra
sempre o mesmo valor, em qualquer lugar do app.

CONCEITOS
---------
Realizado (dinheiro que de fato se moveu):
  - receita recebida: receita confirmada pela pessoa (pago = recebida);
  - despesa paga: despesa marcada como paga.
  A data do realizado é a data de pagamento/recebimento (data_pagamento);
  sem ela (dados antigos), vale a data de vencimento.

Receita a confirmar:
  - receita cuja data já chegou, mas que ainda não foi marcada como
    recebida (ex.: salário atrasado). Não entra no saldo.

Pendente / a pagar:
  - despesas que ainda não foram marcadas como pagas.

Previsto (visão completa do período):
  - todas as receitas e todas as despesas com data dentro do período,
    pagas ou não, recebidas ou não.

Saldo em caixa  = saldo inicial + receitas recebidas - despesas pagas
Resultado do mês (previsto)  = receitas previstas - despesas previstas
Resultado do mês (realizado) = receitas recebidas - despesas pagas

SALDO INICIAL
-------------
Valor de partida, guardado na tabela `configuracao`. Serve para o saldo do app
bater com o saldo real da conta: a pessoa informa quanto tem agora e o app
calcula o saldo inicial que faz os números fecharem (ajustar_saldo_para).

QUANTO POSSO GASTAR (disponível)
--------------------------------
Disponível = saldo em caixa - despesas pendentes que vencem antes do horizonte.
  - horizonte = data da próxima receita futura (se estiver a até
    MAX_DIAS_HORIZONTE dias); senão, o fim do mês corrente;
  - contas vencidas e ainda não pagas (de qualquer data) entram no total;
  - contas que vencem no próprio dia da próxima renda não entram: a renda
    cobre essas contas.

VENCIMENTOS (calendário e alertas)
----------------------------------
Só despesas pendentes geram alerta. Em relação a "hoje":
  - vencida:        data de vencimento anterior a hoje;
  - vence hoje:     data de vencimento igual a hoje;
  - vence em breve: depois de hoje, até hoje + N dias (padrão: 5).
Receitas e despesas pagas nunca geram alerta.

PRECISÃO
--------
O banco guarda os valores como inteiro em centavos e o modelo os entrega
como Decimal. Cada valor ainda passa por para_decimal (aceita float/int dos
testes) e todas as somas são feitas em Decimal. As telas só convertem para
float na hora de desenhar gráficos.

O módulo está dividido em duas partes:
  1. regras puras, que trabalham sobre uma lista de linhas
     (tipo, preco, pago, data[, data_pagamento]), sem banco, fáceis de testar;
  2. consultas, que buscam as linhas no banco e chamam as regras.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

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
# 1) REGRAS PURAS (linhas: tipo, preco, pago, data[, data_pagamento])
# ======================================================================

def _ler(linha):
    """(tipo, preco, pago, data, data_pagamento); aceita linhas de 4 campos (sem data_pagamento)."""
    tipo, preco, pago, data = linha[:4]
    data_pagamento = linha[4] if len(linha) > 4 else None
    return tipo, preco, bool(pago), data, data_pagamento


def _realizado_ate(pago, data, data_pagamento, ate) -> bool:
    """Pago/recebido até `ate` (usa a data de pagamento; sem ela, a de vencimento)."""
    if not pago:
        return False
    quando = data_pagamento or data
    return quando is None or quando <= ate


def calcular_saldo_em_caixa(linhas, ate: date, saldo_inicial: Decimal = ZERO) -> Decimal:
    """Saldo inicial + receitas recebidas até `ate` - despesas pagas até `ate`."""
    total = saldo_inicial

    for linha in linhas:
        tipo, preco, pago, data, data_pagamento = _ler(linha)
        if not _realizado_ate(pago, data, data_pagamento, ate):
            continue

        valor = abs(para_decimal(preco))
        if tipo == TIPO_RECEITA:
            total += valor
        elif tipo == TIPO_DESPESA:
            total -= valor

    return total


def calcular_a_pagar(linhas) -> Decimal:
    """Soma das despesas que ainda não foram pagas."""
    total = ZERO

    for linha in linhas:
        tipo, preco, pago, _data, _pag = _ler(linha)
        if tipo == TIPO_DESPESA and not pago:
            total += abs(para_decimal(preco))

    return total


def calcular_resumo(linhas, hoje: date) -> ResumoPeriodo:
    """Resumo previsto x realizado das linhas informadas (já filtradas pelo período)."""
    receitas_previstas = ZERO
    receitas_recebidas = ZERO
    despesas_previstas = ZERO
    despesas_pagas = ZERO

    for linha in linhas:
        tipo, preco, pago, _data, _pag = _ler(linha)
        valor = abs(para_decimal(preco))

        if tipo == TIPO_RECEITA:
            receitas_previstas += valor
            if pago:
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


MAX_DIAS_HORIZONTE = 45


@dataclass(frozen=True)
class Disponivel:
    """Resposta para "quanto posso gastar agora?"."""

    saldo: Decimal
    comprometido: Decimal   # despesas pendentes até o horizonte
    livre: Decimal          # saldo - comprometido (pode ser negativo)
    horizonte: date         # próxima renda, ou 1º dia do mês seguinte
    ate_proxima_renda: bool  # True: horizonte é uma receita; False: fim do mês
    dias: int               # dias de hoje até o horizonte (mínimo 1)
    por_dia: Decimal        # livre / dias (zero se não sobra nada)


def calcular_disponivel(
    linhas,
    hoje: date,
    saldo_inicial: Decimal = ZERO,
    max_dias: int = MAX_DIAS_HORIZONTE,
) -> Disponivel:
    """Quanto sobra do saldo depois das contas que vencem antes da próxima renda."""
    linhas = list(linhas)
    saldo = calcular_saldo_em_caixa(linhas, hoje, saldo_inicial)

    # Próxima renda: receita ainda não recebida com data futura.
    futuras = [
        data
        for tipo, _preco, pago, data, _pag in map(_ler, linhas)
        if tipo == TIPO_RECEITA and not pago and data is not None and data > hoje
    ]
    proxima = min(futuras) if futuras else None

    if proxima is not None and (proxima - hoje).days <= max_dias:
        horizonte, ate_proxima_renda = proxima, True
    else:
        horizonte, ate_proxima_renda = intervalo_do_mes(hoje.year, hoje.month)[1], False

    comprometido = ZERO
    for tipo, preco, pago, data, _pag in map(_ler, linhas):
        if tipo == TIPO_DESPESA and not pago and data is not None and data < horizonte:
            comprometido += abs(para_decimal(preco))

    livre = saldo - comprometido
    dias = max((horizonte - hoje).days, 1)
    por_dia = (livre / dias).quantize(CENTAVOS, rounding=ROUND_HALF_UP) if livre > 0 else ZERO

    return Disponivel(
        saldo=saldo,
        comprometido=comprometido,
        livre=livre,
        horizonte=horizonte,
        ate_proxima_renda=ate_proxima_renda,
        dias=dias,
        por_dia=por_dia,
    )


@dataclass(frozen=True)
class Painel:
    """Números da home, calculados a partir de uma única leitura do banco."""

    saldo: Decimal
    disponivel: Disponivel
    resumo_mes: ResumoPeriodo


def interpretar_valor(texto) -> Decimal:
    """
    Converte o que a pessoa digitou em Decimal (centavos). Aceita negativo.

        '3200' '3.200,00' '3,200.00' 'R$ 3.200,00' '-150,5' '35.50'

    Um único ponto com exatamente 3 dígitos depois ('1.234') é lido como milhar
    (padrão brasileiro). Levanta ValueError se não der para entender.
    """
    if texto is None:
        raise ValueError("valor vazio")

    s = str(texto).replace("R$", "").replace("\u00a0", "").replace(" ", "").strip()
    if not s:
        raise ValueError("valor vazio")

    negativo = s.startswith("-")
    if negativo:
        s = s[1:]

    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:                             # 1,234.56
            s = s.replace(",", "")
    elif "," in s:
        if s.count(",") > 1:
            raise ValueError("valor ambíguo")
        s = s.replace(",", ".")
    elif "." in s:
        partes = s.split(".")
        if len(partes) > 2 or (len(partes[-1]) == 3 and partes[0] not in ("", "0")):
            s = s.replace(".", "")  # milhar

    if not re.fullmatch(r"\d+(\.\d+)?", s):
        raise ValueError(f"valor inválido: {texto!r}")

    valor = Decimal(s).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
    if valor == 0:
        return ZERO
    return -valor if negativo else valor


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

SITUACAO_RECEITA = "receita"                      # recebida
SITUACAO_RECEITA_A_CONFIRMAR = "receita_a_confirmar"  # data chegou, não confirmada
SITUACAO_RECEITA_PREVISTA = "receita_prevista"      # data futura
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
    cartao_id: int = None    # compra no cartão: data_vencimento é o vencimento da fatura
    data_compra: date = None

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
        if lancamento.pago:
            return SITUACAO_RECEITA
        if lancamento.data_vencimento is not None and lancamento.data_vencimento <= hoje:
            return SITUACAO_RECEITA_A_CONFIRMAR
        return SITUACAO_RECEITA_PREVISTA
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


def receitas_a_confirmar(lancamentos, hoje: date) -> GrupoAlerta:
    """Receitas cuja data já chegou e que ainda não foram marcadas como recebidas."""
    return _criar_grupo(
        l for l in lancamentos
        if not l.eh_despesa
        and not l.pago
        and l.data_vencimento is not None
        and l.data_vencimento <= hoje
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


COLUNAS_BASE = ("tipo", "preco", "pago", "data_vencimento", "data_pagamento")


CHAVE_SALDO_INICIAL = "saldo_inicial"


def saldo_inicial(session) -> Decimal:
    """Saldo de partida guardado em `configuracao` (zero se nunca foi definido)."""
    from core.models import Configuracao

    registro = session.get(Configuracao, CHAVE_SALDO_INICIAL)

    if registro is None or not registro.valor:
        return ZERO

    try:
        return para_decimal(registro.valor)
    except (InvalidOperation, ValueError):
        return ZERO


def definir_saldo_inicial(session, valor) -> None:
    """Grava o saldo inicial. Faz commit; em caso de erro, rollback e relança."""
    from core.models import Configuracao

    texto = str(para_decimal(valor))
    registro = session.get(Configuracao, CHAVE_SALDO_INICIAL)

    if registro is None:
        session.add(Configuracao(chave=CHAVE_SALDO_INICIAL, valor=texto))
    else:
        registro.valor = texto

    try:
        session.commit()
    except Exception:
        session.rollback()
        raise


def ajustar_saldo_para(session, saldo_desejado, hoje: date = None) -> Decimal:
    """
    Faz o saldo em caixa ficar igual a `saldo_desejado` (o que a pessoa tem na
    conta agora), recalculando o saldo inicial. Devolve o novo saldo inicial.
    """
    linhas = _buscar(session, COLUNAS_BASE)
    sem_inicial = calcular_saldo_em_caixa(linhas, hoje or date.today())
    novo_inicial = para_decimal(saldo_desejado) - sem_inicial
    definir_saldo_inicial(session, novo_inicial)
    return novo_inicial


def saldo_em_caixa(session, ate: date = None) -> Decimal:
    """Saldo em caixa (realizado). É o valor mostrado na home e na lista de gastos."""
    return calcular_saldo_em_caixa(
        _buscar(session, COLUNAS_BASE), ate or date.today(), saldo_inicial(session)
    )


def disponivel_para_gastar(session, hoje: date = None) -> Disponivel:
    """Quanto dá para gastar até a próxima renda (ou até o fim do mês)."""
    return calcular_disponivel(
        _buscar(session, COLUNAS_BASE), hoje or date.today(), saldo_inicial(session)
    )


def painel_do_mes(session, hoje: date = None) -> Painel:
    """Saldo, disponível e resumo do mês corrente com UMA leitura da tabela."""
    hoje = hoje or date.today()
    linhas = _buscar(session, COLUNAS_BASE)
    inicial = saldo_inicial(session)

    inicio, fim = intervalo_do_mes(hoje.year, hoje.month)
    do_mes = [l for l in linhas if l[3] is not None and inicio <= l[3] < fim]  # l[3] = vencimento

    disponivel = calcular_disponivel(linhas, hoje, inicial)

    return Painel(
        saldo=disponivel.saldo,
        disponivel=disponivel,
        resumo_mes=calcular_resumo(do_mes, hoje),
    )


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


COLUNAS_LANCAMENTO = (
    "id", "titulo", "tipo", "preco", "pago", "data_vencimento", "categoria", "cartao_id", "data_compra",
)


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
            cartao_id=cartao_id,
            data_compra=data_compra,
        )
        for id_, titulo, tipo_, preco, pago, data, categoria, cartao_id, data_compra in linhas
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

    # Compras no cartão viram uma conta só por fatura ("Fatura Nubank").
    from core.cartoes import juntar_compras_em_faturas, nomes_dos_cartoes

    lancamentos = juntar_compras_em_faturas(lancamentos, nomes_dos_cartoes(session))

    return classificar_alertas_vencimento(lancamentos, hoje, dias_antecedencia)


def receitas_para_confirmar(session, hoje: date = None) -> GrupoAlerta:
    """Receitas com data até hoje ainda não confirmadas (ex.: salário atrasado)."""
    hoje = hoje or date.today()
    lancamentos = buscar_lancamentos(
        session, fim=hoje + timedelta(days=1), tipo=TIPO_RECEITA, pendentes=True
    )
    return receitas_a_confirmar(lancamentos, hoje)


def calendario_do_mes(session, ano: int, mes: int) -> dict:
    """{data: ResumoDia} de todos os lançamentos do mês (despesas e receitas)."""
    from core.cartoes import juntar_compras_em_faturas, nomes_dos_cartoes

    inicio, fim = intervalo_do_mes(ano, mes)
    lancamentos = juntar_compras_em_faturas(
        buscar_lancamentos(session, inicio, fim), nomes_dos_cartoes(session)
    )
    return agrupar_lancamentos_por_dia(lancamentos)
