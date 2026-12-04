"""
Tela inicial. Segue o mesmo visual das outras telas (fundo claro ou escuro, cards
com sombra, barra vermelha no topo) e responde, de cima para baixo:

  1. Quanto tenho?            -> saldo em conta (extrato e ajuste)
  2. O que precisa de mim?    -> contas vencidas/próximas e receitas a confirmar
  3. Quanto posso gastar?     -> livre até a próxima renda ou o fim do mês
  4. Para onde vou?           -> acesso rápido às outras áreas, com um resumo de cada uma

O resumo do mês (receitas x despesas) fica na tela Gastos.
"""

from datetime import date

import flet as ft

from core import financeiro
from core import metas as m
from core.cartoes import rota_do_lancamento
from core.utils import formatar_moeda
from views.comum import COR_TEMA, cartao, titulo_secao
from views.tema import (
    COR_DIVISOR,
    COR_ICONE_SUAVE,
    COR_NEGATIVO,
    COR_POSITIVO,
    COR_TEXTO_SUAVE,
    COR_TRILHA,
    cor_do_tipo,
    icone_da_categoria,
)

COR_OK = COR_POSITIVO
COR_ATENCAO = ft.Colors.AMBER_800
COR_RUIM = COR_NEGATIVO
COR_SUAVE = COR_TEXTO_SUAVE

# Quantas contas aparecem na seção "Precisa da sua atenção" antes do "Ver todas".
ITENS_NA_ATENCAO = 3


def _plural(quantidade, singular, plural):
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def _icone_redondo(icone, cor, tamanho=20):
    """Ícone dentro de um círculo da mesma cor, bem clarinho."""
    return ft.Container(
        content=ft.Icon(icone, color=cor, size=tamanho),
        bgcolor=ft.Colors.with_opacity(0.12, cor),
        padding=8,
        border_radius=50,
    )


def _clicavel(controle, acao):
    controle.on_click = acao
    controle.ink = True
    return controle


def _quando_vence(vencimento: date, hoje: date):
    """Texto e cor do prazo: 'Venceu há 3 dias', 'Vence hoje', 'Vence em 2 dias'."""
    dias = (vencimento - hoje).days
    if dias < 0:
        return f"Venceu há {_plural(-dias, 'dia', 'dias')}", COR_RUIM
    if dias == 0:
        return "Vence hoje", COR_ATENCAO
    if dias == 1:
        return "Vence amanhã", COR_ATENCAO
    return f"Vence em {dias} dias ({vencimento:%d/%m})", COR_SUAVE


