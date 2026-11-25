import flet as ft
from sqlalchemy import Boolean, Column, Date, Float, Integer, String, event, func

from core.database import Base

TIPO_DESPESA = "Despesa"
TIPO_RECEITA = "Receita"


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
        """Receitas contam sempre; despesas só depois de pagas."""
        total = session.query(func.sum(cls.preco)).filter(
            (cls.tipo == TIPO_RECEITA) | (cls.pago.is_(True))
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
        categoria_limpa = self.categoria.lower() if self.categoria else ""

        mapeamento = {
            "alimentação": ft.Icons.RESTAURANT,
            "transporte": ft.Icons.DIRECTIONS_CAR,
            "casa": ft.Icons.HOME,
            "saúde": ft.Icons.MEDICAL_SERVICES,
            "educação": ft.Icons.SCHOOL,
            "lazer": ft.Icons.AIRPLANEMODE_ACTIVE,
        }

        return mapeamento.get(categoria_limpa, ft.Icons.HELP_OUTLINE)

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
