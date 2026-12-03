import flet as ft

ROTAS = ["/", "/calendario", "/dividas", "/gastos", "/graficos"]


def criar_barra_nav(page, indice_ativo=0):
    async def mudar_aba(e):
        await page.push_route(ROTAS[e.control.selected_index])

    return ft.NavigationBar(
        selected_index=indice_ativo,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.HOME, label="Home"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH, label="Calendário"),
            ft.NavigationBarDestination(icon=ft.Icons.ADD_CIRCLE_OUTLINE, label="Adicionar"),  # uma palavra: "Nova Transação" quebrava em 2 linhas
            ft.NavigationBarDestination(icon=ft.Icons.ACCOUNT_BALANCE_WALLET, label="Gastos"),
            ft.NavigationBarDestination(icon=ft.Icons.INSERT_CHART_OUTLINED, label="Gráficos"),
        ],
        on_change=mudar_aba,
    )
