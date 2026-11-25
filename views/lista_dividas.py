import flet as ft
from core.models import Produto
from componets.components import Divida

def lista_divida(page, session):
    
    divida_list = ft.ListView(
    expand=True, 
    spacing=10, 
    padding=10
    )

    divida_list = ft.ListView(expand=True, spacing=10, padding=10)
    texto_total = ft.Text("Total: R$ 0.00", size=20)
    
    def atualizar_total():
        saldo = Produto.calcular_saldo_atual(session)
        texto_total.value = f"Total: R$ {saldo:.2f}".replace(",", "X").replace(".", ",").replace("x", ".")
        texto_total.weight = "bold"

    def criar_card_divida(produto):
        return ft.Container(
            content=Divida(
                produto,
                session,
                carregar_dividas,
                atualizar_total,
                page
            ),
            on_click=lambda _: page.go(f"/detalhes/{produto.id}"),
            ink=True,
            bgcolor=ft.Colors.WHITE,
            padding=20,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
                offset=ft.Offset(0, 4)
            ),
        )
    
    def carregar_dados(filtro_query=None):
        divida_list.controls.clear()
        query = session.query(Produto)

        if filtro_query is not None:
            query = query.filter(filtro_query)

        for p in query.all():
            divida_list.controls.append(criar_card_divida(p))
        
        atualizar_total()
        page.update()

    def filtrar_pago(e): carregar_dados((Produto.tipo == "Despesa") & (Produto.pago == True))
    def filtrar_nao_pago(e): carregar_dados((Produto.tipo == "Despesa") & (Produto.pago == False))
    def filtrar_receitas(e): carregar_dados((Produto.tipo == "Receita"))
    def carregar_dividas(e=None): carregar_dados()

    #BOTOES DE FILTRO
    filtros_row = ft.Row([
    ft.ElevatedButton("Quitado", on_click=filtrar_pago, bgcolor=ft.Colors.RED_ACCENT_700, color="white"),
    ft.ElevatedButton("Pendente",on_click=filtrar_nao_pago, bgcolor=ft.Colors.RED_ACCENT_700, color="white"),
    ft.ElevatedButton("Receitas", on_click=filtrar_receitas, bgcolor=ft.Colors.GREEN_ACCENT_700, color="white"),
    ft.IconButton(icon=ft.Icons.REFRESH, on_click=carregar_dividas)
    ], scroll=ft.ScrollMode.AUTO)

    layout = ft.Column([
        texto_total,
        filtros_row,
        divida_list,
    ], spacing=10, expand=True)

    carregar_dividas()

    return layout


