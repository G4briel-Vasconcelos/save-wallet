import flet as ft

from core.models import Produto
from core import servicos
from core.cartoes import rota_da_fatura
from core.models import Cartao
from core.rotas import destino_de_volta, sufixo_origem
from core.utils import TIPO_RECEITA, formatar_moeda
from views.tema import COR_DIVISOR, icone_da_categoria


def detalhes_view(page: ft.Page, session, produto_id: int, origem=None):
    """
    Devolve a tela de detalhes, ou None se a transação não existir mais.
    `origem` ("calendario") decide para onde o botão voltar e o excluir levam.
    """
    produto = session.query(Produto).filter(Produto.id == int(produto_id)).first()

    if produto is None:
        return None

    cor_tema = (
        ft.Colors.GREEN_ACCENT_700
        if produto.tipo == TIPO_RECEITA
        else ft.Colors.RED_ACCENT_700
    )

    def descrever_status():
        if produto.eh_despesa:
            texto = "Pago" if produto.pago else "Pendente"
        else:
            texto = "Recebida" if produto.pago else "A receber"
        if produto.pago and produto.data_pagamento:
            texto += f" em {produto.data_pagamento:%d/%m/%Y}"
        return f"Status: {texto}"

    texto_status = ft.Text(descrever_status(), size=16, weight="w500")

    def avisar_erro(mensagem):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE), bgcolor=ft.Colors.RED))

    async def excluir(escopo):
        page.pop_dialog()  # fecha a confirmação
        try:
            servicos.excluir_lancamento(session, produto.id, escopo)
        except Exception:
            avisar_erro("Não foi possível excluir. Tente novamente.")
            raise
        await page.push_route(destino_de_volta(origem))

    def cancelar_exclusao(e):
        page.pop_dialog()

    def botao_excluir(texto, escopo):
        async def ao_clicar(e):
            await excluir(escopo)

        return ft.TextButton(
            content=ft.Text(texto, color=ft.Colors.RED_ACCENT_700), on_click=ao_clicar
        )

    # Excluir não tem volta: pede confirmação antes. Em parcelas e fixos,
    # a pessoa escolhe se apaga só este mês, daqui em diante ou a série toda.
    em_serie = bool(produto.serie_id)
    if produto.parcela_total:
        tipo_serie = f"parcela {produto.parcela_numero} de {produto.parcela_total}"
    else:
        tipo_serie = "lançamento fixo"

    dialogo_excluir = ft.AlertDialog(
        modal=True,
        title=ft.Text("Excluir transação?"),
        content=ft.Text(
            f"\"{produto.titulo or 'Sem título'}\" ({formatar_moeda(produto.preco)})"
            + (f" é {tipo_serie}. O que deseja apagar?" if em_serie else " será apagada.")
            + "\nIsso não pode ser desfeito."
        ),
        actions=(
            [
                botao_excluir("Só este", servicos.ESCOPO_SO_ESTE),
                botao_excluir("Este e os próximos", servicos.ESCOPO_ESTE_E_PROXIMOS),
                botao_excluir("Toda a série", servicos.ESCOPO_SERIE),
                ft.TextButton(content=ft.Text("Cancelar"), on_click=cancelar_exclusao),
            ]
            if em_serie
            else [
                ft.TextButton(content=ft.Text("Cancelar"), on_click=cancelar_exclusao),
                botao_excluir("Excluir", servicos.ESCOPO_SO_ESTE),
            ]
        ),
    )

    def confirmar_exclusao(e):
        page.show_dialog(dialogo_excluir)

    async def alterar_registro(e):
        await page.push_route(f"/editar/{produto.id}{sufixo_origem(origem)}")

    async def voltar(e):
        await page.push_route(destino_de_volta(origem))

    def alterar_pago(e):
        produto.pago = e.control.value
        try:
            session.commit()
        except Exception:
            session.rollback()
            e.control.value = not e.control.value  # desfaz a chave na tela
            avisar_erro("Não foi possível atualizar. Tente novamente.")
            page.update()
            raise
        texto_status.value = descrever_status()
        page.update()

    data_texto = (
        produto.data_vencimento.strftime("%d/%m/%Y")
        if produto.data_vencimento
        else "Sem data"
    )

    rotulo_data = "Vencimento" if produto.eh_despesa else "Recebimento"

    detalhes = [ft.Text(f"Categoria: {produto.categoria}", size=16, weight="w500")]

    if produto.sub_categoria:
        detalhes.append(
            ft.Text(f"Prioridade: {produto.sub_categoria}", size=16, weight="w500")
        )

    detalhes.append(ft.Text(f"Tipo: {produto.tipo}", size=16, weight="w500"))

    detalhes.append(texto_status)

    cartao = session.get(Cartao, produto.cartao_id) if produto.cartao_id else None
    if cartao:
        # Compra no cartão: paga-se junto com a fatura, não item por item.
        if produto.data_compra:
            detalhes.append(ft.Text(f"Compra: {produto.data_compra:%d/%m/%Y}", size=16, weight="w500"))
        detalhes.append(ft.Text(f"Cartão {cartao.nome} · fatura vence {data_texto}", size=16, weight="w500"))

        async def ver_fatura(e):
            await page.push_route(rota_da_fatura(cartao.id, produto.data_vencimento))

        detalhes.append(ft.TextButton(content=ft.Text("Ver fatura"), icon=ft.Icons.RECEIPT_LONG,
                                      on_click=ver_fatura))
    else:
        detalhes.append(ft.Text(f"{rotulo_data}: {data_texto}", size=16, weight="w500"))
        detalhes.append(
            ft.Switch(
                label="Marcar como pago" if produto.eh_despesa else "Marcar como recebida",
                value=bool(produto.pago),
                on_change=alterar_pago,
            )
        )

    conteudo_topo = ft.Column(
        [
            ft.Icon(icone_da_categoria(produto.categoria), size=60, color=cor_tema),
            ft.Text(
                f"{produto.titulo}",
                size=28,
                weight="bold",
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(formatar_moeda(produto.preco), size=22, weight="bold", color=cor_tema),
            ft.Divider(height=20, color=COR_DIVISOR),
            ft.Column(
                detalhes,
                horizontal_alignment=ft.CrossAxisAlignment.START,
                spacing=10,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=10,
    )

    # Amarelo = alterar; vermelho = excluir
    botoes = ft.Column(
        [
            ft.Button(
                content="Alterar Transação",
                icon=ft.Icons.EDIT,
                bgcolor=ft.Colors.AMBER_700,
                color=ft.Colors.BLACK,
                on_click=alterar_registro,
                height=50,
                width=250,
            ),
            ft.Button(
                content="Excluir Transação",
                icon=ft.Icons.DELETE,
                bgcolor=ft.Colors.RED_ACCENT_700,
                color="white",
                on_click=confirmar_exclusao,
                height=50,
                width=250,
            ),
        ],
        spacing=10,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    layout_principal = ft.Column(
        [conteudo_topo, ft.Container(expand=True), botoes],
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    return ft.View(
        route=f"/detalhes/{produto_id}{sufixo_origem(origem)}",
        padding=0,
        appbar=ft.AppBar(
            title=ft.Text("Detalhes", weight="bold", color="white"),
            bgcolor=ft.Colors.RED_ACCENT_700,
            center_title=True,
            leading=ft.IconButton(
                ft.Icons.ARROW_BACK, icon_color="white", on_click=voltar
            ),
        ),
        controls=[ft.Container(content=layout_principal, padding=30, expand=True)],
    )
