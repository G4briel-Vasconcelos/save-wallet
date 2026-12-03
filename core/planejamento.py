"""
Planejamento: orçamento por prioridade, compromissos futuros, taxa de
poupança e gastos fixos que estão acabando.

Mesma divisão do core/financeiro.py: regras puras primeiro (testáveis sem
banco), consultas no fim.

ORÇAMENTO POR PRIORIDADE
------------------------
Base = receitas previstas do mês. Cada prioridade recebe um percentual
(padrão 50/30/20):
  - Essencial e Não Essencial são TETOS: o bom é ficar abaixo;
  - Investimentos é META: o bom é chegar ou passar.

COMPROMISSOS FUTUROS
--------------------
Despesas ainda não pagas de parcelas e de gastos fixos, somadas por mês.
É o que já está "contratado" antes de qualquer nova compra.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from core.financeiro import CENTAVOS, ZERO, intervalo_do_mes, para_decimal
from core.mes import mes_seguinte
from core.utils import SUBCATEGORIAS, TIPO_DESPESA, TIPO_RECEITA

ESSENCIAL, NAO_ESSENCIAL, INVESTIMENTOS = SUBCATEGORIAS
PERCENTUAIS_PADRAO = {ESSENCIAL: 50, NAO_ESSENCIAL: 30, INVESTIMENTOS: 20}
METAS = {INVESTIMENTOS}  # prioridades em que o objetivo é chegar ao valor, não ficar abaixo

CHAVE_PERCENTUAIS = "orcamento_percentuais"
DIAS_AVISO_FIXO_ACABANDO = 60


# ======================================================================
# 1) REGRAS PURAS
# ======================================================================

def validar_percentuais(percentuais: dict) -> dict:
    """Inteiros de 0 a 100, um por prioridade, somando no máximo 100."""
    resultado = {}
    for sub in SUBCATEGORIAS:
        try:
            valor = int(percentuais.get(sub, 0))
        except (TypeError, ValueError):
            raise ValueError(f"Percentual inválido para {sub}.")
        if valor < 0 or valor > 100:
            raise ValueError(f"{sub}: use um número de 0 a 100.")
        resultado[sub] = valor

    if sum(resultado.values()) > 100:
        raise ValueError("A soma dos percentuais não pode passar de 100%.")

    return resultado


@dataclass(frozen=True)
class LinhaOrcamento:
    prioridade: str
    percentual: int
    limite: Decimal     # renda x percentual
    usado: Decimal
    eh_meta: bool       # True: Investimentos (quanto mais, melhor)

    @property
    def restante(self) -> Decimal:
        """Teto: quanto ainda pode gastar. Meta: quanto falta guardar. Nunca negativo."""
        return max(self.limite - self.usado, ZERO)

    @property
    def excesso(self) -> Decimal:
        """Teto: quanto passou do limite. Meta: quanto passou da meta."""
        return max(self.usado - self.limite, ZERO)

    @property
    def fracao(self) -> float:
        """usado / limite, para a barra de progresso (0 se não há limite)."""
        if self.limite <= 0:
            return 1.0 if self.usado > 0 else 0.0
        return float(self.usado / self.limite)

    @property
    def situacao(self) -> str:
        """'ok', 'atencao' (80% do teto) ou 'estourou'; para metas: 'ok' ou 'falta'."""
        if self.eh_meta:
            return "ok" if self.usado >= self.limite else "falta"
        if self.usado > self.limite:
            return "estourou"
        if self.fracao >= 0.8:
            return "atencao"
        return "ok"


@dataclass(frozen=True)
class Orcamento:
    renda: Decimal
    linhas: tuple
    sem_prioridade: Decimal  # despesas sem prioridade definida
    taxa_poupanca: float     # investimentos / renda (0 se não há renda)

    @property
    def consumo(self) -> Decimal:
        """Gastos que não são investimento."""
        return sum(
            (l.usado for l in self.linhas if not l.eh_meta), ZERO
        ) + self.sem_prioridade

    @property
    def guardado(self) -> Decimal:
        return sum((l.usado for l in self.linhas if l.eh_meta), ZERO)


def calcular_orcamento(renda, gastos_por_prioridade: dict, percentuais: dict = None) -> Orcamento:
    """Compara o gasto de cada prioridade com o percentual da renda do mês."""
    percentuais = validar_percentuais(percentuais or PERCENTUAIS_PADRAO)
    renda = para_decimal(renda)

    linhas = []
    for sub in SUBCATEGORIAS:
        limite = (renda * percentuais[sub] / 100).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
        linhas.append(LinhaOrcamento(
            prioridade=sub,
            percentual=percentuais[sub],
            limite=limite,
            usado=abs(para_decimal(gastos_por_prioridade.get(sub, ZERO))),
            eh_meta=sub in METAS,
        ))

    sem_prioridade = sum(
        (abs(para_decimal(v)) for k, v in gastos_por_prioridade.items() if k not in SUBCATEGORIAS),
        ZERO,
    )
    investido = sum((l.usado for l in linhas if l.eh_meta), ZERO)
    taxa = float(investido / renda) if renda > 0 else 0.0

    return Orcamento(renda=renda, linhas=tuple(linhas), sem_prioridade=sem_prioridade, taxa_poupanca=taxa)


@dataclass(frozen=True)
class CompromissoMes:
    ano: int
    mes: int
    parcelas: Decimal
    fixos: Decimal
    cartao: Decimal = ZERO  # compras à vista no cartão (faturas futuras)

    @property
    def total(self) -> Decimal:
        return self.parcelas + self.fixos + self.cartao


def calcular_compromissos(linhas, hoje: date, meses: int = 12) -> list:
    """
    linhas: (data_vencimento, preco, pago, recorrente, parcela_total[, cartao_id]) de
    DESPESAS em série ou no cartão.
    Devolve um CompromissoMes por mês, do mês atual até `meses` meses à frente
    (meses sem compromisso aparecem zerados, para o gráfico não ter buracos).
    """
    ano, mes = hoje.year, hoje.month
    chaves = []
    for _ in range(meses):
        chaves.append((ano, mes))
        ano, mes = mes_seguinte(ano, mes)

    parcelas = {c: ZERO for c in chaves}
    fixos = {c: ZERO for c in chaves}
    cartao = {c: ZERO for c in chaves}

    for linha in linhas:
        data, preco, pago, recorrente, parcela_total = linha[:5]
        cartao_id = linha[5] if len(linha) > 5 else None
        if pago or data is None:
            continue
        chave = (data.year, data.month)
        if chave not in parcelas:
            continue
        valor = abs(para_decimal(preco))
        if parcela_total:
            parcelas[chave] += valor
        elif recorrente:
            fixos[chave] += valor
        elif cartao_id is not None:
            cartao[chave] += valor

    return [CompromissoMes(a, m, parcelas[(a, m)], fixos[(a, m)], cartao[(a, m)]) for a, m in chaves]


@dataclass(frozen=True)
class SerieAcabando:
    serie_id: str
    titulo: str
    tipo: str
    valor: Decimal
    ultima_data: date


def series_acabando(linhas, hoje: date, dias: int = DIAS_AVISO_FIXO_ACABANDO) -> list:
    """
    linhas: (serie_id, titulo, tipo, preco, data_vencimento) de lançamentos FIXOS.
    Séries cujo último mês cai entre hoje e hoje + `dias` (as que já
    acabaram há mais tempo foram, provavelmente, encerradas de propósito).
    """
    ultimas = {}
    for serie_id, titulo, tipo, preco, data in linhas:
        if not serie_id or data is None:
            continue
        atual = ultimas.get(serie_id)
        if atual is None or data > atual.ultima_data:
            ultimas[serie_id] = SerieAcabando(serie_id, titulo or "", tipo, abs(para_decimal(preco)), data)

    limite = hoje + timedelta(days=dias)
    return sorted(
        (s for s in ultimas.values() if hoje <= s.ultima_data <= limite),
        key=lambda s: (s.ultima_data, s.titulo),
    )


# ======================================================================
# 2) CONSULTAS
# ======================================================================

def ler_percentuais(session) -> dict:
    from core.models import Configuracao

    registro = session.get(Configuracao, CHAVE_PERCENTUAIS)
    if registro is None or not registro.valor:
        return dict(PERCENTUAIS_PADRAO)
    try:
        partes = [int(p) for p in registro.valor.split(";")]
        return validar_percentuais(dict(zip(SUBCATEGORIAS, partes)))
    except ValueError:
        return dict(PERCENTUAIS_PADRAO)


def gravar_percentuais(session, percentuais: dict) -> dict:
    """Valida e grava. Faz commit; em erro, rollback e relança."""
    from core.models import Configuracao

    validos = validar_percentuais(percentuais)
    texto = ";".join(str(validos[s]) for s in SUBCATEGORIAS)

    registro = session.get(Configuracao, CHAVE_PERCENTUAIS)
    if registro is None:
        session.add(Configuracao(chave=CHAVE_PERCENTUAIS, valor=texto))
    else:
        registro.valor = texto
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    return validos


def orcamento_do_mes(session, ano: int, mes: int) -> Orcamento:
    from core.models import Produto

    inicio, fim = intervalo_do_mes(ano, mes)
    linhas = (
        session.query(Produto.tipo, Produto.sub_categoria, Produto.preco)
        .filter(Produto.data_vencimento >= inicio, Produto.data_vencimento < fim)
        .all()
    )

    renda = ZERO
    gastos = {}
    for tipo, sub, preco in linhas:
        if tipo == TIPO_RECEITA:
            renda += abs(para_decimal(preco))
        elif tipo == TIPO_DESPESA:
            chave = sub or "Sem prioridade"
            gastos[chave] = gastos.get(chave, ZERO) + abs(para_decimal(preco))

    return calcular_orcamento(renda, gastos, ler_percentuais(session))


def compromissos_futuros(session, hoje: date = None, meses: int = 12) -> list:
    from sqlalchemy import or_

    from core.models import Produto

    hoje = hoje or date.today()
    linhas = (
        session.query(
            Produto.data_vencimento, Produto.preco, Produto.pago,
            Produto.recorrente, Produto.parcela_total, Produto.cartao_id,
        )
        .filter(
            Produto.tipo == TIPO_DESPESA,
            or_(Produto.serie_id.isnot(None), Produto.cartao_id.isnot(None)),
            Produto.data_vencimento >= date(hoje.year, hoje.month, 1),
        )
        .all()
    )
    return calcular_compromissos(linhas, hoje, meses)


def fixos_acabando(session, hoje: date = None) -> list:
    from core.models import Produto

    hoje = hoje or date.today()
    linhas = (
        session.query(
            Produto.serie_id, Produto.titulo, Produto.tipo, Produto.preco, Produto.data_vencimento
        )
        .filter(Produto.recorrente.is_(True), Produto.serie_id.isnot(None))
        .all()
    )
    return series_acabando(linhas, hoje)
