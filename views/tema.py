"""
Ícones, cores e tema claro/escuro (camada de tela).

Ficam aqui, e não em core/models.py, para o domínio e o banco não
dependerem do Flet.
"""

import flet as ft

from core.aparencia import TEMA_ESCURO, TEMA_SISTEMA
from core.utils import TIPO_DESPESA, TIPO_RECEITA

# ---------------------------------------------------------------------------
# Modo escuro
#
# As telas usam os nomes abaixo em vez de cores fixas. Eles são "papéis" do
# tema do Flet (Material 3): o Flutter troca a cor sozinho quando o modo muda,
# sem precisar redesenhar a tela. Os valores de cada modo estão em
# TEMA_CLARO_DO_APP e TEMA_ESCURO_DO_APP, logo abaixo.
# ---------------------------------------------------------------------------

COR_TEMA = ft.Colors.RED_ACCENT_700  # barra do topo e botões principais (igual nos dois modos)
COR_FUNDO = ft.Colors.SURFACE  # fundo das telas
COR_CARTAO = ft.Colors.SURFACE_CONTAINER_LOWEST  # cards
COR_TEXTO = ft.Colors.ON_SURFACE
COR_TEXTO_SUAVE = ft.Colors.ON_SURFACE_VARIANT  # textos de apoio (era cinza 600/700)
COR_ICONE_SUAVE = ft.Colors.with_opacity(0.45, ft.Colors.ON_SURFACE)  # setinhas ">" e ícones apagados
COR_DIVISOR = ft.Colors.OUTLINE_VARIANT
COR_TRILHA = ft.Colors.SURFACE_CONTAINER_HIGHEST  # fundo das barras de progresso e chips desligados
COR_POSITIVO = ft.Colors.TERTIARY  # verde: receitas, "tudo certo"
COR_NEGATIVO = ft.Colors.ERROR  # vermelho: despesas, atrasos, erros
COR_SOMBRA = ft.Colors.with_opacity(0.05, ft.Colors.BLACK)

TEMA_CLARO_DO_APP = ft.Theme(
    color_scheme=ft.ColorScheme(
        surface="#FAFAFA",  # = GREY_50, o fundo que as telas já usavam
        surface_container_lowest="#FFFFFF",  # cards brancos
        on_surface="#1C1B1F",
        on_surface_variant="#757575",  # = GREY_600
        outline_variant="#E0E0E0",
        surface_container_highest="#EEEEEE",  # = GREY_200
        error="#D32F2F",  # = RED_700
        tertiary="#388E3C",  # = GREEN_700
    ),
)

TEMA_ESCURO_DO_APP = ft.Theme(
    color_scheme=ft.ColorScheme(
        surface="#121212",
        surface_container_lowest="#1E1E1E",  # cards um pouco mais claros que o fundo
        surface_container_low="#1A1A1A",
        surface_container="#222222",
        surface_container_high="#2A2A2A",
        surface_container_highest="#333333",
        on_surface="#ECECEC",
        on_surface_variant="#B0B0B0",
        outline_variant="#3A3A3A",
        error="#EF5350",  # = RED_400, legível no fundo escuro
        on_error="#000000",
        tertiary="#66BB6A",  # = GREEN_400
        on_tertiary="#000000",
    ),
)


def modo_do_flet(tema):
    """Traduz a escolha salva ("claro", "escuro", "sistema") para o Flet."""
    if tema == TEMA_ESCURO:
        return ft.ThemeMode.DARK
    if tema == TEMA_SISTEMA:
        return ft.ThemeMode.SYSTEM
    return ft.ThemeMode.LIGHT


def aplicar_tema(page, tema):
    """Liga os dois temas na página e escolhe o modo. Não chama page.update()."""
    page.theme = TEMA_CLARO_DO_APP
    page.dark_theme = TEMA_ESCURO_DO_APP
    page.theme_mode = modo_do_flet(tema)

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
