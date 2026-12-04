import flet as ft

from core.utils import formatar_moeda
from views.tema import COR_ICONE_SUAVE, COR_TEXTO_SUAVE, cor_do_tipo, icone_da_categoria


def criar_divida(produto):
    """
    Monta a linha de uma transação na lista de gastos.

    A lista só mostra a transação. O status (pago/pendente), alterar
    e excluir ficam na tela de detalhes.
    """
    data = (
        produto.data_vencimento.strftime("%d/%m/%Y")
        if produto.data_vencimento
        else "Sem data"
    )
    if produto.cartao_id and produto.data_compra and produto.data_vencimento:
        # Compra no cartão: aparece no mês da fatura, com o dia da compra.
        data = f"Compra {produto.data_compra:%d/%m} · fatura {produto.data_vencimento:%d/%m}"

    return ft.Row(
        [
            ft.Container(
                content=ft.Icon(icone_da_categoria(produto.categoria), color=ft.Colors.WHITE),
                bgcolor=cor_do_tipo(produto.tipo),
                padding=10,
                border_radius=10,
            ),
            ft.Column(
                [
                    ft.Text(produto.titulo or "Sem título", size=18, weight="bold"),
                    ft.Text(data, size=12, weight="bold", color=COR_TEXTO_SUAVE),
                ],
                expand=True,
                spacing=5,
            ),
            ft.Text(formatar_moeda(produto.preco), size=16, weight="bold"),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color=COR_ICONE_SUAVE),
        ]
    )
