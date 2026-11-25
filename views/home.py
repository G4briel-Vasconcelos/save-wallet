import flet as ft
from core.models import Produto



def home_view(page, session, indice_ativo=0):

    saldo = Produto.calcular_saldo_atual(session)
    
    def criar_legendas(cor, texto):
        return ft.Row([
            ft.Container(width=10, height=10, bgcolor=cor, border_radius=5),
            ft.Text(texto, size=14, weight="w500")
        ], spacing=5, tight=True)
        
    def cabecalho_home(session):
        return ft.Container(
            bgcolor=ft.Colors.RED_ACCENT_700,
            height=300,
            content=ft.SafeArea(
                content=ft.Container(
                    padding=10,
                    content=ft.Column(
                        [
                            ft.Text(
                                "Save Wallet",
                                color="white",
                                size=22,
                                weight="bold",
                            ),

                            ft.Divider(height=20, color="transparent"),

                            ft.Container(
                                width=float("inf"),
                                alignment=ft.Alignment.CENTER,
                                content=ft.Column(
                                    [
                                        ft.Text(
                                            "Saldo Restante",
                                            color=ft.Colors.WHITE,
                                            size=18,
                                            weight="bold",
                                        ),

                                        ft.Text(
                                            f"R$ {saldo:.2f}".replace(",", "x").replace(".", ",").replace("x", "."),
                                            color="white",
                                            size=36,
                                            weight="bold",
                                        ),

                                        ft.TextButton(
                                            content=ft.Text(
                                                "Acessar Extrato",
                                                color="white",
                                                weight="bold",
                                            ),
                                            on_click=lambda _: print("Extrato")
                                        ),
                                    ],
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    spacing=5,
                                ),
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.START,
                    ),
                )
            ),
        )
    

    def mudar_aba(e):
        print(f"Clique detectado! Índice: {e.control.selected_index}")
        opcoes = {
            0: "/",
            1: "/calendario",
            2: "/dividas",
            3: "/gastos",
            4: "/graficos"
        }

        rota = opcoes.get(e.control.selected_index)
        print(f"Rota destino: {rota}") # ADICIONE ISSO

        if rota:
            print(f"Navegando para {rota} via page.go")
            page.go(rota)
            
            

    barra_nav = ft.NavigationBar(
        selected_index=indice_ativo,
        destinations =[
            ft.NavigationBarDestination(icon=ft.Icons.HOME, label="Home"),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_MONTH, label="Calendario"),
            ft.NavigationBarDestination(icon=ft.Icons.ADD, label="Nova Divida"),
            ft.NavigationBarDestination(icon=ft.Icons.ACCOUNT_BALANCE_WALLET, label="Gastos"),
            ft.NavigationBarDestination(icon=ft.Icons.INSERT_CHART_OUTLINED, label="Graficos")
        ],
        on_change=mudar_aba
    )

    
    top_container = ft.Container(
        padding=20,
        content=ft.Column([
            ft.Text("Dashboard", size=18, weight="bold"),
            ft.Text("Controle de Gastos", size=14, color=ft.Colors.GREY_600),
        ], spacing=2)
    )
        
    legendas_container = ft.Container(
        width=page.width ,
        padding=20,
        

        content=ft.Row([
            criar_legendas(ft.Colors.GREEN, "Essencial"),
            criar_legendas(ft.Colors.RED_ACCENT_700, "Não Essencial"),
            criar_legendas(ft.Colors.YELLOW_ACCENT_700, "investimentos"),
            #criar_legendas(ft.Colors.PURPLE, "Reserva"),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        wrap=True,
        spacing=20,
        run_spacing=10,
        expand=True
        )
    )
        

    layout = ft.Column([
        cabecalho_home(session),
        top_container,
        legendas_container,
        ft.Container(height=200, alignment=ft.Alignment.CENTER, content=ft.Text("Gráfico em Desenvolvimento", color="grey700"))

    ],
    spacing=0,
    scroll=ft.ScrollMode.AUTO,
    horizontal_alignment=ft.CrossAxisAlignment.CENTER
    )
        

    return layout, barra_nav