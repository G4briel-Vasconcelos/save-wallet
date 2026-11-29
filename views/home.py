import flet as ft

from core import financeiro
from core.utils import CORES_SUBCATEGORIAS, SUBCATEGORIAS, formatar_moeda


def _plural(quantidade, singular, plural):
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def home_view(page, session):
    # O saldo é o dinheiro em caixa; os vencimentos têm aviso próprio, abaixo do cabeçalho.
    saldo = financeiro.saldo_em_caixa(session)
    alertas = financeiro.alertas_de_vencimento(session)

    async def abrir_calendario(e):
        await page.push_route("/calendario")

    def criar_aviso_vencimentos():
        """Card discreto: só aparece quando há conta vencida ou perto de vencer."""
        if not alertas.tem_alertas:
            return None

        partes = []

        if alertas.vencidas.quantidade:
            partes.append(_plural(alertas.vencidas.quantidade, "vencida", "vencidas"))
        if alertas.vencem_hoje.quantidade:
            n = alertas.vencem_hoje.quantidade
            partes.append("1 vence hoje" if n == 1 else f"{n} vencem hoje")
        if alertas.vencem_em_breve.quantidade:
            partes.append(
                f"{alertas.vencem_em_breve.quantidade} em até {alertas.dias_antecedencia} dias"
            )

        # Vermelho se já há conta vencida; âmbar se ainda é só um aviso.
        cor = ft.Colors.RED_700 if alertas.vencidas.quantidade else ft.Colors.AMBER_800

        return ft.Container(
            padding=16,
            content=ft.Container(
                padding=12,
                border_radius=12,
                ink=True,
                bgcolor=ft.Colors.with_opacity(0.10, cor),
                border=ft.Border.all(1, ft.Colors.with_opacity(0.4, cor)),
                on_click=abrir_calendario,
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.NOTIFICATIONS_ACTIVE_OUTLINED, color=cor, size=22),
                        ft.Column(
                            [
                                ft.Text("Contas para ficar de olho", size=13, weight="bold", color=cor),
                                ft.Text("  •  ".join(partes), size=12, color=ft.Colors.GREY_800),
                            ],
                            expand=True,
                            spacing=2,
                        ),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, color=cor),
                    ],
                    spacing=10,
                ),
            ),
        )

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

    aviso = criar_aviso_vencimentos()

    return ft.Column(
        [
            cabecalho,
            *([aviso] if aviso else []),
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
