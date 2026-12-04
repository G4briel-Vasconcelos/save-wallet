"""Tela de uma fatura do cartão: compras, total e "Pagar fatura"."""

from datetime import date

import flet as ft

from core import cartoes as c
from core import servicos
from core.models import Cartao
from core.utils import formatar_moeda
from views.cartoes import SITUACOES
from views.comum import cartao as card, tela_com_voltar
from views.tema import COR_ICONE_SUAVE, COR_TEXTO_SUAVE, icone_da_categoria


def fatura_view(page, session, cartao_id: int, vencimento: date = None):
    """Devolve None se o cartão não existir."""
    cartao = session.get(Cartao, cartao_id)
    if cartao is None:
        return None

    hoje = date.today()
    rota = c.rota_da_fatura(cartao.id, vencimento) if vencimento else f"/fatura/{cartao.id}"
    estado = {"vencimento": vencimento}
    raiz = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def ir_para(venc):
        def handler(e):
            estado["vencimento"] = venc
            montar()
        return handler

    def pagar(fatura):
        def handler(e):
            servicos.pagar_fatura(session, cartao.id, fatura.vencimento, pago=not fatura.paga)
            page.show_dialog(ft.SnackBar(
                content=ft.Text("Pagamento desfeito." if fatura.paga else "Fatura marcada como paga!",
                                color=ft.Colors.WHITE),
                bgcolor=ft.Colors.GREEN_700,
            ))
            montar()
        return handler

    def linha(item):
        async def abrir(e):
            await page.push_route(f"/detalhes/{item.id}")

        compra = item.data_compra or item.data_vencimento
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        content=ft.Icon(icone_da_categoria(item.categoria), color=ft.Colors.WHITE, size=18),
                        bgcolor=ft.Colors.DEEP_PURPLE_400, padding=8, border_radius=8,
                    ),
                    ft.Column(
                        [ft.Text(item.titulo or "Sem título", size=14, weight="bold"),
                         ft.Text(f"Compra {compra:%d/%m/%Y}", size=12, color=COR_TEXTO_SUAVE)],
                        spacing=1, expand=True,
                    ),
                    ft.Text(formatar_moeda(item.valor), size=14, weight="bold"),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=COR_ICONE_SUAVE),
                ]
            ),
            on_click=abrir,
            ink=True,
            padding=6,
        )

    def montar():
        faturas = c.faturas_do_cartao(session, cartao)
        if not faturas:
            raiz.controls = [card(ft.Text("Nenhuma compra lançada neste cartão ainda.",
                                          color=COR_TEXTO_SUAVE))]
            page.update()
            return

        vencimentos = [f.vencimento for f in faturas]
        if estado["vencimento"] not in vencimentos:
            estado["vencimento"] = (c.fatura_atual(faturas, hoje) or faturas[-1]).vencimento
        indice = vencimentos.index(estado["vencimento"])
        fatura = faturas[indice]
        situacao, cor = SITUACOES[fatura.situacao(hoje)]

        navegacao = ft.Row(
            [
                ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Fatura anterior", disabled=indice == 0,
                              on_click=ir_para(vencimentos[indice - 1]) if indice else None),
                ft.Text(f"Vence {fatura.vencimento:%d/%m/%Y}", size=16, weight="bold"),
                ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Próxima fatura",
                              disabled=indice == len(faturas) - 1,
                              on_click=ir_para(vencimentos[indice + 1]) if indice < len(faturas) - 1 else None),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        )

        resumo = card(ft.Column(
            [
                ft.Text(formatar_moeda(fatura.total), size=30, weight="bold"),
                ft.Text(situacao, size=14, weight="bold", color=cor),
                ft.Text(f"Fecha em {fatura.fechamento:%d/%m/%Y} · {len(fatura.itens)} "
                        f"{'compra' if len(fatura.itens) == 1 else 'compras'}",
                        size=12, color=COR_TEXTO_SUAVE),
                ft.Row([ft.Button(
                    content="Desfazer pagamento" if fatura.paga else "Pagar fatura",
                    icon=ft.Icons.UNDO if fatura.paga else ft.Icons.CHECK,
                    bgcolor=ft.Colors.GREY_300 if fatura.paga else ft.Colors.GREEN_700,
                    color=ft.Colors.BLACK if fatura.paga else ft.Colors.WHITE,
                    on_click=pagar(fatura),
                    expand=True,
                )]),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ))

        raiz.controls = [navegacao, resumo, card(ft.Column([linha(i) for i in fatura.itens], spacing=4))]
        page.update()

    montar()
    return tela_com_voltar(page, rota, f"Fatura {cartao.nome}", raiz, destino="/cartoes")
