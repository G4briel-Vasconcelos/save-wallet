from sqlalchemy import Column, Integer, String, Float,Boolean, Date
from sqlalchemy.orm import declarative_base
from sqlalchemy import func
import flet as ft


Base = declarative_base()

class Produto(Base):
    __tablename__ = "Produto"
    id = Column(Integer, primary_key=True, autoincrement=True)
    titulo = Column(String)
    preco = Column(Float)
    data_vencimento = Column(Date)
    categoria = Column(String)
    sub_categoria = Column(String)
    tipo = Column(String)
    pago = Column(Boolean, default=False)

    @classmethod
    def calcular_saldo_atual(cls, session):
        todos =  session.query(cls).all()
        total = 0.0

        for item in todos:
            if item.preco > 0:
                total += item.preco

            else:
                if item.pago:
                    total += item.preco
        
        return total
        receitas = session.query(func.sum(cls.preco)).filter(
            cls.tipo == "Receita"
        ).scalar() or 0.0
        despesas_pagas = session.query(func.sum(cls.preco)).filter(
            cls.tipo == "Despesa", cls.pago == True
        ).scalar() or 0.0
        return receitas + despesas_pagas
    
    
    @classmethod
    def saldo_pago(cls, session):
        resultado = session.query(func.sum(cls.preco)).filter(
            cls.pago == True,
            cls.tipo == "Despesa"
        
        ).scalar()
        return resultado or 0.00
    
    @classmethod
    def saldo_nao_pago(cls,session):
        resultado = session.query(func.sum(cls.preco)).filter(
            cls.pago == False,
            cls.tipo == "Despesa"
        ).scalar()

        return resultado or 0.00
    
    @classmethod
    def saldo_receitas(cls, session):
        resultado = session.query(func.sum(cls.preco)).filter(
            cls.tipo == "Receita"
        ).scalar()

        return resultado or 0.00

    @property
    def icone_nome(self):
        
        categoria_limpa = self.categoria.lower() if self.categoria else ""
        
        mapeamento = {
            "alimentação": ft.Icons.RESTAURANT,
            "transporte": ft.Icons.DIRECTIONS_CAR,
            "casa": ft.Icons.HOME,
            "saúde": ft.Icons.MEDICAL_SERVICES,
            "educação": ft.Icons.SCHOOL,
            "lazer": ft.Icons.AIRPLANEMODE_ACTIVE
        }

        return mapeamento.get(categoria_limpa, ft.Icons.HELP_OUTLINE)
    
    @property
    def icone_cor(self):

        icone_limpo = self.tipo.strip() if self.tipo else ""

        mapeamento = {
            "Despesa": ft.Colors.RED_ACCENT_700,
            "Receita": ft.Colors.GREEN_ACCENT_700
        }    
    
        return mapeamento.get(icone_limpo, ft.Colors.GREY_400)