def home_view(page, session):
    hoje = date.today()

    # Uma leitura da tabela alimenta saldo, "quanto posso gastar" e resumo do mês.
    painel = financeiro.painel_do_mes(session, hoje)
    alertas = financeiro.alertas_de_vencimento(session)
    # Receitas cuja data chegou mas que ainda não foram confirmadas (ex.: salário atrasado).
    a_confirmar = financeiro.receitas_para_confirmar(session, hoje)
    metas = m.listar_metas(session, hoje)

    # Último saldo mostrado (usado para pré-preencher o ajuste de saldo).
    estado = {"saldo": painel.saldo}

    def avisar(mensagem, cor=None):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    def ir_para(rota):
        async def navegar(e):
            await page.push_route(rota)
        return navegar

    # ---------------- 1. SALDO ----------------
    texto_saldo = ft.Text("", size=32, weight="bold")

    def preencher_saldo(saldo):
        texto_saldo.value = formatar_moeda(saldo)
        texto_saldo.color = COR_RUIM if saldo < 0 else None

    campo_saldo = ft.TextField(
        label="Saldo atual na conta",
        hint_text="Ex.: 3.200,00",
        keyboard_type=ft.KeyboardType.TEXT,  # TEXT (e não NUMBER) para aceitar "-"
    )

    def salvar_ajuste(e):
        try:
            desejado = financeiro.interpretar_valor(campo_saldo.value)
        except ValueError:
            campo_saldo.error_text = "Valor inválido. Exemplo: 3.200,00"
            page.update()
            return

        try:
            financeiro.ajustar_saldo_para(session, desejado)
        except Exception:
            avisar("Não foi possível salvar. Tente novamente.", ft.Colors.RED)
            raise

        page.pop_dialog()
        atualizar_numeros()
        avisar("Saldo ajustado!", ft.Colors.GREEN_700)

    dialogo_ajuste = ft.AlertDialog(
        modal=True,
        title=ft.Text("Ajustar saldo"),
        content=ft.Column(
            [
                ft.Text(
                    "Informe quanto você tem na conta agora. O app ajusta o saldo "
                    "inicial para o número bater com o seu banco.",
                    size=13,
                ),
                campo_saldo,
            ],
            tight=True,
            spacing=12,
        ),
        actions=[
            ft.TextButton(content=ft.Text("Cancelar"), on_click=lambda e: page.pop_dialog()),
            ft.TextButton(content=ft.Text("Salvar"), on_click=salvar_ajuste),
        ],
    )

    def abrir_ajuste(e):
        campo_saldo.value = f"{estado['saldo']:.2f}".replace(".", ",")
        campo_saldo.error_text = None
        page.show_dialog(dialogo_ajuste)

    def botao_saldo(texto, icone, acao):
        return ft.TextButton(
            content=ft.Row(
                [ft.Icon(icone, size=18, color=COR_TEMA), ft.Text(texto, weight="bold", color=COR_TEMA)],
                tight=True,
                spacing=6,
            ),
            on_click=acao,
        )

    card_saldo = cartao(
        ft.Column(
            [
                ft.Row(
                    [
                        _icone_redondo(ft.Icons.ACCOUNT_BALANCE, COR_TEMA),
                        ft.Text("Saldo em conta", size=14, color=COR_SUAVE, weight="bold"),
                    ],
                    spacing=10,
                ),
                texto_saldo,
                ft.Row(
                    [
                        botao_saldo("Ver extrato", ft.Icons.RECEIPT_LONG_OUTLINED, ir_para("/gastos")),
                        botao_saldo("Ajustar saldo", ft.Icons.EDIT_OUTLINED, abrir_ajuste),
                    ],
                    spacing=0,
                ),
            ],
            spacing=6,
        ),
        padding=16,
    )

    # ---------------- 3. QUANTO POSSO GASTAR ----------------
    icone_disp = ft.Container()
    titulo_disp = ft.Text("", size=14, weight="bold", color=COR_SUAVE)
    valor_disp = ft.Text("", size=26, weight="bold")
    detalhe_disp = ft.Text("", size=13, weight="bold")
    conta_disp = ft.Text("", size=12, color=COR_SUAVE)
    barra_disp = ft.ProgressBar(value=0, bgcolor=COR_TRILHA, bar_height=8, border_radius=4)

    card_disp = cartao(
        ft.Column(
            [
                ft.Row([icone_disp, ft.Container(content=titulo_disp, expand=True)], spacing=10),
                valor_disp,
                detalhe_disp,
                barra_disp,
                conta_disp,
            ],
            spacing=6,
        ),
        padding=16,
    )

    def preencher_disponivel(d):
        positivo = d.livre >= 0
        cor = COR_OK if positivo else COR_RUIM
        limite = f"a próxima renda ({d.horizonte:%d/%m})" if d.ate_proxima_renda else "o fim do mês"
        dias = _plural(d.dias, "dia", "dias")

        icone_disp.content = _icone_redondo(
            ft.Icons.ACCOUNT_BALANCE_WALLET if positivo else ft.Icons.WARNING_AMBER_ROUNDED, cor
        )
        if positivo:
            titulo_disp.value = f"Você pode gastar até {limite}"
            valor_disp.value = formatar_moeda(d.livre)
            detalhe_disp.value = f"≈ {formatar_moeda(d.por_dia)} por dia · {dias}"
        else:
            titulo_disp.value = f"As contas até {limite} passam do seu saldo"
            valor_disp.value = f"Faltam {formatar_moeda(-d.livre)}"
            detalhe_disp.value = f"{dias} até lá"

        # Barra: quanto do saldo já está comprometido com contas a pagar.
        if d.saldo > 0:
            barra_disp.value = min(float(d.comprometido / d.saldo), 1.0)
        else:
            barra_disp.value = 1.0 if d.comprometido > 0 else 0.0
        barra_disp.color = cor if positivo else COR_RUIM

        conta_disp.value = (
            f"Saldo {formatar_moeda(d.saldo)} − contas a pagar {formatar_moeda(d.comprometido)}"
        )
        valor_disp.color = cor
        detalhe_disp.color = cor

    # ---------------- 2. PRECISA DA SUA ATENÇÃO ----------------
    def linha_conta(item):
        quando, cor = _quando_vence(item.data_vencimento, hoje)
        return _clicavel(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=6, horizontal=4),
                border_radius=10,
                content=ft.Row(
                    [
                        ft.Container(
                            content=ft.Icon(icone_da_categoria(item.categoria), color=ft.Colors.WHITE, size=18),
                            bgcolor=cor_do_tipo(item.tipo),
                            padding=8,
                            border_radius=8,
                        ),
                        ft.Column(
                            [
                                ft.Text(item.titulo or "Sem título", size=14, weight="bold",
                                        max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                ft.Text(quando, size=12, color=cor, weight="bold"),
                            ],
                            spacing=1,
                            expand=True,
                        ),
                        ft.Text(formatar_moeda(item.valor), size=14, weight="bold"),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, color=COR_ICONE_SUAVE),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ),
            ir_para(rota_do_lancamento(item)),
        )

    def linha_receitas():
        n = a_confirmar.quantidade
        texto = (
            "Só entra no saldo depois de marcada como recebida."
            if n == 1 else
            "Só entram no saldo depois de marcadas como recebidas."
        )
        return _clicavel(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=6, horizontal=4),
                border_radius=10,
                content=ft.Row(
                    [
                        ft.Container(
                            content=ft.Icon(ft.Icons.PAYMENTS, color=ft.Colors.WHITE, size=18),
                            bgcolor=ft.Colors.GREEN_700,
                            padding=8,
                            border_radius=8,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    f"{_plural(n, 'receita', 'receitas')} para confirmar "
                                    f"({formatar_moeda(a_confirmar.total)})",
                                    size=14, weight="bold",
                                ),
                                ft.Text(texto, size=12, color=COR_SUAVE),
                            ],
                            spacing=1,
                            expand=True,
                        ),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, color=COR_ICONE_SUAVE),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ),
            ir_para("/pendencias"),
        )

    def secao_atencao():
        """Só aparece quando há algo a fazer; senão, um aviso curto de que está tudo em dia."""
        contas = [
            *alertas.vencidas.itens,
            *alertas.vencem_hoje.itens,
            *sorted(alertas.vencem_em_breve.itens, key=lambda i: i.data_vencimento),
        ]

        if not contas and not a_confirmar.quantidade:
            return cartao(
                ft.Row(
                    [
                        _icone_redondo(ft.Icons.CHECK_CIRCLE_OUTLINE, COR_OK),
                        ft.Column(
                            [
                                ft.Text("Tudo em dia", size=14, weight="bold", color=COR_OK),
                                ft.Text(
                                    f"Nenhuma conta vencida ou vencendo nos próximos "
                                    f"{alertas.dias_antecedencia} dias.",
                                    size=12, color=COR_SUAVE,
                                ),
                            ],
                            spacing=1,
                            expand=True,
                        ),
                    ],
                    spacing=10,
                )
            )

        linhas = []
        if a_confirmar.quantidade:
            linhas.append(linha_receitas())
        linhas += [linha_conta(item) for item in contas[:ITENS_NA_ATENCAO]]

        resumo = []
        if alertas.vencidas.quantidade:
            resumo.append(_plural(alertas.vencidas.quantidade, "vencida", "vencidas"))
        if alertas.vencem_hoje.quantidade:
            n = alertas.vencem_hoje.quantidade
            resumo.append("1 vence hoje" if n == 1 else f"{n} vencem hoje")
        if alertas.vencem_em_breve.quantidade:
            resumo.append(f"{alertas.vencem_em_breve.quantidade} nos próximos {alertas.dias_antecedencia} dias")

        cor = COR_RUIM if alertas.vencidas.quantidade else COR_ATENCAO
        cabecalho = ft.Row(
            [
                _icone_redondo(ft.Icons.NOTIFICATIONS_ACTIVE_OUTLINED, cor),
                ft.Container(
                    content=titulo_secao("Precisa da sua atenção", " · ".join(resumo) or None),
                    expand=True,
                ),
            ],
            spacing=10,
        )

        restantes = len(contas) - ITENS_NA_ATENCAO
        texto_ver = (
            f"Ver todas as pendências (+{restantes})" if restantes > 0 else "Revisar pendências"
        )

        return cartao(
            ft.Column(
                [
                    cabecalho,
                    ft.Divider(height=1, color=COR_DIVISOR),
                    *linhas,
                    ft.Container(
                        alignment=ft.Alignment.CENTER_RIGHT,
                        content=ft.TextButton(
                            content=ft.Text(texto_ver, weight="bold", color=COR_TEMA),
                            on_click=ir_para("/pendencias"),
                        ),
                    ),
                ],
                spacing=4,
            ),
            padding=16,
        )

    # ---------------- 4. ACESSO RÁPIDO ----------------
    def resumo_pendencias():
        n = alertas.quantidade_total + a_confirmar.quantidade
        return ("Em dia", COR_OK) if n == 0 else (_plural(n, "item", "itens"), COR_ATENCAO)

    def resumo_metas():
        reserva = next((p for p in metas if p.tipo == m.TIPO_RESERVA), None)
        if reserva is None:
            return "Criar reserva", COR_ATENCAO
        return f"Reserva {reserva.fracao:.0%}", COR_OK if reserva.concluida else COR_SUAVE

    def atalho(titulo, icone, cor, subtitulo, cor_sub, rota):
        """Botão do 'acesso rápido': ícone redondo, nome e um resumo de uma linha."""
        return _clicavel(
            ft.Container(
                expand=True,
                padding=ft.Padding.symmetric(vertical=6, horizontal=2),
                border_radius=12,
                content=ft.Column(
                    [
                        _icone_redondo(icone, cor, tamanho=24),
                        ft.Text(titulo, size=12, weight="bold", text_align=ft.TextAlign.CENTER,
                                max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(subtitulo, size=11, color=cor_sub, text_align=ft.TextAlign.CENTER,
                                max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ),
            ir_para(rota),
        )

    sub_pend, cor_pend = resumo_pendencias()
    sub_metas, cor_metas = resumo_metas()

    atalhos = cartao(
        ft.Row(
            [
                atalho("Planejar", ft.Icons.PIE_CHART_OUTLINE, ft.Colors.BLUE_700,
                       "Orçamento", COR_SUAVE, "/planejamento"),
                atalho("Pendências", ft.Icons.FACT_CHECK_OUTLINED, ft.Colors.ORANGE_700,
                       sub_pend, cor_pend, "/pendencias"),
                atalho("Cartões", ft.Icons.CREDIT_CARD, ft.Colors.PURPLE_700,
                       "Faturas", COR_SUAVE, "/cartoes"),
                atalho("Metas", ft.Icons.SAVINGS_OUTLINED, ft.Colors.TEAL_700,
                       sub_metas, cor_metas, "/metas"),
            ],
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
        padding=ft.Padding.symmetric(vertical=10, horizontal=6),
    )

    # ---------------- MONTAGEM ----------------
    def atualizar_numeros():
        novo = financeiro.painel_do_mes(session)
        estado["saldo"] = novo.saldo
        preencher_saldo(novo.saldo)
        preencher_disponivel(novo.disponivel)
        page.update()

    preencher_saldo(painel.saldo)
    preencher_disponivel(painel.disponivel)

    return ft.Column(
        [
            card_saldo,
            secao_atencao(),
            card_disp,
            atalhos,
            ft.Container(height=8),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
