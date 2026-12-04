"""Tela de cartões de crédito: cadastro, limite usado e atalho para as faturas."""

from datetime import date

import flet as ft

from core import cartoes as c
from core.servicos import ErroDeValidacao, ler_valor_positivo
from core.utils import formatar_moeda
from views.comum import cartao as card, tela_com_voltar, titulo_secao
from views.tema import COR_TEXTO_SUAVE, COR_TRILHA, COR_POSITIVO, COR_NEGATIVO

SITUACOES = {
    c.SITUACAO_ABERTA: ("Aberta", ft.Colors.BLUE_700),
    c.SITUACAO_FECHADA: ("Fechada", ft.Colors.AMBER_800),
    c.SITUACAO_VENCIDA: ("Vencida", COR_NEGATIVO),
    c.SITUACAO_PAGA: ("Paga", COR_TEXTO_SUAVE),
}


def cartoes_view(page, session):
    hoje = date.today()
    raiz = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def avisar(mensagem, cor=ft.Colors.GREEN_700):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    # ---------------- FORMULÁRIO (novo / editar) ----------------
    def abrir_formulario(cartao=None):
        nome = ft.TextField(label="Nome (ex.: Nubank)", value=cartao.nome if cartao else "")
        fecha = ft.TextField(label="Dia do fechamento", width=150, keyboard_type=ft.KeyboardType.NUMBER,
                             value=str(cartao.dia_fechamento) if cartao else "")
        vence = ft.TextField(label="Dia do vencimento", width=150, keyboard_type=ft.KeyboardType.NUMBER,
                             value=str(cartao.dia_vencimento) if cartao else "")
        limite = ft.TextField(
            label="Limite (opcional)", hint_text="Ex.: 5.000,00",
            value=formatar_moeda(cartao.limite).replace("R$ ", "") if cartao and cartao.limite else "",
        )
        erro = ft.Text("", color=COR_NEGATIVO, size=12)

        def salvar(e):
            try:
                valor_limite = ler_valor_positivo(limite.value) if (limite.value or "").strip() else None
                c.salvar_cartao(session, nome.value, (fecha.value or "").strip(), (vence.value or "").strip(),
                                valor_limite, cartao.id if cartao else None)
            except (ValueError, ErroDeValidacao) as err:
                erro.value = str(err)
                page.update()
                return
            page.pop_dialog()
            avisar("Cartão salvo!")
            montar()

        acoes = [
            ft.TextButton(content=ft.Text("Cancelar"), on_click=lambda e: page.pop_dialog()),
            ft.TextButton(content=ft.Text("Salvar"), on_click=salvar),
        ]
        if cartao:
            def arquivar(e):
                c.arquivar_cartao(session, cartao.id)
                page.pop_dialog()
                avisar("Cartão arquivado. As compras antigas continuam no app.")
                montar()
            acoes.insert(0, ft.TextButton(content=ft.Text("Arquivar", color=COR_NEGATIVO), on_click=arquivar))

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar cartão" if cartao else "Novo cartão"),
            content=ft.Column(
                [
                    nome,
                    ft.Row([fecha, vence], spacing=10),
                    ft.Text("Compras a partir do dia do fechamento vão para a fatura do mês seguinte.",
                            size=12, color=COR_TEXTO_SUAVE),
                    limite,
                    erro,
                ],
                tight=True,
                spacing=10,
            ),
            actions=acoes,
        ))

    # ---------------- LISTA ----------------
    def card_do_cartao(cartao):
        faturas = c.faturas_do_cartao(session, cartao)
        atual = c.fatura_atual(faturas, hoje)
        usado = c.limite_usado(c.compras_do_cartao(session, cartao.id))
        # A próxima a pagar: a mais antiga ainda não paga.
        a_pagar = next((f for f in faturas if not f.paga), None)

        async def abrir_faturas(e):
            destino = a_pagar or atual
            await page.push_route(
                c.rota_da_fatura(cartao.id, destino.vencimento) if destino else f"/fatura/{cartao.id}"
            )

        linhas = [
            ft.Row(
                [
                    ft.Icon(ft.Icons.CREDIT_CARD, color=ft.Colors.DEEP_PURPLE_400),
                    ft.Column(
                        [
                            ft.Text(cartao.nome, size=16, weight="bold"),
                            ft.Text(f"Fecha dia {cartao.dia_fechamento} · vence dia {cartao.dia_vencimento}",
                                    size=12, color=COR_TEXTO_SUAVE),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.IconButton(ft.Icons.EDIT_OUTLINED, tooltip="Editar cartão",
                                  on_click=lambda e: abrir_formulario(cartao)),
                ]
            ),
        ]

        if a_pagar:
            texto, cor = SITUACOES[a_pagar.situacao(hoje)]
            linhas.append(ft.Text(
                f"Próxima a pagar: {formatar_moeda(a_pagar.total_pendente)} · vence {a_pagar.vencimento:%d/%m} ({texto})",
                size=13, weight="bold", color=cor,
            ))
        else:
            linhas.append(ft.Text("Nenhuma fatura em aberto.", size=13, color=COR_TEXTO_SUAVE))

        if atual and atual is not a_pagar:
            linhas.append(ft.Text(
                f"Compras de hoje caem na fatura de {atual.vencimento:%d/%m}",
                size=12, color=COR_TEXTO_SUAVE,
            ))

        if cartao.limite:
            fracao = float(usado / cartao.limite) if cartao.limite else 0
            cor = COR_NEGATIVO if fracao > 0.9 else ft.Colors.AMBER_800 if fracao > 0.7 else COR_POSITIVO
            linhas += [
                ft.ProgressBar(value=min(fracao, 1.0), color=cor, bgcolor=COR_TRILHA,
                               bar_height=8, border_radius=4),
                ft.Text(f"Limite usado {formatar_moeda(usado)} de {formatar_moeda(cartao.limite)} · "
                        f"livre {formatar_moeda(max(cartao.limite - usado, 0))}", size=12),
            ]
        else:
            linhas.append(ft.Text(f"Em aberto no cartão (com parcelas futuras): {formatar_moeda(usado)}", size=12))

        linhas.append(ft.Row([ft.Button(content="Ver faturas", icon=ft.Icons.RECEIPT_LONG,
                                        on_click=abrir_faturas, expand=True)]))
        return card(ft.Column(linhas, spacing=8))

    def montar():
        cartoes = c.listar_cartoes(session)
        raiz.controls = [
            ft.Row([ft.Button(content="Adicionar cartão", icon=ft.Icons.ADD_CARD,
                              on_click=lambda e: abrir_formulario(), expand=True,
                              bgcolor=ft.Colors.RED_ACCENT_700, color="white")]),
        ]
        if not cartoes:
            raiz.controls.append(card(ft.Column([
                titulo_secao("Nenhum cartão cadastrado"),
                ft.Text("Cadastre seu cartão com os dias de fechamento e vencimento. Depois, ao lançar "
                        "uma despesa, escolha o cartão: a compra cai na fatura certa e só sai do saldo "
                        "quando você pagar a fatura.", size=13, color=COR_TEXTO_SUAVE),
            ])))
        raiz.controls += [card_do_cartao(x) for x in cartoes]
        page.update()

    montar()
    return tela_com_voltar(page, "/cartoes", "Cartões de crédito", raiz)
