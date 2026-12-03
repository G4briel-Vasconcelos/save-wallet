"""
Regras de cadastro de transações, fora das telas.

A geração de parcelas e de lançamentos fixos é pura (só devolve dicionários),
então pode ser testada sem Flet e sem banco. A tela só transforma cada
dicionário em um `Produto` e grava.
"""

import uuid
from datetime import date
from decimal import ROUND_DOWN, Decimal

from core.financeiro import interpretar_valor
from core.mes import adicionar_meses
from core.utils import TIPO_DESPESA, TIPO_RECEITA

MAX_PARCELAS = 120

# "Sempre" (gasto ou receita fixa) cria o lançamento para os próximos 12 meses.
MESES_FIXO = 12


class ErroDeValidacao(ValueError):
    """Erro de preenchimento: a mensagem já é o texto para mostrar ao usuário."""


def ler_valor_positivo(texto) -> Decimal:
    """
    Lê o valor digitado ('1.500', '1.234,56', 'R$ 35,50'...) em Decimal.
    Levanta ErroDeValidacao se for inválido, zero ou negativo.
    """
    try:
        valor = interpretar_valor(texto)
    except ValueError:
        raise ErroDeValidacao("Valor inválido! Exemplo: 1.234,56")

    if valor <= 0:
        raise ErroDeValidacao("O valor precisa ser maior que zero.")

    return valor


def ler_quantidade_parcelas(texto) -> int:
    """Lê o número de meses do parcelamento (vazio = 1)."""
    texto = (texto or "").strip()
    if not texto:
        return 1

    try:
        quantidade = int(texto)
    except ValueError:
        raise ErroDeValidacao("Quantidade de meses inválida.")

    if quantidade < 1 or quantidade > MAX_PARCELAS:
        raise ErroDeValidacao(f"Informe entre 1 e {MAX_PARCELAS} meses.")

    return quantidade


