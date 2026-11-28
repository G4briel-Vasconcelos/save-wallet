from datetime import date

import flet as ft
from sqlalchemy import Boolean, Column, Date, Float, Integer, String, event, func

from core.database import Base

TIPO_DESPESA = "Despesa"
TIPO_RECEITA = "Receita"

ICONES_CATEGORIAS = {
    # despesas
    "alimentação": ft.Icons.RESTAURANT,
    "transporte": ft.Icons.DIRECTIONS_CAR,
    "casa": ft.Icons.HOME,
    "saúde": ft.Icons.MEDICAL_SERVICES,
    "educação": ft.Icons.SCHOOL,
    "lazer": ft.Icons.AIRPLANEMODE_ACTIVE,
    # receitas
    "salário": ft.Icons.PAYMENTS,
    "renda extra": ft.Icons.ATTACH_MONEY,
}


def icone_da_categoria(categoria):
    """Devolve o ícone da categoria (ou um ponto de interrogação se não existir)."""
    return ICONES_CATEGORIAS.get((categoria or "").strip().lower(), ft.Icons.HELP_OUTLINE)


class Produto(Base):
    __tablename__ = "Produto"

    id = Column(Integer, primary_key=True, autoincrement=True)
    titulo = Column(String)
    preco = Column(Float)  # despesa = negativo, receita = positivo
    data_vencimento = Column(Date)
    categoria = Column(String)
    sub_categoria = Column(String)
    tipo = Column(String)
    pago = Column(Boolean, default=False)

    @property
    def eh_despesa(self):
        return self.tipo == TIPO_DESPESA

    @classmethod
    def calcular_saldo_atual(cls, session):
        """
        Receitas contam a partir da data de recebimento (as futuras ainda não
        entraram no saldo); despesas só contam depois de pagas.
        """
        hoje = date.today()
        total = session.query(func.sum(cls.preco)).filter(
            ((cls.tipo == TIPO_RECEITA) & (cls.data_vencimento <= hoje))
            | ((cls.tipo == TIPO_DESPESA) & (cls.pago.is_(True)))
        ).scalar()
        return total or 0.0

    @classmethod
    def saldo_pago(cls, session):
        resultado = session.query(func.sum(cls.preco)).filter(
            cls.pago.is_(True),
            cls.tipo == TIPO_DESPESA,
        ).scalar()
        return resultado or 0.0

    @classmethod
    def saldo_nao_pago(cls, session):
        resultado = session.query(func.sum(cls.preco)).filter(
            cls.pago.is_(False),
            cls.tipo == TIPO_DESPESA,
        ).scalar()
        return resultado or 0.0

    @classmethod
    def saldo_receitas(cls, session):
        resultado = session.query(func.sum(cls.preco)).filter(
            cls.tipo == TIPO_RECEITA
        ).scalar()
        return resultado or 0.0

    @property
    def icone_nome(self):
        return icone_da_categoria(self.categoria)

    @property
    def icone_cor(self):
        tipo_limpo = self.tipo.strip() if self.tipo else ""

        mapeamento = {
            TIPO_DESPESA: ft.Colors.RED_ACCENT_700,
            TIPO_RECEITA: ft.Colors.GREEN_ACCENT_700,
        }

        return mapeamento.get(tipo_limpo, ft.Colors.GREY_400)


@event.listens_for(Produto, "before_insert")
@event.listens_for(Produto, "before_update")
def _garantir_sinal_do_valor(mapper, connection, produto):
    """Mantém o sinal do preço coerente com o tipo, mesmo que alguma tela erre."""
    if produto.preco is None:
        return

    if produto.tipo == TIPO_DESPESA:
        produto.preco = -abs(produto.preco)
    elif produto.tipo == TIPO_RECEITA:
        produto.preco = abs(produto.preco)
