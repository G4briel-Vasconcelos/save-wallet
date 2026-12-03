from datetime import date

import flet as ft

from core import financeiro
from core.cartoes import rota_do_lancamento
from core.calendario import (
    NOMES_DIAS_ABREVIADOS,
    NOMES_MESES,
    ajustar_dia,
    ano_valido,
    mes_anterior,
    nome_do_dia,
    proximo_mes,
    semanas_do_mes,
)
from core.utils import formatar_moeda
from views.tema import icone_da_categoria

# Cores de cada situação (as mesmas na grade, nos alertas e na lista)
COR_VENCIDA = ft.Colors.RED_700
COR_PENDENTE = ft.Colors.ORANGE_700
COR_PAGA = ft.Colors.GREY_500
COR_RECEITA = ft.Colors.GREEN_700
COR_A_CONFIRMAR = ft.Colors.AMBER_800
COR_DESTAQUE = ft.Colors.RED_ACCENT_700

MAX_ITENS_NA_LISTA = 60

# Lembra o mês e o dia escolhidos enquanto o app está aberto. Assim, ao voltar
# da tela de detalhes, o usuário cai no mesmo ponto do calendário. O botão
# "Hoje" volta para a data atual.
_ULTIMA_SELECAO = {}


def _plural(quantidade: int, singular: str, plural: str) -> str:
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def agenda(page, session):
    """Tela de Calendário: alertas de vencimento, grade do mês e lançamentos do dia."""

    hoje = date.today()

    estado = {
        "ano": _ULTIMA_SELECAO.get("ano", hoje.year),
        "mes": _ULTIMA_SELECAO.get("mes", hoje.month),
        "dia": _ULTIMA_SELECAO.get("dia", hoje),
        "alerta": None,  # None, "vencidas", "hoje" ou "breve" (filtro da lista)
    }

    # Os alertas não dependem do mês exibido: olham todas as despesas pendentes.
    alertas = financeiro.alertas_de_vencimento(session, hoje)

    grupos_de_alerta = {
        "vencidas": alertas.vencidas,
        "hoje": alertas.vencem_hoje,
        "breve": alertas.vencem_em_breve,
    }

    raiz = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    # ------------------------------------------------------------------
    # Estado e navegação (tudo local; só a navegação para detalhes é async)
    # ------------------------------------------------------------------

    def ir_para_mes(ano, mes):
        if not ano_valido(ano):
            return

        estado["ano"], estado["mes"] = ano, mes
        estado["dia"] = ajustar_dia(ano, mes, estado["dia"].day)
        estado["alerta"] = None
        renderizar()

    def voltar_mes(e):
        ir_para_mes(*mes_anterior(estado["ano"], estado["mes"]))

    def avancar_mes(e):
        ir_para_mes(*proximo_mes(estado["ano"], estado["mes"]))

    def ir_para_hoje(e):
        agora = date.today()
        estado.update(ano=agora.year, mes=agora.month, dia=agora, alerta=None)
        renderizar()

    def selecionar_dia(dia):
        estado["dia"] = dia
        estado["alerta"] = None
        renderizar()

    def selecionar_alerta(chave):
        # Tocar de novo no mesmo alerta limpa o filtro.
        if estado["alerta"] == chave:
            estado["alerta"] = None
        else:
            estado["alerta"] = chave

            if chave == "hoje":
                # "Vencem hoje" também leva a grade para o dia de hoje.
                estado.update(ano=hoje.year, mes=hoje.month, dia=hoje)

        renderizar()

    def limpar_alerta(e):
        estado["alerta"] = None
        renderizar()

    # ------------------------------------------------------------------
    # Pedaços visuais
    # ------------------------------------------------------------------

    def cartao(conteudo, padding=12):
        return ft.Container(
            content=conteudo,
            bgcolor=ft.Colors.WHITE,
            padding=padding,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
                offset=ft.Offset(0, 4),
            ),
        )

    def ponto(cor):
        return ft.Container(width=6, height=6, border_radius=3, bgcolor=cor)

    def criar_navegacao():
        return ft.Row(
            [
                ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, on_click=voltar_mes),
                ft.Container(
                    expand=True,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        f"{NOMES_MESES[estado['mes']]} {estado['ano']}",
                        size=20,
                        weight="bold",
                    ),
                ),
                ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, on_click=avancar_mes),
                ft.TextButton(
                    content=ft.Text("Hoje", weight="bold", color=COR_DESTAQUE),
                    on_click=ir_para_hoje,
                ),
            ],
            spacing=0,
        )

    def criar_linha_alerta(chave, titulo, grupo, cor, icone):
        selecionado = estado["alerta"] == chave

        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(icone, color=cor, size=20),
                    ft.Text(titulo, size=14, weight="bold", color=cor, expand=True),
                    ft.Text(formatar_moeda(grupo.total), size=14, weight="bold"),
                    ft.Icon(
                        ft.Icons.FILTER_ALT if selecionado else ft.Icons.CHEVRON_RIGHT,
                        size=18,
                        color=cor,
                    ),
                ],
                spacing=8,
            ),
            padding=10,
            border_radius=10,
            ink=True,
            bgcolor=ft.Colors.with_opacity(0.10, cor),
            border=ft.Border.all(2, cor) if selecionado else None,
            on_click=lambda e: selecionar_alerta(chave),
        )

    def criar_card_alertas():
        if not alertas.tem_alertas:
            return cartao(
                ft.Row(
                    [
                        ft.Icon(ft.Icons.CHECK_CIRCLE_OUTLINE, color=COR_RECEITA, size=20),
                        ft.Text(
                            "Nenhuma conta vencida ou perto de vencer.",
                            size=13,
                            color=ft.Colors.GREY_700,
                            expand=True,
                        ),
                    ],
                    spacing=8,
                )
            )

        dias = alertas.dias_antecedencia
        linhas = []

        if alertas.vencidas.quantidade:
            linhas.append(
                criar_linha_alerta(
                    "vencidas",
                    _plural(alertas.vencidas.quantidade, "vencida", "vencidas"),
                    alertas.vencidas,
                    COR_VENCIDA,
                    ft.Icons.ERROR_OUTLINE,
                )
            )

        if alertas.vencem_hoje.quantidade:
            n = alertas.vencem_hoje.quantidade
            linhas.append(
                criar_linha_alerta(
                    "hoje",
                    "1 vence hoje" if n == 1 else f"{n} vencem hoje",
                    alertas.vencem_hoje,
                    COR_PENDENTE,
                    ft.Icons.EVENT_BUSY,
                )
            )

        if alertas.vencem_em_breve.quantidade:
            linhas.append(
                criar_linha_alerta(
                    "breve",
                    f"{alertas.vencem_em_breve.quantidade} nos próximos {dias} dias",
                    alertas.vencem_em_breve,
                    ft.Colors.AMBER_800,
                    ft.Icons.SCHEDULE,
                )
            )

        return cartao(
            ft.Column(
                [
                    ft.Text(
                        "Alertas de vencimento",
                        size=13,
                        weight="bold",
                        color=ft.Colors.GREY_700,
                    ),
                    *linhas,
                ],
                spacing=8,
            )
        )

    def criar_celula(dia, dias):
        if dia is None:
            return ft.Container(expand=True, height=54)

        resumo = dias.get(dia)
        pontos = []

        if resumo:
            if resumo.tem_despesa_pendente:
                pontos.append(ponto(COR_VENCIDA if dia < hoje else COR_PENDENTE))
            if resumo.tem_receita:
                pontos.append(ponto(COR_RECEITA))
            if resumo.tem_despesa_paga:
                pontos.append(ponto(COR_PAGA))

        eh_hoje = dia == hoje
        selecionado = dia == estado["dia"] and estado["alerta"] is None

        if selecionado:
            fundo = ft.Colors.with_opacity(0.12, COR_DESTAQUE)
            borda = ft.Border.all(2, COR_DESTAQUE)
        elif eh_hoje:
            fundo = None
            borda = ft.Border.all(1, COR_DESTAQUE)
        else:
            fundo = None
            borda = None

        return ft.Container(
            expand=True,
            height=54,
            border_radius=10,
            ink=True,
            bgcolor=fundo,
            border=borda,
            on_click=lambda e: selecionar_dia(dia),
            content=ft.Column(
                [
                    ft.Text(
                        str(dia.day),
                        size=14,
                        weight="bold" if (eh_hoje or selecionado) else "w500",
                        color=COR_DESTAQUE if eh_hoje else ft.Colors.BLACK,
                    ),
                    ft.Row(pontos, alignment=ft.MainAxisAlignment.CENTER, spacing=3),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
            ),
        )

    def criar_grade(dias):
        cabecalho = ft.Row(
            [
                ft.Container(
                    expand=True,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(nome, size=12, weight="bold", color=ft.Colors.GREY_600),
                )
                for nome in NOMES_DIAS_ABREVIADOS
            ],
            spacing=4,
        )

        semanas = [
            ft.Row([criar_celula(dia, dias) for dia in semana], spacing=4)
            for semana in semanas_do_mes(estado["ano"], estado["mes"])
        ]

        return cartao(ft.Column([cabecalho, *semanas], spacing=4), padding=8)

    def criar_legenda():
        def item(cor, texto):
            return ft.Row(
                [ponto(cor), ft.Text(texto, size=11, color=ft.Colors.GREY_600)],
                spacing=4,
                tight=True,
            )

        return ft.Row(
            [
                item(COR_VENCIDA, "Vencida"),
                item(COR_PENDENTE, "A pagar"),
                item(COR_PAGA, "Paga"),
                item(COR_RECEITA, "Receita"),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            wrap=True,
            spacing=14,
            run_spacing=4,
        )

    def criar_item(lancamento, mostrar_data):
        situacao = financeiro.situacao_de_pagamento(lancamento, hoje)

        if situacao == financeiro.SITUACAO_RECEITA:
            status, cor_status = "Recebida", COR_RECEITA
        elif situacao == financeiro.SITUACAO_RECEITA_A_CONFIRMAR:
            status, cor_status = "Receita a confirmar", COR_A_CONFIRMAR
        elif situacao == financeiro.SITUACAO_RECEITA_PREVISTA:
            status, cor_status = "Receita prevista", COR_RECEITA
        elif situacao == financeiro.SITUACAO_PAGA:
            status, cor_status = "Paga", COR_PAGA
        elif situacao == financeiro.SITUACAO_VENCIDA:
            atraso = (hoje - lancamento.data_vencimento).days
            status = f"Vencida há {_plural(atraso, 'dia', 'dias')}"
            cor_status = COR_VENCIDA
        elif situacao == financeiro.SITUACAO_VENCE_HOJE:
            status, cor_status = "Vence hoje", COR_PENDENTE
        else:
            status, cor_status = "A pagar", COR_PENDENTE

        subtitulo = status
        if mostrar_data:
            subtitulo = f"{lancamento.data_vencimento.strftime('%d/%m/%Y')}  •  {status}"

        valor = -lancamento.valor if lancamento.eh_despesa else lancamento.valor
        cor_icone = ft.Colors.RED_ACCENT_700 if lancamento.eh_despesa else ft.Colors.GREEN_ACCENT_700

        async def abrir_detalhes(e):
            # A origem "calendario" faz o botão voltar retornar para cá.
            await page.push_route(rota_do_lancamento(lancamento, "/calendario"))

        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        content=ft.Icon(icone_da_categoria(lancamento.categoria), color=ft.Colors.WHITE),
                        bgcolor=cor_icone,
                        padding=10,
                        border_radius=10,
                    ),
                    ft.Column(
                        [
                            ft.Text(lancamento.titulo or "Sem título", size=16, weight="bold"),
                            ft.Text(subtitulo, size=12, weight="bold", color=cor_status),
                        ],
                        expand=True,
                        spacing=3,
                    ),
                    ft.Text(formatar_moeda(valor), size=15, weight="bold"),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color="grey"),
                ]
            ),
            on_click=abrir_detalhes,
            ink=True,
            bgcolor=ft.Colors.WHITE,
            padding=14,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
                offset=ft.Offset(0, 4),
            ),
        )

    def criar_mini_total(titulo, valor, cor):
        return ft.Column(
            [
                ft.Text(titulo, size=11, color=ft.Colors.GREY_600, weight="bold"),
                ft.Text(formatar_moeda(valor), size=14, weight="bold", color=cor),
            ],
            spacing=2,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def criar_secao_lista(dias):
        # Lista filtrada por alerta (várias datas) ou lançamentos do dia selecionado.
        if estado["alerta"]:
            grupo = grupos_de_alerta[estado["alerta"]]
            rotulos = {
                "vencidas": "Contas vencidas",
                "hoje": "Vencem hoje",
                "breve": f"Próximos {alertas.dias_antecedencia} dias",
            }

            cabecalho = cartao(
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(rotulos[estado["alerta"]], size=16, weight="bold"),
                                ft.Text(
                                    f"{_plural(grupo.quantidade, 'conta', 'contas')}  •  {formatar_moeda(grupo.total)}",
                                    size=12,
                                    color=ft.Colors.GREY_600,
                                ),
                            ],
                            expand=True,
                            spacing=2,
                        ),
                        ft.TextButton(
                            content=ft.Text("Limpar filtro", color=COR_DESTAQUE, weight="bold"),
                            on_click=limpar_alerta,
                        ),
                    ]
                )
            )
            itens, mostrar_data = list(grupo.itens), True
        else:
            resumo = financeiro.resumo_do_dia(dias, estado["dia"])
            cor_pendente = (
                COR_VENCIDA
                if (estado["dia"] < hoje and resumo.despesas_pendentes)
                else COR_PENDENTE
            )

            cabecalho = cartao(
                ft.Column(
                    [
                        ft.Text(nome_do_dia(estado["dia"]), size=16, weight="bold"),
                        ft.Row(
                            [
                                criar_mini_total("A PAGAR", resumo.despesas_pendentes, cor_pendente),
                                criar_mini_total("PAGO", resumo.despesas_pagas, COR_PAGA),
                                criar_mini_total("RECEITAS", resumo.receitas, COR_RECEITA),
                            ]
                        ),
                    ],
                    spacing=8,
                )
            )
            itens, mostrar_data = list(resumo.itens), False

        controles = [cabecalho]

        if not itens:
            controles.append(
                ft.Container(
                    padding=20,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Nenhum lançamento neste dia.",
                        size=13,
                        color=ft.Colors.GREY_600,
                    ),
                )
            )
        else:
            controles += [criar_item(i, mostrar_data) for i in itens[:MAX_ITENS_NA_LISTA]]

            if len(itens) > MAX_ITENS_NA_LISTA:
                controles.append(
                    ft.Text(
                        f"+ {len(itens) - MAX_ITENS_NA_LISTA} lançamentos não exibidos",
                        size=12,
                        color=ft.Colors.GREY_600,
                    )
                )

        return ft.Column(controles, spacing=10)

    # ------------------------------------------------------------------
    # Montagem da tela
    # ------------------------------------------------------------------

    def montar():
        dias = financeiro.calendario_do_mes(session, estado["ano"], estado["mes"])

        _ULTIMA_SELECAO.update(ano=estado["ano"], mes=estado["mes"], dia=estado["dia"])

        return [
            criar_navegacao(),
            criar_card_alertas(),
            criar_grade(dias),
            criar_legenda(),
            criar_secao_lista(dias),
            ft.Container(height=16),
        ]

    def renderizar():
        raiz.controls = montar()
        page.update()

    # Primeira montagem: a tela ainda não está na página, então não chama update().
    raiz.controls = montar()

    return ft.Container(padding=12, expand=True, content=raiz)