def gerar_lancamentos(
    nome: str,
    valor: Decimal,
    data_base: date,
    tipo: str,
    categoria: str,
    sub_categoria: str = None,
    parcelas: int = 1,
    fixo: bool = False,
    ja_pago: bool = False,
    hoje: date = None,
    valor_e_total: bool = False,
    cartao=None,
    meta_id: int = None,
) -> list:
    """
    Monta os lançamentos de um cadastro, um por mês.

    - fixo=True: gasto/receita fixa, MESES_FIXO meses com o mesmo nome;
    - parcelas>1 (só despesa): "Nome (1/N)", "Nome (2/N)"...;
    - valor é o de CADA lançamento (sempre positivo; o sinal vem do tipo);
      com valor_e_total=True em parcelas, é o total da compra, dividido
      entre as parcelas (os centavos que sobram vão na primeira);
    - só o primeiro lançamento de uma despesa pode nascer pago;
    - receita não tem prioridade (sub_categoria); nasce recebida se a data
      já chegou (até hoje) e fica "a confirmar"/prevista se for futura;
    - mais de um lançamento: todos ganham o mesmo serie_id; parcelas
      também ganham parcela_numero/parcela_total; fixos, recorrente=True;
    - meta_id (só despesa): o dinheiro vai para essa meta (aporte);
    - cartao (objeto com id, dia_fechamento, dia_vencimento), só despesa:
      data_base é o dia da COMPRA e cada lançamento vence no dia da fatura
      em que cai (parcela i -> i faturas depois). Nunca nasce pago: é pago
      junto com a fatura.
    """
    hoje = hoje or date.today()
    nome = (nome or "").strip()
    if not nome:
        raise ErroDeValidacao("Digite um nome para a transação.")
    if data_base is None:
        raise ErroDeValidacao("Selecione uma data.")
    if tipo not in (TIPO_DESPESA, TIPO_RECEITA):
        raise ErroDeValidacao("Tipo de transação inválido.")
    if valor is None or valor <= 0:
        raise ErroDeValidacao("O valor precisa ser maior que zero.")

    eh_receita = tipo == TIPO_RECEITA
    if cartao is not None and eh_receita:
        raise ErroDeValidacao("Receita não pode ser lançada no cartão de crédito.")

    if fixo:
        quantidade = MESES_FIXO
    elif eh_receita:
        quantidade = 1
    else:
        if parcelas < 1 or parcelas > MAX_PARCELAS:
            raise ErroDeValidacao(f"Informe entre 1 e {MAX_PARCELAS} meses.")
        quantidade = parcelas

    # O DatePicker devolve datetime; o banco guarda só a data.
    if hasattr(data_base, "date"):
        data_base = data_base.date()

    numerar = not fixo and quantidade > 1
    valores = dividir_valor(valor, quantidade) if (valor_e_total and numerar) else [valor] * quantidade
    serie_id = uuid.uuid4().hex if quantidade > 1 else None

    def nasce_pago(i, data):
        if eh_receita:
            return data <= hoje
        if cartao is not None:
            return False
        return bool(ja_pago) and i == 0

    def datas(i):
        """(data_vencimento, data_compra) do lançamento i."""
        if cartao is None:
            return adicionar_meses(data_base, i), None
        from core.cartoes import vencimento_da_parcela

        if fixo:  # assinatura no cartão: uma compra por mês
            compra = adicionar_meses(data_base, i)
            indice = 0
        else:     # parcelado: mesma compra, faturas seguidas
            compra, indice = data_base, i
        venc = vencimento_da_parcela(compra, cartao.dia_fechamento, cartao.dia_vencimento, indice)
        return venc, compra

    lancamentos = []
    for i in range(quantidade):
        data, data_compra = datas(i)
        lancamentos.append({
            "titulo": f"{nome} ({i + 1}/{quantidade})" if numerar else nome,
            "preco": valores[i] if eh_receita else -valores[i],
            "data_vencimento": data,
            "categoria": categoria,
            "sub_categoria": None if eh_receita else sub_categoria,
            "tipo": tipo,
            "pago": nasce_pago(i, data),
            "serie_id": serie_id,
            "parcela_numero": i + 1 if numerar else None,
            "parcela_total": quantidade if numerar else None,
            "recorrente": bool(fixo),
            "cartao_id": cartao.id if cartao is not None else None,
            "data_compra": data_compra,
            "meta_id": None if eh_receita else meta_id,
        })
    return lancamentos


def dividir_valor(total: Decimal, partes: int) -> list:
    """Divide em centavos: 100 em 3 -> [33.34, 33.33, 33.33] (soma exata)."""
    base = (total / partes).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    sobra = total - base * partes
    return [base + sobra] + [base] * (partes - 1)


# ----------------------------------------------------------------------
# Pagamentos em lote e renovação de fixos
# ----------------------------------------------------------------------

def marcar_pagos(session, ids, pago: bool = True) -> int:
    """Marca vários lançamentos como pagos/recebidos de uma vez. Faz commit."""
    from core.models import Produto

    ids = list(ids)
    if not ids:
        return 0
    try:
        itens = session.query(Produto).filter(Produto.id.in_(ids)).all()
        for item in itens:
            item.pago = pago
        session.commit()
    except Exception:
        session.rollback()
        raise
    return len(itens)


def pagar_fatura(session, cartao_id: int, vencimento: date, pago: bool = True) -> int:
    """Marca (ou desmarca) como pagas todas as compras de uma fatura. Faz commit."""
    from core.models import Produto

    ids = [
        p.id for p in session.query(Produto.id).filter(
            Produto.cartao_id == cartao_id, Produto.data_vencimento == vencimento
        )
    ]
    return marcar_pagos(session, ids, pago)


