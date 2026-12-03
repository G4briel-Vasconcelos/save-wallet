"""
Seletor de mês usado no Calendário e na lista de Gastos:

    ‹   Dezembro 2026 ▾   ›   [Hoje / Mês atual]

As setas andam um mês. Tocar no nome do mês abre uma janela para escolher
o ano (setas) e o mês (grade com os 12 meses) de uma vez.

Nos Gráficos o ano já é escolhido no topo da tela, então o seletor roda com
`so_meses=True`: mostra só o nome do mês, as setas param em janeiro e dezembro
e a janela traz apenas os 12 meses.
"""

from datetime import date

import flet as ft

from core.calendario import ANO_MAXIMO, ANO_MINIMO
from core.mes import NOMES_MESES, mes_anterior, mes_seguinte

COR_DESTAQUE = ft.Colors.RED_ACCENT_700


def abrir_escolha_de_mes(page, ano, mes, ao_escolher, com_ano=True):
    """Janela com o ano em cima (se `com_ano`) e os 12 meses embaixo. Escolher um mês fecha a janela."""
    hoje = date.today()
    estado = {"ano": ano}
    texto_ano = ft.Text("", size=18, weight="bold")
    grade = ft.Column(spacing=8)

    def escolher(m):
        def clicar(e):
            page.pop_dialog()
            ao_escolher(estado["ano"], m)
        return clicar

    def botao_mes(m):
        selecionado = estado["ano"] == ano and m == mes
        atual = estado["ano"] == hoje.year and m == hoje.month
        return ft.Container(
            expand=True,
            height=40,
            border_radius=20,
            alignment=ft.Alignment.CENTER,
            bgcolor=COR_DESTAQUE if selecionado else None,
            border=ft.Border.all(1, COR_DESTAQUE) if atual and not selecionado else None,
            ink=True,
            on_click=escolher(m),
            content=ft.Text(
                NOMES_MESES[m - 1][:3],
                weight="bold" if selecionado or atual else None,
                color=ft.Colors.WHITE if selecionado else (COR_DESTAQUE if atual else None),
            ),
        )

    def desenhar():
        texto_ano.value = str(estado["ano"])
        grade.controls = [
            ft.Row([botao_mes(m) for m in range(linha * 3 + 1, linha * 3 + 4)], spacing=8)
            for linha in range(4)
        ]
        voltar_ano.disabled = estado["ano"] <= ANO_MINIMO
        avancar_ano.disabled = estado["ano"] >= ANO_MAXIMO

    def mudar_ano(delta):
        def clicar(e):
            estado["ano"] += delta
            desenhar()
            page.update()
        return clicar

    voltar_ano = ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Ano anterior", on_click=mudar_ano(-1))
    avancar_ano = ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Próximo ano", on_click=mudar_ano(1))
    desenhar()

    page.show_dialog(ft.AlertDialog(
        title=ft.Text("Escolha o mês" if com_ano else f"Escolha o mês de {ano}", size=18, weight="bold"),
        content=ft.Container(
            width=300,
            content=ft.Column(
                [
                    ft.Row([voltar_ano, texto_ano, avancar_ano],
                           alignment=ft.MainAxisAlignment.SPACE_BETWEEN, visible=com_ano),
                    grade,
                ],
                tight=True,
                spacing=12,
            ),
        ),
        actions=[ft.TextButton(content=ft.Text("Cancelar", color=COR_DESTAQUE), on_click=lambda e: page.pop_dialog())],
    ))


def seletor_de_mes(page, ano, mes, ao_mudar, texto_atalho=None, ao_atalho=None, so_meses=False):
    """
    Linha de navegação por mês. `ao_mudar(ano, mes)` é chamado pelas setas e pela
    janela de escolha; `ao_atalho(e)` pelo botão da direita ("Hoje" ou "Mês atual"),
    que só aparece quando `texto_atalho` é informado. Com `so_meses`, o ano fica fixo.
    """
    primeiro = (so_meses and mes == 1) or (ano, mes) == (ANO_MINIMO, 1)
    ultimo = (so_meses and mes == 12) or (ano, mes) == (ANO_MAXIMO, 12)

    def anterior(e):
        if not primeiro:
            ao_mudar(*mes_anterior(ano, mes))

    def seguinte(e):
        if not ultimo:
            ao_mudar(*mes_seguinte(ano, mes))

    def abrir(e):
        abrir_escolha_de_mes(page, ano, mes, ao_mudar, com_ano=not so_meses)

    titulo = NOMES_MESES[mes - 1] if so_meses else f"{NOMES_MESES[mes - 1]} {ano}"

    controles = [
            ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip="Mês anterior",
                          on_click=anterior, disabled=primeiro),
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Container(
                    padding=ft.Padding.symmetric(vertical=4, horizontal=10),
                    border_radius=10,
                    ink=True,
                    tooltip="Escolher mês e ano",
                    on_click=abrir,
                    content=ft.Row(
                        [
                            ft.Text(titulo, size=20, weight="bold"),
                            ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=24),
                        ],
                        tight=True,
                        spacing=0,
                    ),
                ),
            ),
            ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip="Próximo mês",
                          on_click=seguinte, disabled=ultimo),
    ]
    if texto_atalho:
        controles.append(ft.TextButton(
            content=ft.Text(texto_atalho, weight="bold", color=COR_DESTAQUE),
            on_click=ao_atalho,
        ))
    return ft.Row(controles, spacing=0)
