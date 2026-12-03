"""
Metas e reserva de emergência.

COMO O DINHEIRO ENTRA NUMA META
-------------------------------
"Guardar" numa meta = uma DESPESA paga, prioridade Investimentos, com meta_id.
Ela sai do saldo da conta (o dinheiro foi para a poupança/investimento) e
conta como "Guardei" no Planejamento.
"Resgatar" = uma RECEITA recebida com meta_id (o dinheiro volta para a conta).

Guardado na meta = aportes pagos - resgates recebidos.

RESERVA DE EMERGÊNCIA
---------------------
Meta especial (tipo "reserva"). O alvo é N meses (padrão 6) do custo
essencial: a média mensal das despesas Essenciais dos últimos 3 meses
completos. Se a pessoa informar um valor fixo, vale o valor dela.
"""

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from core.financeiro import CENTAVOS, ZERO, para_decimal
from core.mes import mes_anterior
from core.utils import TIPO_DESPESA, TIPO_RECEITA

TIPO_RESERVA = "reserva"
TIPO_OBJETIVO = "objetivo"
MESES_RESERVA_PADRAO = 6
MESES_PARA_MEDIA = 3
CATEGORIA_META = "Investimentos"


# ======================================================================
# 1) REGRAS PURAS
# ======================================================================

def meses_entre(inicio: date, fim: date) -> int:
    """Meses inteiros que ainda cabem até `fim` contando o mês de `inicio` (mínimo 1)."""
    return max((fim.year - inicio.year) * 12 + fim.month - inicio.month + (1 if fim.day >= inicio.day else 0), 1)


def guardado(movimentos) -> Decimal:
    """movimentos: (tipo, preco, pago) de uma meta. Aportes pagos - resgates recebidos."""
    total = ZERO
    for tipo, preco, pago in movimentos:
        if not pago:
            continue
        valor = abs(para_decimal(preco))
        if tipo == TIPO_DESPESA:
            total += valor
        elif tipo == TIPO_RECEITA:
            total -= valor
    return total


def custo_essencial_mensal(linhas, hoje: date, meses: int = MESES_PARA_MEDIA) -> Decimal:
    """
    Média mensal das despesas Essenciais (data_vencimento, preco) nos `meses`
    meses COMPLETOS antes do mês atual. Meses sem nenhum gasto essencial não
    entram na média (o app pode ter começado a ser usado há pouco).
    Sem histórico, usa o mês atual (previsto) como estimativa.
    """
    ano, mes = hoje.year, hoje.month
    janela = []
    for _ in range(meses):
        ano, mes = mes_anterior(ano, mes)
        janela.append((ano, mes))

    por_mes = {m: ZERO for m in janela}
    atual = ZERO
    for data, preco in linhas:
        if data is None:
            continue
        chave = (data.year, data.month)
        if chave in por_mes:
            por_mes[chave] += abs(para_decimal(preco))
        elif chave == (hoje.year, hoje.month):
            atual += abs(para_decimal(preco))

    com_gasto = [v for v in por_mes.values() if v > 0]
    if not com_gasto:
        return atual
    return (sum(com_gasto, ZERO) / len(com_gasto)).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class ProgressoMeta:
    id: int
    nome: str
    tipo: str
    alvo: Decimal
    guardado: Decimal
    prazo: date = None
    hoje: date = None
    custo_essencial: Decimal = ZERO  # só reserva: para "meses cobertos"

    @property
    def falta(self) -> Decimal:
        return max(self.alvo - self.guardado, ZERO)

    @property
    def fracao(self) -> float:
        if self.alvo <= 0:
            return 1.0 if self.guardado > 0 else 0.0
        return min(float(self.guardado / self.alvo), 1.0)

    @property
    def concluida(self) -> bool:
        return self.alvo > 0 and self.guardado >= self.alvo

    @property
    def meses_restantes(self):
        if self.prazo is None or self.hoje is None or self.prazo < self.hoje:
            return None
        return meses_entre(self.hoje, self.prazo)

    @property
    def aporte_mensal(self):
        """Quanto guardar por mês para chegar no prazo (None sem prazo)."""
        if self.concluida:
            return ZERO
        meses = self.meses_restantes
        if meses is None:
            return None
        return (self.falta / meses).quantize(CENTAVOS, rounding=ROUND_HALF_UP)

    @property
    def atrasada(self) -> bool:
        return self.prazo is not None and self.hoje is not None and self.prazo < self.hoje and not self.concluida

    @property
    def meses_cobertos(self):
        """Reserva: quantos meses de custo essencial o guardado paga."""
        if self.custo_essencial <= 0:
            return None
        return float(self.guardado / self.custo_essencial)


def alvo_da_reserva(custo_essencial: Decimal, meses: int, valor_fixo: Decimal = None) -> Decimal:
    if valor_fixo:
        return para_decimal(valor_fixo)
    return (para_decimal(custo_essencial) * meses).quantize(CENTAVOS)


