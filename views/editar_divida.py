from datetime import datetime, time

import flet as ft

from core.cartoes import vencimento_da_parcela
from core.models import Cartao, Produto
from core.rotas import sufixo_origem
from core.servicos import ErroDeValidacao, ler_valor_positivo
from core.utils import CATEGORIAS_DESPESA, CATEGORIAS_RECEITA, TIPO_RECEITA, formatar_moeda
from views.tema import COR_CARTAO, COR_SOMBRA, COR_TEXTO, icone_da_categoria


def editar_view(page: ft.Page, session, produto_id: int, origem=None):
    """
    Tela para alterar uma transação já cadastrada.
    Devolve None se a transação não existir mais.

    Altera só esta transação (em parcelas ou gastos fixos, os outros
    meses não mudam).
    """
    produto = session.query(Produto).filter(Produto.id == int(produto_id)).first()

    if produto is None:
        return None

    eh_receita = produto.tipo == TIPO_RECEITA
    categorias = CATEGORIAS_RECEITA if eh_receita else CATEGORIAS_DESPESA

    # Compra no cartão: a pessoa edita a data da COMPRA; o vencimento é o da fatura.
    cartao = session.get(Cartao, produto.cartao_id) if produto.cartao_id else None

    # Valores atuais, que o usuário pode trocar
    estado = {
        "data": produto.data_compra if cartao and produto.data_compra else produto.data_vencimento,
        "categoria": produto.categoria,
        "sub": produto.sub_categoria or "Essencial",
    }

    def avisar(mensagem, cor=None):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    def estilizar_campo(titulo, componente):
        return ft.Container(
            content=ft.Row(
                [
                    ft.Text(titulo, size=18, color=COR_TEXTO, weight="bold", expand=True),
                    ft.Container(
                        content=componente,
                        expand=True,
                        alignment=ft.Alignment.CENTER,
                    ),
                ]
            ),
            bgcolor=COR_CARTAO,
            padding=20,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=COR_SOMBRA,
                offset=ft.Offset(0, 4),
            ),
        )

    # ---------------- NOME E VALOR ----------------
    input_nome = ft.TextField(label="Nome", value=produto.titulo or "", expand=True)
    input_valor = ft.TextField(
        label="Valor",
        # "1.500,00" (sem o "R$"), no mesmo formato que o campo aceita de volta.
        value=formatar_moeda(abs(produto.preco or 0)).replace("R$ ", ""),
        expand=True,
    )

    # ---------------- DATA ----------------
    # Mostra a data atual; clicar abre o calendário.
    texto_data = ft.Text(
        estado["data"].strftime("%d/%m/%Y") if estado["data"] else "Selecione",
        size=16,
        weight="bold",
    )

    def pegar_data(e):
        if date_picker.value is None:
            return
        escolhida = date_picker.value
        estado["data"] = escolhida.date() if hasattr(escolhida, "date") else escolhida
        texto_data.value = estado["data"].strftime("%d/%m/%Y")
        page.update()

    date_picker = ft.DatePicker(
        value=datetime.combine(estado["data"], time()) if estado["data"] else None,
        on_change=pegar_data,
    )

    def abrir_calendario(e):
        page.show_dialog(date_picker)

    container_data = ft.Container(
        content=texto_data,
        on_click=abrir_calendario,
        border_radius=5,
        padding=10,
        ink=True,
    )

    # ---------------- CATEGORIA (e prioridade, nas despesas) ----------------
    container_icone = ft.Container(
        content=ft.Icon(icone_da_categoria(estado["categoria"]), size=30),
        border_radius=5,
        padding=10,
        ink=True,
    )

    def selecionar_categoria(e):
        dados = e.control.data
        estado["categoria"] = dados["nome"]
        container_icone.content = ft.Icon(dados["icone"], size=30)
        page.update()

    def criar_opcao_categoria(nome):
        icone = icone_da_categoria(nome)
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(icone, size=30, color="white"),
                    ft.Text(nome, color="white", size=12),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            on_click=selecionar_categoria,
            data={"nome": nome, "icone": icone},
            padding=10,
            border_radius=10,
            ink=True,
        )

    def fechar_gaveta(e):
        page.pop_dialog()

    conteudo_gaveta = []

    if not eh_receita:
        seletor_sub = ft.SegmentedButton(
            selected=[estado["sub"]],
            allow_multiple_selection=False,
            on_change=lambda e: estado.update({"sub": list(e.control.selected)[0]}),
            segments=[
                ft.Segment(value="Essencial", label=ft.Text("Essencial", weight="bold")),
                ft.Segment(value="Não Essencial", label=ft.Text("Não Essencial", weight="bold")),
                ft.Segment(value="Investimentos", label=ft.Text("Investimentos", weight="bold")),
            ],
        )
        conteudo_gaveta += [
            ft.Text("Prioridade do gasto:", color="white", size=20, weight="bold"),
            ft.Container(content=seletor_sub, alignment=ft.Alignment.CENTER),
            ft.Divider(color="white24"),
        ]

    conteudo_gaveta += [
        ft.Text("Escolha uma Categoria", color="white", size=20, weight="bold"),
        ft.ResponsiveRow(
            [
                ft.Column([criar_opcao_categoria(nome)], col={"xs": 6 if eh_receita else 4})
                for nome in categorias
            ],
            spacing=10,
        ),
        ft.Button(
            content="Confirmar",
            bgcolor=ft.Colors.WHITE,
            color="redaccent700",
            expand=True,
            on_click=fechar_gaveta,
        ),
    ]

    gaveta_categorias = ft.BottomSheet(
        content=ft.Container(
            height=280 if eh_receita else 400,
            padding=20,
            bgcolor=ft.Colors.RED_ACCENT_700,
            content=ft.Column(
                conteudo_gaveta,
                tight=True,
                spacing=15,
                scroll=ft.ScrollMode.AUTO,
            ),
        )
    )

    def abrir_categorias(e):
        page.show_dialog(gaveta_categorias)

    container_icone.on_click = abrir_categorias

    # ---------------- SALVAR ----------------
    async def voltar(e):
        await page.push_route(f"/detalhes/{produto.id}{sufixo_origem(origem)}")

    async def salvar(e):
        nome = (input_nome.value or "").strip()
        if not nome:
            avisar("Digite um nome para a transação.", ft.Colors.RED)
            return

        try:
            valor = ler_valor_positivo(input_valor.value)
        except ErroDeValidacao as erro:
            avisar(str(erro), ft.Colors.RED)
            return

        if estado["data"] is None:
            avisar("Selecione uma data.", ft.Colors.RED)
            return

        produto.titulo = nome
        # O sinal final também é garantido pelo modelo (despesa negativa, receita positiva).
        produto.preco = valor if eh_receita else -valor
        if cartao:
            produto.data_compra = estado["data"]
            produto.data_vencimento = vencimento_da_parcela(
                estado["data"], cartao.dia_fechamento, cartao.dia_vencimento,
                (produto.parcela_numero or 1) - 1,
            )
        else:
            produto.data_vencimento = estado["data"]
        produto.categoria = estado["categoria"]
        if not eh_receita:
            produto.sub_categoria = estado["sub"]

        try:
            session.commit()
        except Exception:
            session.rollback()
            avisar("Não foi possível salvar. Tente novamente.", ft.Colors.RED)
            raise

        await page.push_route(f"/detalhes/{produto.id}{sufixo_origem(origem)}")
        avisar("Alterações salvas!", ft.Colors.GREEN_700)

    cor_salvar = ft.Colors.GREEN_ACCENT_700 if eh_receita else ft.Colors.RED_ACCENT_700

    botao_salvar = ft.Row(
        [
            ft.Button(
                content=ft.Text("Salvar alterações", color="white"),
                on_click=salvar,
                style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                expand=True,
                bgcolor=cor_salvar,
            )
        ]
    )

    layout = ft.Column(
        [
            estilizar_campo("Nome", input_nome),
            estilizar_campo("Valor", input_valor),
            estilizar_campo(
                "Data de recebimento" if eh_receita
                else "Data da compra" if cartao
                else "Data de vencimento",
                container_data,
            ),
            estilizar_campo("Categoria", container_icone),
            botao_salvar,
        ],
        spacing=10,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )

    return ft.View(
        route=f"/editar/{produto.id}{sufixo_origem(origem)}",
        padding=0,
        appbar=ft.AppBar(
            title=ft.Text(
                "Alterar Receita" if eh_receita else "Alterar Despesa",
                weight="bold",
                color="white",
            ),
            bgcolor=ft.Colors.RED_ACCENT_700,
            center_title=True,
            leading=ft.IconButton(
                ft.Icons.ARROW_BACK, icon_color="white", on_click=voltar
            ),
        ),
        controls=[ft.Container(content=layout, padding=8.5, expand=True)],
    )
