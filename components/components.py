import flet as ft

from core.utils import formatar_moeda


class Divida(ft.Row):
    """Linha de uma transação na lista de gastos."""

    def __init__(self, produto, session, ao_alterar):
        super().__init__()
        self.produto = produto
        self.session = session
        self.ao_alterar = ao_alterar  # chamado depois de marcar/desmarcar "Pago"

        data = (
            produto.data_vencimento.strftime("%d/%m/%Y")
            if produto.data_vencimento
            else "Sem data"
        )

        # Só despesas têm "pago/pendente".
        self.check_pago = ft.Checkbox(
            value=bool(produto.pago),
            label="Pago",
            visible=produto.eh_despesa,
            on_change=self.marcar_como_pago,
        )

        self.controls = [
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
                    self.check_pago,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.END,
                spacing=0,
            ),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color="grey"),
        ]

    def marcar_como_pago(self, e):
        self.produto.pago = e.control.value

        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise

        self.ao_alterar()
