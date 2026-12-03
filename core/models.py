import flet as ft
from sqlalchemy import Boolean, Column, Date, Float, Integer, String, event

from core.database import Base
from core.utils import TIPO_DESPESA, TIPO_RECEITA  # noqa: F401 (reexportados)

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
        Mantido por compatibilidade. A regra vive em core/financeiro.py,
        que é a fonte única dos números do app.
        """
        from core import financeiro

        return float(financeiro.saldo_em_caixa(session))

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


class Configuracao(Base):
    """Pares chave/valor do app (ex.: o saldo inicial). Tabela nova: o create_all a cria."""

    __tablename__ = "configuracao"

    chave = Column(String, primary_key=True)
    valor = Column(String)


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
