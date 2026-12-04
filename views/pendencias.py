"""
Tela "Revisar pendências": o que precisa de uma ação para os números do app
continuarem certos.

  - contas vencidas (ou que vencem hoje) ainda não pagas;
  - receitas cuja data chegou e ainda não foram confirmadas;
  - gastos/receitas fixos que acabam nos próximos dias.

Tudo pode ser resolvido em lote.
"""

from datetime import date

import flet as ft

from core import financeiro, planejamento, servicos
from core.cartoes import rota_do_lancamento
from core.utils import formatar_moeda
from views.comum import cartao, tela_com_voltar, titulo_secao
from views.tema import (
    COR_ICONE_SUAVE,
    COR_POSITIVO,
    COR_TEXTO_SUAVE,
    cor_do_tipo,
    icone_da_categoria,
)


def pendencias_view(page, session):
    hoje = date.today()
    raiz = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def avisar(mensagem, cor=ft.Colors.GREEN_700):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    def linha_lancamento(item, caixa):
        atraso = (hoje - item.data_vencimento).days
        quando = "hoje" if atraso == 0 else f"há {atraso} dia{'s' if atraso != 1 else ''}"

        async def abrir(e):
            await page.push_route(rota_do_lancamento(item))

        return ft.Row(
            [
                caixa,
                ft.Container(
                    content=ft.Icon(icone_da_categoria(item.categoria), color=ft.Colors.WHITE, size=18),
                    bgcolor=cor_do_tipo(item.tipo),
                    padding=8,
                    border_radius=8,
                ),
                ft.Column(
                    [
                        ft.Text(item.titulo or "Sem título", size=14, weight="bold"),
                        ft.Text(f"{item.data_vencimento:%d/%m/%Y} · {quando}", size=12, color=COR_TEXTO_SUAVE),
                    ],
                    spacing=1,
                    expand=True,
                ),
                ft.Text(formatar_moeda(item.valor), size=14, weight="bold"),
                ft.IconButton(ft.Icons.CHEVRON_RIGHT, icon_color=COR_ICONE_SUAVE, on_click=abrir, tooltip="Ver detalhes"),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def secao_lote(titulo, explicacao, itens, texto_botao, vazio):
        """Lista com caixas de seleção e um botão para resolver as marcadas."""
        if not itens:
            return cartao(ft.Row([
                ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color=COR_POSITIVO),
                ft.Text(vazio, size=13, color=COR_TEXTO_SUAVE, expand=True),
            ]))

        # Chave = posição na lista: faturas agrupadas têm id 0.
        caixas = {n: ft.Checkbox(value=True) for n in range(len(itens))}
        total = ft.Text("", size=12, color=COR_TEXTO_SUAVE)

        def atualizar_total(e=None):
            marcados = [i for n, i in enumerate(itens) if caixas[n].value]
            total.value = f"{len(marcados)} de {len(itens)} marcadas · {formatar_moeda(sum((i.valor for i in marcados), financeiro.ZERO))}"
            page.update()

        for c in caixas.values():
            c.on_change = atualizar_total

        def marcar_todas(valor):
            def handler(e):
                for c in caixas.values():
                    c.value = valor
                atualizar_total()
            return handler

        def resolver(e):
            escolhidos = [i for n, i in enumerate(itens) if caixas[n].value]
            if not escolhidos:
                avisar("Marque pelo menos um item.", ft.Colors.RED)
                return
            n = servicos.marcar_pagos(session, [i.id for i in escolhidos if i.id])
            for fatura in (i for i in escolhidos if not i.id and i.cartao_id is not None):
                servicos.pagar_fatura(session, fatura.cartao_id, fatura.data_vencimento)
                n += 1
            avisar(f"{n} {'item atualizado' if n == 1 else 'itens atualizados'}!")
            montar()

        marcados = sum((i.valor for i in itens), financeiro.ZERO)
        total.value = f"{len(itens)} de {len(itens)} marcadas · {formatar_moeda(marcados)}"

        return cartao(ft.Column(
            [
                titulo_secao(titulo, explicacao),
                ft.Row(
                    [
                        ft.TextButton(content=ft.Text("Marcar todas"), on_click=marcar_todas(True)),
                        ft.TextButton(content=ft.Text("Desmarcar todas"), on_click=marcar_todas(False)),
                    ],
                    spacing=0,
                ),
                *[linha_lancamento(i, caixas[n]) for n, i in enumerate(itens)],
                total,
                ft.Row([ft.Button(
                    content=ft.Text(texto_botao, color="white"),
                    bgcolor=ft.Colors.RED_ACCENT_700,
                    on_click=resolver,
                    expand=True,
                )]),
            ],
            spacing=8,
        ))

    def secao_fixos(series):
        if not series:
            return None

        def renovar(serie):
            def handler(e):
                servicos.renovar_serie(session, serie.serie_id)
                avisar(f"\"{serie.titulo}\" renovado por mais {servicos.MESES_FIXO} meses!")
                montar()
            return handler

        linhas = [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(s.titulo, size=14, weight="bold"),
                            ft.Text(
                                f"{formatar_moeda(s.valor)} · último mês: {s.ultima_data:%m/%Y}",
                                size=12, color=COR_TEXTO_SUAVE,
                            ),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.TextButton(content=ft.Text("Renovar 12 meses"), on_click=renovar(s)),
                ]
            )
            for s in series
        ]
        return cartao(ft.Column(
            [
                titulo_secao(
                    "Fixos que estão acabando",
                    "Gastos e receitas fixas são criados por 12 meses. Renove os que continuam.",
                ),
                *linhas,
            ],
            spacing=8,
        ))

    def montar():
        alertas = financeiro.alertas_de_vencimento(session, hoje, dias_antecedencia=0)
        contas = list(alertas.vencidas.itens) + list(alertas.vencem_hoje.itens)
        receitas = list(financeiro.receitas_para_confirmar(session, hoje).itens)

        raiz.controls = [
            secao_lote(
                "Contas vencidas ou de hoje",
                "Já pagou alguma? Marque e confirme para tirar do \"a pagar\".",
                contas,
                "Marcar selecionadas como pagas",
                "Nenhuma conta vencida. Tudo em dia!",
            ),
            secao_lote(
                "Receitas a confirmar",
                "A data já chegou. Elas só entram no saldo depois de confirmadas.",
                receitas,
                "Confirmar selecionadas como recebidas",
                "Nenhuma receita esperando confirmação.",
            ),
        ]
        fixos = secao_fixos(planejamento.fixos_acabando(session, hoje))
        if fixos:
            raiz.controls.append(fixos)
        page.update()

    montar()
    return tela_com_voltar(page, "/pendencias", "Revisar pendências", raiz)
