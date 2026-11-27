import flet as ft

from core.utils import formatar_moeda


def criar_divida(produto, session, ao_alterar):
    """
    Monta a linha de uma transação na lista de gastos.

    ao_alterar: função chamada depois de marcar/desmarcar "Pago".
    """
    data = (
        produto.data_vencimento.strftime("%d/%m/%Y")
        if produto.data_vencimento
        else "Sem data"
    )

    def marcar_como_pago(e):
        produto.pago = e.control.value

        try:
            session.commit()
        except Exception:
            session.rollback()
            raise

        ao_alterar()

    # Só despesas têm "pago/pendente".
    check_pago = ft.Checkbox(
        value=bool(produto.pago),
        label="Pago",
        visible=produto.eh_despesa,
        on_change=marcar_como_pago,
    )

    return ft.Row(
        [
            ft.Container(
                content=ft.Icon(produto.icone_nome, color=ft.Colors.WHITE),
                bgcolor=produto.icone_cor,
                padding=10,
                border_radius=10,
            ),
            ft.Column(
                [
                    ft.Text(produto.titulo or "Sem título", size=18, weight="bold"),
                    ft.Text(data, size=12, weight="bold", color="grey"),
                ],
                expand=True,
                spacing=5,
            ),
            ft.Column(
                [
                    ft.Text(formatar_moeda(produto.preco), size=16, weight="bold"),
                    check_pago,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.END,
                spacing=0,
            ),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color="grey"),
        ]
    )
