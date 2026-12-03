from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String, event
from sqlalchemy.types import TypeDecorator

from core.database import Base
from core.utils import TIPO_DESPESA, TIPO_RECEITA  # noqa: F401 (reexportados)

CENTAVOS = Decimal("0.01")


class Centavos(TypeDecorator):
    """
    Dinheiro guardado como INTEIRO em centavos (R$ 12,34 -> 1234) e lido
    como Decimal. Assim o banco nunca guarda 35.099999999.
    """

    impl = Integer
    cache_ok = True

    def process_bind_param(self, valor, dialect):
        if valor is None:
            return None
        decimal = Decimal(str(valor)).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
        return int(decimal * 100)

    def process_result_value(self, valor, dialect):
        if valor is None:
            return None
        return (Decimal(valor) / 100).quantize(CENTAVOS)


class Produto(Base):
    """Uma transação (despesa ou receita). O nome da tabela ficou por compatibilidade."""

    __tablename__ = "Produto"

    id = Column(Integer, primary_key=True, autoincrement=True)
    titulo = Column(String)
    # Coluna "valor_centavos" no banco; no código continua `preco` (Decimal):
    # despesa = negativo, receita = positivo.
    preco = Column("valor_centavos", Centavos)
    data_vencimento = Column(Date)  # despesa: vencimento | receita: data prevista
    categoria = Column(String)
    sub_categoria = Column(String)
    tipo = Column(String)
    # Despesa: paga. Receita: recebida (confirmada pela pessoa).
    pago = Column(Boolean, default=False)
    data_pagamento = Column(Date)  # quando foi paga/recebida (preenchida automaticamente)

    # Parcelas e lançamentos fixos criados juntos compartilham o mesmo serie_id.
    serie_id = Column(String, index=True)
    parcela_numero = Column(Integer)  # só em parcelas: 2 de "(2/10)"
    parcela_total = Column(Integer)   # só em parcelas: 10 de "(2/10)"
    recorrente = Column(Boolean, default=False)  # gasto/receita fixa

    # Compra no cartão: data_vencimento = vencimento da fatura; data_compra = dia da compra.
    cartao_id = Column(Integer, ForeignKey("cartao.id"), index=True)
    data_compra = Column(Date)

    # Dinheiro guardado numa meta (despesa) ou resgatado dela (receita).
    meta_id = Column(Integer, ForeignKey("meta.id"), index=True)

    @property
    def eh_despesa(self):
        return self.tipo == TIPO_DESPESA


class Cartao(Base):
    """Cartão de crédito: as compras caem na fatura pelo dia de fechamento."""

    __tablename__ = "cartao"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String, nullable=False)
    dia_fechamento = Column(Integer, nullable=False)
    dia_vencimento = Column(Integer, nullable=False)
    limite = Column("limite_centavos", Centavos)  # opcional
    ativo = Column(Boolean, default=True)


class Meta(Base):
    """Meta de economia. tipo: "objetivo" (valor e prazo) ou "reserva" (de emergência)."""

    __tablename__ = "meta"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nome = Column(String, nullable=False)
    tipo = Column(String, nullable=False, default="objetivo")
    valor_alvo = Column("valor_alvo_centavos", Centavos)  # reserva: vazio = calculado
    prazo = Column(Date)
    meses_reserva = Column(Integer)  # só reserva: quantos meses de custo essencial
    ativa = Column(Boolean, default=True)


class Configuracao(Base):
    """Pares chave/valor do app (ex.: o saldo inicial e a versão do esquema)."""

    __tablename__ = "configuracao"

    chave = Column(String, primary_key=True)
    valor = Column(String)


@event.listens_for(Produto, "before_insert")
@event.listens_for(Produto, "before_update")
def _manter_coerencia(mapper, connection, produto):
    """
    Regras que valem para qualquer tela:
      - `pago` nunca vazio (None vira False);
      - sinal do preço segue o tipo (despesa negativa, receita positiva);
      - data_pagamento é preenchida com hoje ao marcar como pago/recebido
        e apagada ao desmarcar.
    """
    if produto.pago is None:
        produto.pago = False

    if produto.pago and produto.data_pagamento is None:
        produto.data_pagamento = date.today()
    elif not produto.pago:
        produto.data_pagamento = None

    if produto.preco is None:
        return

    preco = Decimal(str(produto.preco))
    if produto.tipo == TIPO_DESPESA:
        produto.preco = -abs(preco)
    elif produto.tipo == TIPO_RECEITA:
        produto.preco = abs(preco)