# ======================================================================
# 2) CONSULTAS E AÇÕES
# ======================================================================

def _movimentos(session, meta_id):
    from core.models import Produto

    return session.query(Produto.tipo, Produto.preco, Produto.pago).filter(Produto.meta_id == meta_id).all()


def custo_essencial(session, hoje: date = None) -> Decimal:
    from core.models import Produto

    hoje = hoje or date.today()
    linhas = (
        session.query(Produto.data_vencimento, Produto.preco)
        .filter(Produto.tipo == TIPO_DESPESA, Produto.sub_categoria == "Essencial")
        .all()
    )
    return custo_essencial_mensal(linhas, hoje)


def listar_metas(session, hoje: date = None) -> list:
    """ProgressoMeta de cada meta ativa; a reserva vem primeiro."""
    from core.models import Meta

    hoje = hoje or date.today()
    custo = custo_essencial(session, hoje)
    resultado = []
    for m in session.query(Meta).filter(Meta.ativa.isnot(False)).all():
        if m.tipo == TIPO_RESERVA:
            alvo = alvo_da_reserva(custo, m.meses_reserva or MESES_RESERVA_PADRAO, m.valor_alvo)
        else:
            alvo = para_decimal(m.valor_alvo)
        resultado.append(ProgressoMeta(
            id=m.id, nome=m.nome, tipo=m.tipo, alvo=alvo,
            guardado=guardado(_movimentos(session, m.id)),
            prazo=m.prazo, hoje=hoje,
            custo_essencial=custo if m.tipo == TIPO_RESERVA else ZERO,
        ))
    return sorted(resultado, key=lambda p: (p.tipo != TIPO_RESERVA, p.concluida, p.prazo or date.max, p.nome))


def _commit(session):
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise


def salvar_meta(session, nome, tipo=TIPO_OBJETIVO, valor_alvo=None, prazo=None,
                meses_reserva=None, meta_id=None):
    """Cria ou altera uma meta. ValueError com mensagem para a tela."""
    from core.models import Meta

    nome = (nome or "").strip()
    if not nome:
        raise ValueError("Dê um nome à meta.")
    if tipo not in (TIPO_OBJETIVO, TIPO_RESERVA):
        raise ValueError("Tipo de meta inválido.")
    if tipo == TIPO_OBJETIVO and (valor_alvo is None or valor_alvo <= 0):
        raise ValueError("Informe quanto quer juntar.")
    if tipo == TIPO_RESERVA:
        if meses_reserva is not None and not 1 <= int(meses_reserva) <= 24:
            raise ValueError("A reserva deve cobrir de 1 a 24 meses.")
        existente = session.query(Meta).filter(Meta.tipo == TIPO_RESERVA, Meta.ativa.isnot(False)).first()
        if existente and existente.id != meta_id:
            raise ValueError("Você já tem uma reserva de emergência.")

    meta = session.get(Meta, meta_id) if meta_id else Meta(ativa=True)
    if meta is None:
        raise ValueError("Meta não encontrada.")
    meta.nome, meta.tipo, meta.valor_alvo, meta.prazo = nome, tipo, valor_alvo, prazo
    meta.meses_reserva = int(meses_reserva) if meses_reserva else (
        MESES_RESERVA_PADRAO if tipo == TIPO_RESERVA else None
    )
    session.add(meta)
    _commit(session)
    return meta


def movimentar(session, meta_id: int, valor: Decimal, data: date = None, resgate: bool = False):
    """
    Guarda (ou resgata) dinheiro numa meta, já como pago/recebido.
    Guardar = despesa Investimentos; resgatar = receita. Faz commit.
    """
    from core.models import Meta, Produto

    meta = session.get(Meta, meta_id)
    if meta is None:
        raise ValueError("Meta não encontrada.")
    if valor is None or valor <= 0:
        raise ValueError("O valor precisa ser maior que zero.")
    if resgate and valor > guardado(_movimentos(session, meta_id)):
        raise ValueError("Não dá para resgatar mais do que está guardado.")

    data = data or date.today()
    session.add(Produto(
        titulo=f"{'Resgate' if resgate else 'Guardar'}: {meta.nome}",
        preco=valor if resgate else -valor,
        data_vencimento=data,
        data_pagamento=data,
        categoria=CATEGORIA_META,
        sub_categoria=None if resgate else "Investimentos",
        tipo=TIPO_RECEITA if resgate else TIPO_DESPESA,
        pago=True,
        meta_id=meta.id,
    ))
    _commit(session)


def arquivar_meta(session, meta_id: int):
    """Esconde a meta. Os lançamentos continuam no extrato."""
    from core.models import Meta

    meta = session.get(Meta, meta_id)
    if meta is not None:
        meta.ativa = False
        _commit(session)
