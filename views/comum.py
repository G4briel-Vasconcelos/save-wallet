"""Peças de tela repetidas: card branco com sombra e tela com seta de voltar."""

import flet as ft

COR_TEMA = ft.Colors.RED_ACCENT_700


def sombra():
    return ft.BoxShadow(
        blur_radius=10,
        color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
        offset=ft.Offset(0, 4),
    )


def cartao(conteudo, padding=14):
    return ft.Container(
        content=conteudo,
        bgcolor=ft.Colors.WHITE,
        padding=padding,
        border_radius=15,
        shadow=sombra(),
    )


def titulo_secao(texto, subtitulo=None):
    controles = [ft.Text(texto, size=16, weight="bold")]
    if subtitulo:
        controles.append(ft.Text(subtitulo, size=12, color=ft.Colors.GREY_600))
    return ft.Column(controles, spacing=2)


def tela_com_voltar(page, rota, titulo, conteudo, destino="/"):
    async def voltar(e):
        await page.push_route(destino)

    return ft.View(
        route=rota,
        padding=0,
        bgcolor=ft.Colors.GREY_50,
        appbar=ft.AppBar(
            title=ft.Text(titulo, weight="bold", color="white"),
            bgcolor=COR_TEMA,
            center_title=True,
            leading=ft.IconButton(ft.Icons.ARROW_BACK, icon_color="white", on_click=voltar),
        ),
        controls=[ft.Container(content=conteudo, padding=12, expand=True)],
    )
