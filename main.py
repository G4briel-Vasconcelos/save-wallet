import logging

import flet as ft

from core.database import BASE_DIR, criar_sessao, init_db
from core.rotas import destino_de_volta, interpretar_rota_de_registro, origem_da_rota, rota_de_volta
from views.add_dividas import dividas_view
from views.calendario import agenda
from core.cartoes import interpretar_rota_da_fatura
from views.cartoes import cartoes_view
from views.detalhes_divida import detalhes_view
from views.fatura import fatura_view
from views.metas import metas_view
from views.editar_divida import editar_view
from views.graficos import mostrar_graficos
from views.home import home_view
from views.lista_dividas import lista_divida
from views.navegacao import criar_barra_nav
from views.pendencias import pendencias_view
from views.planejamento import planejamento_view

log = logging.getLogger("save_wallet")


def criar_view(page, rota, titulo, conteudo, indice_nav, com_padding=True):
    """Monta uma tela padrão: barra superior vermelha + conteúdo + barra de navegação."""
    if com_padding:
        conteudo = ft.Container(padding=8.5, content=conteudo, expand=True)

    return ft.View(
        route=rota,
        padding=0,
        appbar=ft.AppBar(
            title=ft.Text(titulo, weight="bold"),
            center_title=True,
            bgcolor=ft.Colors.RED_ACCENT_700,
            color="white",
        ),
        controls=[conteudo],
        navigation_bar=criar_barra_nav(page, indice_nav),
    )


def criar_view_erro(ao_voltar):
    """Tela mostrada quando alguma tela falha ao abrir (em vez de ficar em branco)."""
    return ft.View(
        route="/erro",
        padding=30,
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Icon(ft.Icons.ERROR_OUTLINE, size=64, color=ft.Colors.RED_ACCENT_700),
            ft.Text(
                "Algo deu errado ao abrir esta tela.",
                size=18,
                weight="bold",
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                "Tente voltar ao início. Se o problema continuar, veja a mensagem no terminal.",
                size=13,
                color=ft.Colors.GREY_600,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Button(
                content="Ir para o início",
                bgcolor=ft.Colors.RED_ACCENT_700,
                color="white",
                on_click=ao_voltar,
            ),
        ],
    )


def construir_view(page, session, rota):
    """Devolve a tela da rota, ou None se a rota não existir."""
    if rota == "/":
        # Mesmo padrão das outras telas: barra vermelha no topo e fundo claro.
        return ft.View(
            route="/",
            padding=0,
            bgcolor=ft.Colors.GREY_50,
            appbar=ft.AppBar(
                title=ft.Text("Save Wallet", weight="bold"),
                center_title=True,
                bgcolor=ft.Colors.RED_ACCENT_700,
                color="white",
            ),
            controls=[ft.Container(content=home_view(page, session), padding=12, expand=True)],
            navigation_bar=criar_barra_nav(page, 0),
        )

    if rota == "/calendario":
        return criar_view(page, rota, "CALENDARIO", agenda(page, session), 1, com_padding=False)

    if rota == "/dividas":
        return criar_view(page, rota, "Nova Transação", dividas_view(page, session), 2)

    if rota == "/gastos":
        return criar_view(page, rota, "Gastos", lista_divida(page, session), 3)

    if rota == "/graficos":
        return criar_view(page, rota, "GRÁFICOS", mostrar_graficos(page, session), 4, com_padding=False)

    if rota == "/pendencias":
        return pendencias_view(page, session)

    if rota == "/planejamento":
        return planejamento_view(page, session)

    if rota == "/cartoes":
        return cartoes_view(page, session)

    if rota == "/metas":
        return metas_view(page, session)

    if rota.startswith("/fatura/"):
        cartao_id, vencimento = interpretar_rota_da_fatura(rota)
        if cartao_id is None:
            return None
        return fatura_view(page, session, cartao_id, vencimento)

    # Rotas de registro aceitam uma origem no fim: /detalhes/12/calendario
    if rota.startswith("/detalhes/"):
        produto_id, origem = interpretar_rota_de_registro(rota, "/detalhes")
        if produto_id is None:
            return None
        return detalhes_view(page, session, produto_id, origem)

    if rota.startswith("/editar/"):
        produto_id, origem = interpretar_rota_de_registro(rota, "/editar")
        if produto_id is None:
            return None
        return editar_view(page, session, produto_id, origem)

    return None


async def main(page: ft.Page):
    # Banco de dados (configuração única em core/database.py). Fica aqui, e não no
    # import do módulo, para importar main.py não ter efeito colateral.
    init_db()
    session = criar_sessao()

    page.title = "Save Wallet"
    page.window.width = 450
    page.window.height = 650
    page.theme_mode = ft.ThemeMode.LIGHT

    async def ir_para_inicio(e):
        if page.route == "/":
            await route_change(None)  # já está em "/": reconstrói a home
        else:
            await page.push_route("/")

    async def route_change(e):
        try:
            page.views.clear()

            view = construir_view(page, session, page.route)

            if view is None:
                # Rota desconhecida ou transação que não existe mais.
                destino = (
                    destino_de_volta(origem_da_rota(page.route))
                    if page.route.startswith(("/detalhes/", "/editar/"))
                    else "/"
                )
                await page.push_route(destino)
                return

            page.views.append(view)
            page.update()

        except Exception:
            session.rollback()
            log.exception("erro ao abrir a tela %s", page.route)

            # Mostra uma tela de erro em vez de deixar o app em branco.
            page.views.clear()
            page.views.append(criar_view_erro(ir_para_inicio))
            page.update()

    async def view_pop(e):
        # Só existe uma view por vez (route_change limpa a pilha), então o destino
        # do "voltar" vem da própria rota, respeitando a origem (ex.: calendário).
        await page.push_route(rota_de_volta(page.route))

    page.on_route_change = route_change
    page.on_view_pop = view_pop

    page.route = "/"
    await route_change(None)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(BASE_DIR / "save_wallet.log", encoding="utf-8"),
        ],
    )
    ft.run(main)
