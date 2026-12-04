"""Peças de tela repetidas: card branco com sombra e tela com seta de voltar."""

import flet as ft
from views.tema import COR_TEMA, COR_FUNDO, COR_CARTAO, COR_TEXTO_SUAVE, COR_SOMBRA



def sombra():
    return ft.BoxShadow(
        blur_radius=10,
        color=COR_SOMBRA,
        offset=ft.Offset(0, 4),
    )


def cartao(conteudo, padding=14):
    return ft.Container(
        content=conteudo,
        bgcolor=COR_CARTAO,
        padding=padding,
        border_radius=15,
        shadow=sombra(),
    )


def titulo_secao(texto, subtitulo=None):
    controles = [ft.Text(texto, size=16, weight="bold")]
    if subtitulo:
        controles.append(ft.Text(subtitulo, size=12, color=COR_TEXTO_SUAVE))
    return ft.Column(controles, spacing=2)


def tela_com_voltar(page, rota, titulo, conteudo, destino="/"):
    async def voltar(e):
        await page.push_route(destino)

    return ft.View(
        route=rota,
        padding=0,
        bgcolor=COR_FUNDO,
        appbar=ft.AppBar(
            title=ft.Text(titulo, weight="bold", color="white"),
            bgcolor=COR_TEMA,
            center_title=True,
            leading=ft.IconButton(ft.Icons.ARROW_BACK, icon_color="white", on_click=voltar),
        ),
        controls=[ft.Container(content=conteudo, padding=12, expand=True)],
    )