def renovar_serie(session, serie_id: str, meses: int = MESES_FIXO) -> int:
    """
    Estende um gasto/receita fixa por mais `meses` meses, a partir do último
    lançamento da série (mesmo nome, valor, categoria e prioridade).
    """
    from core.models import Produto

    ultimo = (
        session.query(Produto)
        .filter(Produto.serie_id == serie_id)
        .order_by(Produto.data_vencimento.desc(), Produto.id.desc())
        .first()
    )
    if ultimo is None or not ultimo.recorrente:
        return 0

    # Conta os meses a partir do PRIMEIRO lançamento, para o dia não "encolher"
    # (31/01 -> 28/02 -> 28/03...): fevereiro limita só o próprio fevereiro.
    primeiro = (
        session.query(Produto.data_vencimento)
        .filter(Produto.serie_id == serie_id)
        .order_by(Produto.data_vencimento.asc())
        .first()[0]
    )
    deslocamento = (
        (ultimo.data_vencimento.year - primeiro.year) * 12
        + ultimo.data_vencimento.month - primeiro.month
    )

    try:
        cartao = None
        if ultimo.cartao_id is not None:
            from core.cartoes import vencimento_da_parcela
            from core.models import Cartao

            cartao = session.get(Cartao, ultimo.cartao_id)
            base_compra = (
                session.query(Produto.data_compra)
                .filter(Produto.serie_id == serie_id)
                .order_by(Produto.data_compra.asc())
                .first()[0]
            )
            desloc_compra = (
                (ultimo.data_compra.year - base_compra.year) * 12
                + ultimo.data_compra.month - base_compra.month
            )

        for i in range(1, meses + 1):
            venc, compra = adicionar_meses(primeiro, deslocamento + i), None
            if cartao is not None:
                compra = adicionar_meses(base_compra, desloc_compra + i)
                venc = vencimento_da_parcela(compra, cartao.dia_fechamento, cartao.dia_vencimento)
            session.add(Produto(
                titulo=ultimo.titulo,
                preco=ultimo.preco,
                data_vencimento=venc,
                data_compra=compra,
                cartao_id=ultimo.cartao_id,
                categoria=ultimo.categoria,
                sub_categoria=ultimo.sub_categoria,
                tipo=ultimo.tipo,
                pago=False,
                serie_id=serie_id,
                recorrente=True,
            ))
        session.commit()
    except Exception:
        session.rollback()
        raise
    return meses


# ----------------------------------------------------------------------
# Exclusão (com séries)
# ----------------------------------------------------------------------

ESCOPO_SO_ESTE = "so_este"
ESCOPO_ESTE_E_PROXIMOS = "este_e_proximos"
ESCOPO_SERIE = "serie"


def ids_para_excluir(alvo, irmaos, escopo: str) -> list:
    """
    Regra pura: quais ids apagar. `alvo` e cada item de `irmaos` têm
    .id e .data_vencimento; `irmaos` são todos os lançamentos da série
    (inclusive o alvo).
    """
    if escopo == ESCOPO_SO_ESTE or not getattr(alvo, "serie_id", None):
        return [alvo.id]
    if escopo == ESCOPO_SERIE:
        return sorted(i.id for i in irmaos)
    if escopo == ESCOPO_ESTE_E_PROXIMOS:
        return sorted(
            i.id for i in irmaos
            if i.id == alvo.id
            or (i.data_vencimento or date.min) >= (alvo.data_vencimento or date.min)
        )
    raise ValueError(f"escopo desconhecido: {escopo!r}")


def excluir_lancamento(session, lancamento_id: int, escopo: str = ESCOPO_SO_ESTE) -> int:
    """Apaga o lançamento (ou parte da série). Faz commit; devolve quantos apagou."""
    from core.models import Produto

    alvo = session.get(Produto, lancamento_id)
    if alvo is None:
        return 0

    irmaos = (
        session.query(Produto).filter(Produto.serie_id == alvo.serie_id).all()
        if alvo.serie_id else [alvo]
    )
    ids = ids_para_excluir(alvo, irmaos, escopo)

    try:
        for item in irmaos:
            if item.id in ids:
                session.delete(item)
        session.commit()
    except Exception:
        session.rollback()
        raise

    return len(ids)
