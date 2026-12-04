"""
Tela do tutorial de primeiro acesso (/tutorial).

Aparece sozinha na primeira vez que o app abre e pode ser vista de novo
pelo ícone de ajuda (?) no alto da tela inicial.
"""

import flet as ft

from core.tutorial import PASSOS, marcar_tutorial_visto
from views.comum import COR_TEMA, cartao
from views.tema import COR_FUNDO, COR_TEXTO_SUAVE, COR_DIVISOR


def tutorial_view(page, session):
    atual = {"indice": 0}

    icone = ft.Icon(ft.Icons.INFO_OUTLINE, size=56, color=COR_TEMA)
    titulo = ft.Text(size=20, weight="bold", text_align=ft.TextAlign.CENTER)
    texto = ft.Text(size=14, color=COR_TEXTO_SUAVE, text_align=ft.TextAlign.CENTER)
    pontos = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6)
    contador = ft.Text(size=12, color=COR_TEXTO_SUAVE)

    async def concluir(e):
        try:
            marcar_tutorial_visto(session)
        finally:
            await page.push_route("/")

    def mostrar_passo():
        i = atual["indice"]
        nome_icone, txt_titulo, txt_texto = PASSOS[i]
        icone.icon = getattr(ft.Icons, nome_icone, ft.Icons.INFO_OUTLINE)
        titulo.value = txt_titulo
        texto.value = txt_texto
        contador.value = f"{i + 1} de {len(PASSOS)}"
        pontos.controls = [
            ft.Container(
                width=22 if j == i else 8,
                height=8,
                border_radius=4,
                bgcolor=COR_TEMA if j == i else COR_DIVISOR,
            )
            for j in range(len(PASSOS))
        ]
        ultimo = i == len(PASSOS) - 1
        botao_proximo.content = "Começar" if ultimo else "Próximo"
        botao_pular.visible = not ultimo
        botao_voltar.disabled = i == 0
        botao_voltar.icon_color = COR_DIVISOR if i == 0 else COR_TEMA

    async def proximo(e):
        if atual["indice"] >= len(PASSOS) - 1:
            await concluir(e)
            return
        atual["indice"] += 1
        mostrar_passo()
        page.update()

    def anterior(e):
        if atual["indice"] > 0:
            atual["indice"] -= 1
            mostrar_passo()
            page.update()

    botao_pular = ft.TextButton(
        content="Pular",
        style=ft.ButtonStyle(color=COR_TEXTO_SUAVE),
        on_click=concluir,
    )
    botao_voltar = ft.IconButton(
        ft.Icons.ARROW_BACK,
        icon_color=COR_TEMA,
        tooltip="Anterior",
        on_click=anterior,
    )
    botao_proximo = ft.Button(
        content="Próximo",
        bgcolor=COR_TEMA,
        color="white",
        on_click=proximo,
    )

    mostrar_passo()

    conteudo = ft.Column(
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Row([botao_pular], alignment=ft.MainAxisAlignment.END),
            ft.Container(expand=True),
            cartao(
                ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=14,
                    controls=[
                        ft.Container(
                            content=icone,
                            width=96,
                            height=96,
                            border_radius=48,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=ft.Colors.with_opacity(0.10, COR_TEMA),
                        ),
                        titulo,
                        texto,
                    ],
                ),
                padding=24,
            ),
            ft.Container(expand=True),
            pontos,
            contador,
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[botao_voltar, botao_proximo],
            ),
        ],
    )

    return ft.View(
        route="/tutorial",
        padding=0,
        bgcolor=COR_FUNDO,
        appbar=ft.AppBar(
            title=ft.Text("Bem-vindo ao Save Wallet", weight="bold"),
            center_title=True,
            bgcolor=COR_TEMA,
            color="white",
            automatically_imply_leading=False,
        ),
        controls=[ft.Container(content=conteudo, padding=16, expand=True)],
    )
