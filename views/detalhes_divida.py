import flet as ft
from core.models import Produto

def detalhes_view(page: ft.Page, session, produto_id: int):
    produto = session.query(Produto).filter(Produto.id == int(produto_id)).first()

    def excluir_registro(e):
        session.delete(produto)
        session.commit()
        page.go("/gastos")

    def voltar(e):
        page.go("/gastos")
    
    cor_tema = ft.Colors.GREEN_ACCENT_700 if produto.tipo == "Receita" else ft.Colors.RED_ACCENT_700

    conteudo_topo = ft.Column([
        ft.Icon(
            produto.icone_nome,
            size=60,
            color=cor_tema
        ),
        ft.Text(
            f"{produto.titulo}", 
            size=28, 
            weight="bold",
            text_align=ft.TextAlign.CENTER
            ),
        ft.Text(
            f"R$ {produto.preco:.2f}", 
            size=22, 
            weight="bold", 
            color=cor_tema
        ),

        ft.Divider(height=20, color=ft.Colors.GREY_200),
        
        ft.Column([
            ft.Text(f"Categoria: {produto.categoria}", size=16, weight="w500"),
            ft.Text(f"Tipo: {produto.tipo}", size=16, weight="w500"),
            ft.Text(f"Status: {'Pago' if produto.pago else 'pendente'}", size=16, weight="w500"),
            ft.Text(
                f"Vencimento: {produto.data_vencimento.strftime('%d/%m/%Y') if produto.data_vencimento else 'Sem data'}",
                size=16,
                weight="w500"
            ),
        ], horizontal_alignment=ft.CrossAxisAlignment.START, spacing=10)

    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10)

    botao_excluir= ft.Row([
        ft.ElevatedButton(
            "Excluir Transação",
            icon=ft.Icons.DELETE,
            bgcolor=ft.Colors.RED_ACCENT_700,
            color="white",
            on_click=excluir_registro,
            height=50,
            width=250
        )
    ], alignment=ft.MainAxisAlignment.CENTER)

    espacador = ft.Container(expand=True)

    layout_principal = ft.Column([
        conteudo_topo,
        espacador,
        botao_excluir
    ], expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    return ft.View(
        route=f"/detalhes/{produto_id}",
        padding=0,
        controls=[
            ft.AppBar(
                title=ft.Text("Detalhes", weight="bold", color="white"),
                bgcolor=ft.Colors.RED_ACCENT_700,
                center_title=True,
                leading=ft.IconButton(ft.Icons.ARROW_BACK, icon_color="white", on_click=voltar),
            ),
            ft.Container(content=layout_principal, padding=30, expand=True)
        ]
    )