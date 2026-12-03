"""
Ícones e cores das transações (camada de tela).

Ficam aqui, e não em core/models.py, para o domínio e o banco não
dependerem do Flet.
"""

import flet as ft

from core.utils import TIPO_DESPESA, TIPO_RECEITA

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
    # fatura do cartão (agrupada)
    "cartão": ft.Icons.CREDIT_CARD,
    # dinheiro guardado em metas
    "investimentos": ft.Icons.SAVINGS,
}

CORES_TIPO = {
    TIPO_DESPESA: ft.Colors.RED_ACCENT_700,
    TIPO_RECEITA: ft.Colors.GREEN_ACCENT_700,
}


def icone_da_categoria(categoria):
    """Devolve o ícone da categoria (ou um ponto de interrogação se não existir)."""
    return ICONES_CATEGORIAS.get((categoria or "").strip().lower(), ft.Icons.HELP_OUTLINE)


def cor_do_tipo(tipo):
    """Vermelho para despesa, verde para receita, cinza se o tipo for desconhecido."""
    return CORES_TIPO.get((tipo or "").strip(), ft.Colors.GREY_400)
