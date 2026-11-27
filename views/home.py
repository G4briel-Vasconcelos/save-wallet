import flet as ft

from core.models import Produto
from core.utils import CORES_SUBCATEGORIAS, SUBCATEGORIAS, formatar_moeda


def home_view(page, session):
    saldo = Produto.calcular_saldo_atual(session)

    async def abrir_extrato(e):
        await page.push_route("/gastos")

    def criar_legenda(cor, texto):
        return ft.Row(
            [
                ft.Container(width=10, height=10, bgcolor=cor, border_radius=5),
                ft.Text(texto, size=14, weight="w500"),
            ],
            spacing=5,
            tight=True,
        )

    cabecalho = ft.Container(
        bgcolor=ft.Colors.RED_ACCENT_700,
        height=300,
        content=ft.SafeArea(
            content=ft.Container(
                padding=10,
                content=ft.Column(
                    [
                        ft.Text("Save Wallet", color="white", size=22, weight="bold"),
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
                                        formatar_moeda(saldo),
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
                                        on_click=abrir_extrato,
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

    titulo = ft.Container(
        padding=20,
        content=ft.Column(
            [
                ft.Text("Dashboard", size=18, weight="bold"),
                ft.Text("Controle de Gastos", size=14, color=ft.Colors.GREY_600),
            ],
            spacing=2,
        ),
    )

    legendas = ft.Container(
        width=page.width,
        padding=20,
        content=ft.Row(
            [criar_legenda(CORES_SUBCATEGORIAS[nome], nome) for nome in SUBCATEGORIAS],
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
            spacing=20,
            run_spacing=10,
            expand=True,
        ),
    )

    return ft.Column(
        [
            cabecalho,
            titulo,
            legendas,
            ft.Container(
                height=200,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("Gráfico em Desenvolvimento", color="grey700"),
            ),
        ],
        spacing=0,
        scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )
