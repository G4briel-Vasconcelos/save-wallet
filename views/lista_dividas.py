import flet as ft

from components.components import criar_divida
from core.models import Produto
from core.utils import formatar_moeda


def lista_divida(page, session):
    divida_list = ft.ListView(expand=True, spacing=10, padding=10)

    texto_total = ft.Text("Saldo atual: R$ 0,00", size=20, weight="bold")
    texto_info = ft.Text("", size=12, color=ft.Colors.GREY_600)

    # Guarda o filtro ativo para a lista continuar filtrada depois de marcar "Pago".
    estado = {"filtro": None}

    def atualizar_total():
        saldo = Produto.calcular_saldo_atual(session)
        texto_total.value = f"Saldo atual: {formatar_moeda(saldo)}"

    def criar_card_divida(produto):
        async def abrir_detalhes(e):
            await page.push_route(f"/detalhes/{produto.id}")

        return ft.Container(
            content=criar_divida(produto, session, ao_alterar=recarregar),
            on_click=abrir_detalhes,
            ink=True,
            bgcolor=ft.Colors.WHITE,
            padding=20,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
                offset=ft.Offset(0, 4),
            ),
        )

    def carregar_dados(filtro=None):
        estado["filtro"] = filtro

        divida_list.controls.clear()
        query = session.query(Produto)

        if filtro is not None:
            query = query.filter(filtro)

        produtos = query.order_by(Produto.data_vencimento.asc(), Produto.id.asc()).all()

        for p in produtos:
            divida_list.controls.append(criar_card_divida(p))

        texto_info.value = f"{len(produtos)} transação(ões) na lista"
        atualizar_total()
        page.update()

    def recarregar():
        carregar_dados(estado["filtro"])

    def filtrar_pago(e):
        carregar_dados((Produto.tipo == "Despesa") & (Produto.pago.is_(True)))

    def filtrar_nao_pago(e):
        carregar_dados((Produto.tipo == "Despesa") & (Produto.pago.is_(False)))

    def filtrar_receitas(e):
        carregar_dados(Produto.tipo == "Receita")

    def mostrar_todas(e=None):
        carregar_dados()

    filtros_row = ft.Row(
        [
            ft.Button(
                content="Quitado", on_click=filtrar_pago,
                bgcolor=ft.Colors.RED_ACCENT_700, color="white",
            ),
            ft.Button(
                content="Pendente", on_click=filtrar_nao_pago,
                bgcolor=ft.Colors.RED_ACCENT_700, color="white",
            ),
            ft.Button(
                content="Receitas", on_click=filtrar_receitas,
                bgcolor=ft.Colors.GREEN_ACCENT_700, color="white",
            ),
            ft.IconButton(
                icon=ft.Icons.REFRESH,
                tooltip="Mostrar todas",
                on_click=mostrar_todas,
            ),
        ],
        scroll=ft.ScrollMode.AUTO,
    )

    layout = ft.Column(
        [texto_total, texto_info, filtros_row, divida_list],
        spacing=10,
        expand=True,
    )

    mostrar_todas()

    return layout
