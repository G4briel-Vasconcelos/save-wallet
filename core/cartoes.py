"""
Cartão de crédito com fatura.

IDEIA CENTRAL
-------------
Cada compra no cartão é um lançamento de despesa cuja `data_vencimento` é o
VENCIMENTO DA FATURA em que ela cai (e `data_compra` guarda o dia da compra).
Assim saldo, "quanto posso gastar", alertas e orçamento já tratam o dinheiro
saindo no dia certo: quando a fatura é paga, não quando a compra foi feita.

Uma fatura = todas as compras de um cartão com o mesmo vencimento.
Pagar a fatura = marcar todas essas compras como pagas.

REGRA DE FECHAMENTO
-------------------
  - compra ANTES do dia de fechamento: entra na fatura que fecha neste mês;
  - compra NO dia do fechamento ou depois: vai para a fatura do mês seguinte
    (por isso o dia do fechamento é o "melhor dia de compra");
  - vencimento: o primeiro dia de vencimento depois do fechamento (se o dia de
    vencimento for menor ou igual ao de fechamento, vence no mês seguinte);
  - parcela i (começando em 0) cai i faturas depois da primeira;
  - dias que não existem no mês (ex.: 31 em fevereiro) viram o último dia.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from core.financeiro import ZERO, para_decimal
from core.mes import mes_seguinte


def _dia(ano: int, mes: int, dia: int) -> date:
    import calendar

    return date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))


def validar_dias(dia_fechamento, dia_vencimento):
    for nome, dia in (("fechamento", dia_fechamento), ("vencimento", dia_vencimento)):
        if not isinstance(dia, int) or not 1 <= dia <= 31:
            raise ValueError(f"Dia de {nome} deve ser de 1 a 31.")
    if dia_fechamento == dia_vencimento:
        raise ValueError("Fechamento e vencimento não podem ser no mesmo dia.")


def fechamento_da_compra(data_compra: date, dia_fechamento: int) -> date:
    """Dia em que fecha a fatura na qual a compra entra."""
    fecha_neste_mes = _dia(data_compra.year, data_compra.month, dia_fechamento)
    if data_compra < fecha_neste_mes:
        return fecha_neste_mes
    ano, mes = mes_seguinte(data_compra.year, data_compra.month)
    return _dia(ano, mes, dia_fechamento)


def vencimento_do_fechamento(fechamento: date, dia_fechamento: int, dia_vencimento: int) -> date:
    """Vencimento da fatura que fecha em `fechamento`."""
    if dia_vencimento > dia_fechamento:
        return _dia(fechamento.year, fechamento.month, dia_vencimento)
    ano, mes = mes_seguinte(fechamento.year, fechamento.month)
    return _dia(ano, mes, dia_vencimento)


def vencimento_da_parcela(
    data_compra: date, dia_fechamento: int, dia_vencimento: int, indice: int = 0
) -> date:
    """Vencimento da fatura em que cai a parcela `indice` (0 = primeira)."""
    validar_dias(dia_fechamento, dia_vencimento)
    fechamento = fechamento_da_compra(data_compra, dia_fechamento)
    ano, mes = fechamento.year, fechamento.month
    for _ in range(indice):
        ano, mes = mes_seguinte(ano, mes)
    return vencimento_do_fechamento(_dia(ano, mes, dia_fechamento), dia_fechamento, dia_vencimento)


def fechamento_da_fatura(vencimento: date, dia_fechamento: int, dia_vencimento: int) -> date:
    """Caminho inverso: o fechamento da fatura que vence em `vencimento`."""
    if dia_vencimento > dia_fechamento:
        return _dia(vencimento.year, vencimento.month, dia_fechamento)
    ano, mes = vencimento.year, vencimento.month
    ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    return _dia(ano, mes, dia_fechamento)


# ----------------------------------------------------------------------
# Faturas (agrupamento puro)
# ----------------------------------------------------------------------

SITUACAO_ABERTA = "aberta"      # ainda recebe compras
SITUACAO_FECHADA = "fechada"    # fechou, aguardando pagamento
SITUACAO_VENCIDA = "vencida"    # passou do vencimento sem pagar
SITUACAO_PAGA = "paga"


@dataclass(frozen=True)
class Fatura:
    cartao_id: int
    vencimento: date
    fechamento: date
    itens: tuple = field(default_factory=tuple)  # Lancamento (valor positivo)

    @property
    def total(self) -> Decimal:
        return sum((i.valor for i in self.itens), ZERO)

    @property
    def total_pendente(self) -> Decimal:
        return sum((i.valor for i in self.itens if not i.pago), ZERO)

    @property
    def paga(self) -> bool:
        return bool(self.itens) and all(i.pago for i in self.itens)

    def situacao(self, hoje: date) -> str:
        if self.paga:
            return SITUACAO_PAGA
        if hoje > self.vencimento:
            return SITUACAO_VENCIDA
        if hoje >= self.fechamento:
            return SITUACAO_FECHADA
        return SITUACAO_ABERTA


def montar_faturas(lancamentos, dia_fechamento: int, dia_vencimento: int) -> list:
    """Agrupa as compras de UM cartão por vencimento, em ordem de data."""
    por_venc = {}
    for l in lancamentos:
        if l.data_vencimento is not None:
            por_venc.setdefault(l.data_vencimento, []).append(l)

    faturas = []
    for venc in sorted(por_venc):
        itens = sorted(
            por_venc[venc],
            key=lambda i: (getattr(i, "data_compra", None) or i.data_vencimento, i.titulo or "", i.id),
        )
        faturas.append(Fatura(
            cartao_id=itens[0].cartao_id,
            vencimento=venc,
            fechamento=fechamento_da_fatura(venc, dia_fechamento, dia_vencimento),
            itens=tuple(itens),
        ))
    return faturas


def limite_usado(lancamentos) -> Decimal:
    """Tudo que ainda não foi pago no cartão (inclusive parcelas futuras), como fazem os bancos."""
    return sum((abs(para_decimal(l.valor)) for l in lancamentos if not l.pago), ZERO)


def fatura_atual(faturas, hoje: date):
    """A fatura que recebe compras feitas hoje (a primeira cujo fechamento é depois de hoje)."""
    for f in faturas:
        if f.fechamento > hoje:
            return f
    return None


CATEGORIA_FATURA = "Cartão"


def juntar_compras_em_faturas(lancamentos, nomes_cartoes: dict) -> list:
    """
    Troca as compras de cartão por UM lançamento por fatura (cartão + vencimento),
    para alertas, pendências e calendário mostrarem "Fatura Nubank R$ 830" em vez
    de cada compra. O lançamento da fatura tem id=0 e o cartao_id preenchido;
    está pago só se todas as compras estiverem pagas.
    """
    from core.financeiro import Lancamento
    from core.utils import TIPO_DESPESA

    avulsos, grupos = [], {}
    for l in lancamentos:
        if l.cartao_id is None:
            avulsos.append(l)
        else:
            grupos.setdefault((l.cartao_id, l.data_vencimento), []).append(l)

    faturas = [
        Lancamento(
            tipo=TIPO_DESPESA,
            valor=sum((i.valor for i in itens), ZERO),
            data_vencimento=venc,
            pago=all(i.pago for i in itens),
            titulo=f"Fatura {nomes_cartoes.get(cartao_id, 'do cartão')}",
            id=0,
            categoria=CATEGORIA_FATURA,
            cartao_id=cartao_id,
        )
        for (cartao_id, venc), itens in grupos.items()
    ]
    return avulsos + faturas


def rota_da_fatura(cartao_id: int, vencimento: date) -> str:
    return f"/fatura/{cartao_id}/{vencimento.isoformat()}"


def rota_do_lancamento(lancamento, sufixo: str = "") -> str:
    """Detalhes da transação ou, para uma fatura agrupada (id 0), a tela da fatura."""
    if lancamento.id == 0 and lancamento.cartao_id is not None:
        return rota_da_fatura(lancamento.cartao_id, lancamento.data_vencimento)
    return f"/detalhes/{lancamento.id}{sufixo}"


def interpretar_rota_da_fatura(rota: str):
    """'/fatura/2/2027-01-10' -> (2, date(2027, 1, 10)); '/fatura/2' -> (2, None); inválida -> (None, None)."""
    partes = rota.strip("/").split("/")
    if not partes or partes[0] != "fatura" or len(partes) not in (2, 3):
        return None, None
    try:
        cartao_id = int(partes[1])
        venc = date.fromisoformat(partes[2]) if len(partes) == 3 else None
    except ValueError:
        return None, None
    return cartao_id, venc


# ----------------------------------------------------------------------
# Consultas
# ----------------------------------------------------------------------

def listar_cartoes(session, incluir_arquivados: bool = False) -> list:
    from core.models import Cartao

    consulta = session.query(Cartao)
    if not incluir_arquivados:
        consulta = consulta.filter(Cartao.ativo.isnot(False))
    return consulta.order_by(Cartao.nome).all()


def nomes_dos_cartoes(session) -> dict:
    return {c.id: c.nome for c in listar_cartoes(session, incluir_arquivados=True)}


def compras_do_cartao(session, cartao_id: int) -> list:
    from core.financeiro import buscar_lancamentos

    return [l for l in buscar_lancamentos(session) if l.cartao_id == cartao_id]


def faturas_do_cartao(session, cartao) -> list:
    return montar_faturas(compras_do_cartao(session, cartao.id), cartao.dia_fechamento, cartao.dia_vencimento)


def salvar_cartao(session, nome, dia_fechamento, dia_vencimento, limite=None, cartao_id=None):
    """Cria ou altera um cartão. Faz commit. ValueError com mensagem para a tela."""
    from core.models import Cartao

    nome = (nome or "").strip()
    if not nome:
        raise ValueError("Dê um nome ao cartão (ex.: Nubank).")
    try:
        dia_fechamento, dia_vencimento = int(dia_fechamento), int(dia_vencimento)
    except (TypeError, ValueError):
        raise ValueError("Informe os dias de fechamento e vencimento (1 a 31).")
    validar_dias(dia_fechamento, dia_vencimento)
    if limite is not None and limite < 0:
        raise ValueError("O limite não pode ser negativo.")

    cartao = session.get(Cartao, cartao_id) if cartao_id else Cartao(ativo=True)
    if cartao is None:
        raise ValueError("Cartão não encontrado.")
    mudou_ciclo = cartao_id and (
        cartao.dia_fechamento != dia_fechamento or cartao.dia_vencimento != dia_vencimento
    )

    cartao.nome, cartao.dia_fechamento, cartao.dia_vencimento, cartao.limite = (
        nome, dia_fechamento, dia_vencimento, limite
    )
    session.add(cartao)
    try:
        if mudou_ciclo:
            _recalcular_vencimentos_pendentes(session, cartao)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return cartao


def _recalcular_vencimentos_pendentes(session, cartao):
    """Mudou o ciclo do cartão: compras ainda não pagas vão para a fatura nova."""
    from core.models import Produto

    pendentes = (
        session.query(Produto)
        .filter(Produto.cartao_id == cartao.id, Produto.pago.isnot(True), Produto.data_compra.isnot(None))
        .all()
    )
    for p in pendentes:
        indice = (p.parcela_numero or 1) - 1
        p.data_vencimento = vencimento_da_parcela(
            p.data_compra, cartao.dia_fechamento, cartao.dia_vencimento, indice
        )


def arquivar_cartao(session, cartao_id: int) -> None:
    """Esconde o cartão dos cadastros novos. As compras antigas continuam."""
    from core.models import Cartao

    cartao = session.get(Cartao, cartao_id)
    if cartao is None:
        return
    cartao.ativo = False
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
