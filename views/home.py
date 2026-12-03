from datetime import date

import flet as ft

from core import financeiro
from core.mes import rotulo_mes
from core.utils import formatar_moeda


def _plural(quantidade, singular, plural):
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def home_view(page, session):
    hoje = date.today()

    # Uma leitura da tabela alimenta saldo, "quanto posso gastar" e resumo do mês.
    painel = financeiro.painel_do_mes(session, hoje)
    # Os vencimentos têm aviso próprio, abaixo do cabeçalho.
    alertas = financeiro.alertas_de_vencimento(session)
    # Receitas cuja data chegou mas que ainda não foram confirmadas (ex.: salário atrasado).
    a_confirmar = financeiro.receitas_para_confirmar(session, hoje)

    # Último saldo mostrado (usado para pré-preencher o ajuste de saldo).
    estado = {"saldo": painel.saldo}

    def avisar(mensagem, cor=None):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem), bgcolor=cor))

    async def abrir_pendencias(e):
        await page.push_route("/pendencias")

    async def abrir_planejamento(e):
        await page.push_route("/planejamento")

    async def abrir_cartoes(e):
        await page.push_route("/cartoes")

    # ---------------- QUANTO POSSO GASTAR ----------------
    icone_disp = ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, size=22)
    titulo_disp = ft.Text("", size=13, weight="bold")
    valor_disp = ft.Text("", size=28, weight="bold")
    detalhe_disp = ft.Text("", size=12, color=ft.Colors.GREY_800)
    conta_disp = ft.Text("", size=12, color=ft.Colors.GREY_700)

    card_disp = ft.Container(
        padding=12,
        border_radius=12,
        content=ft.Row(
            [
                icone_disp,
                ft.Column(
                    [titulo_disp, valor_disp, detalhe_disp, conta_disp],
                    expand=True,
                    spacing=2,
                ),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
    )

    def preencher_disponivel(d):
        positivo = d.livre >= 0
        cor = ft.Colors.GREEN_700 if positivo else ft.Colors.RED_700

        limite = (
            f"a próxima renda ({d.horizonte:%d/%m})"
            if d.ate_proxima_renda
            else "o fim do mês"
        )
        dias = _plural(d.dias, "dia", "dias")

        if positivo:
            titulo_disp.value = f"Você pode gastar até {limite}"
            valor_disp.value = formatar_moeda(d.livre)
            detalhe_disp.value = f"≈ {formatar_moeda(d.por_dia)} por dia · {dias}"
        else:
            titulo_disp.value = f"As contas até {limite} passam do seu saldo"
            valor_disp.value = f"Faltam {formatar_moeda(-d.livre)}"
            detalhe_disp.value = f"{dias} até lá"

        conta_disp.value = (
            f"Saldo {formatar_moeda(d.saldo)} − contas a pagar {formatar_moeda(d.comprometido)}"
        )

        titulo_disp.color = cor
        valor_disp.color = cor
        icone_disp.color = cor
        card_disp.bgcolor = ft.Colors.with_opacity(0.10, cor)
        card_disp.border = ft.Border.all(1, ft.Colors.with_opacity(0.4, cor))

    # ---------------- RESUMO DO MÊS ----------------
    txt_receitas = ft.Text("", size=14, weight="bold", color=ft.Colors.GREEN_700)
    txt_despesas = ft.Text("", size=14, weight="bold", color=ft.Colors.RED_700)
    txt_resultado = ft.Text("", size=14, weight="bold")

    def preencher_mes(r):
        txt_receitas.value = formatar_moeda(r.receitas_previstas)
        txt_despesas.value = formatar_moeda(r.despesas_previstas)
        txt_resultado.value = formatar_moeda(r.resultado_previsto)
        txt_resultado.color = (
            ft.Colors.GREEN_700 if r.resultado_previsto >= 0 else ft.Colors.RED_700
        )

    def bloco_mes(rotulo, texto_valor):
        return ft.Column(
            [ft.Text(rotulo, size=11, color=ft.Colors.GREY_600), texto_valor],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    card_mes = ft.Container(
        padding=12,
        border_radius=12,
        bgcolor=ft.Colors.GREY_100,
        content=ft.Column(
            [
                ft.Text(
                    f"{rotulo_mes(hoje.year, hoje.month)} (previsto)",
                    size=13,
                    weight="bold",
                ),
                ft.Row(
                    [
                        bloco_mes("Receitas", txt_receitas),
                        bloco_mes("Despesas", txt_despesas),
                        bloco_mes("Resultado", txt_resultado),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_AROUND,
                ),
            ],
            spacing=8,
        ),
    )

    # ---------------- SALDO + AJUSTE ----------------
    texto_saldo = ft.Text(
        formatar_moeda(painel.saldo), color="white", size=36, weight="bold"
    )

    def atualizar_numeros():
        novo = financeiro.painel_do_mes(session)
        estado["saldo"] = novo.saldo
        texto_saldo.value = formatar_moeda(novo.saldo)
        preencher_disponivel(novo.disponivel)
        preencher_mes(novo.resumo_mes)
        page.update()

    campo_saldo = ft.TextField(
        label="Saldo atual na conta",
        hint_text="Ex.: 3.200,00",
        keyboard_type=ft.KeyboardType.TEXT,  # TEXT (e não NUMBER) para aceitar "-"
    )

    def cancelar_ajuste(e):
        page.pop_dialog()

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
            ft.TextButton(content=ft.Text("Cancelar"), on_click=cancelar_ajuste),
            ft.TextButton(content=ft.Text("Salvar"), on_click=salvar_ajuste),
        ],
    )

    def abrir_ajuste(e):
        campo_saldo.value = f"{estado['saldo']:.2f}".replace(".", ",")
        campo_saldo.error_text = None
        page.show_dialog(dialogo_ajuste)

    preencher_disponivel(painel.disponivel)
    preencher_mes(painel.resumo_mes)

    # ---------------- AVISO DE VENCIMENTOS ----------------
    def criar_aviso_vencimentos():
        """Card discreto: só aparece quando há conta vencida ou perto de vencer."""
        if not alertas.tem_alertas:
            return None

        partes = []

        if alertas.vencidas.quantidade:
            partes.append(_plural(alertas.vencidas.quantidade, "vencida", "vencidas"))
        if alertas.vencem_hoje.quantidade:
            n = alertas.vencem_hoje.quantidade
            partes.append("1 vence hoje" if n == 1 else f"{n} vencem hoje")
        if alertas.vencem_em_breve.quantidade:
            partes.append(
                f"{alertas.vencem_em_breve.quantidade} em até {alertas.dias_antecedencia} dias"
            )

        # Vermelho se já há conta vencida; âmbar se ainda é só um aviso.
        cor = ft.Colors.RED_700 if alertas.vencidas.quantidade else ft.Colors.AMBER_800

        return ft.Container(
            padding=12,
            border_radius=12,
            ink=True,
            bgcolor=ft.Colors.with_opacity(0.10, cor),
            border=ft.Border.all(1, ft.Colors.with_opacity(0.4, cor)),
            on_click=abrir_pendencias,
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.NOTIFICATIONS_ACTIVE_OUTLINED, color=cor, size=22),
                    ft.Column(
                        [
                            ft.Text("Contas para ficar de olho", size=13, weight="bold", color=cor),
                            ft.Text("  •  ".join(partes), size=12, color=ft.Colors.GREY_800),
                        ],
                        expand=True,
                        spacing=2,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=cor),
                ],
                spacing=10,
            ),
        )

    def criar_aviso_receitas():
        """Lembra de confirmar receitas: até lá elas não entram no saldo."""
        if not a_confirmar.quantidade:
            return None

        cor = ft.Colors.GREEN_800
        n = a_confirmar.quantidade
        texto = (
            f"{_plural(n, 'receita', 'receitas')} ({formatar_moeda(a_confirmar.total)}) "
            + (
                "ainda não foi confirmada. Só entra no saldo depois de marcada como recebida."
                if n == 1
                else "ainda não foram confirmadas. Só entram no saldo depois de marcadas como recebidas."
            )
        )

        return ft.Container(
            padding=12,
            border_radius=12,
            ink=True,
            bgcolor=ft.Colors.with_opacity(0.10, cor),
            border=ft.Border.all(1, ft.Colors.with_opacity(0.4, cor)),
            on_click=abrir_pendencias,
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.SAVINGS_OUTLINED, color=cor, size=22),
                    ft.Column(
                        [
                            ft.Text("Receitas a confirmar", size=13, weight="bold", color=cor),
                            ft.Text(texto, size=12, color=ft.Colors.GREY_800),
                        ],
                        expand=True,
                        spacing=2,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=cor),
                ],
                spacing=10,
            ),
        )

    async def abrir_extrato(e):
        await page.push_route("/gastos")

    cabecalho = ft.Container(
        bgcolor=ft.Colors.RED_ACCENT_700,
        content=ft.SafeArea(
            content=ft.Container(
                padding=10,
                content=ft.Column(
                    [
                        ft.Text("Save Wallet", color="white", size=22, weight="bold"),
                        ft.Container(
                            width=float("inf"),
                            alignment=ft.Alignment.CENTER,
                            content=ft.Column(
                                [
                                    ft.Text(
                                        "Saldo em conta",
                                        color=ft.Colors.WHITE,
                                        size=18,
                                        weight="bold",
                                    ),
                                    texto_saldo,
                                    ft.Row(
                                        [
                                            ft.TextButton(
                                                content=ft.Text(
                                                    "Acessar Extrato",
                                                    color="white",
                                                    weight="bold",
                                                ),
                                                on_click=abrir_extrato,
                                            ),
                                            ft.TextButton(
                                                content=ft.Text(
                                                    "Ajustar saldo",
                                                    color="white",
                                                    weight="bold",
                                                ),
                                                on_click=abrir_ajuste,
                                            ),
                                        ],
                                        alignment=ft.MainAxisAlignment.CENTER,
                                        spacing=0,
                                    ),
                                ],
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                spacing=5,
                            ),
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.START,
                ),
            )
        ),
    )

    def atalho(texto, icone, acao):
        return ft.OutlinedButton(
            content=ft.Column([ft.Icon(icone, size=20), ft.Text(texto, weight="bold", size=12)],
                              tight=True, spacing=2,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            style=ft.ButtonStyle(padding=ft.Padding.symmetric(vertical=8, horizontal=4)),
            on_click=acao,
            expand=True,
        )

    atalhos = ft.Row(
        [
            atalho("Planejamento", ft.Icons.PIE_CHART_OUTLINE, abrir_planejamento),
            atalho("Pendências", ft.Icons.FACT_CHECK_OUTLINED, abrir_pendencias),
            atalho("Cartões", ft.Icons.CREDIT_CARD, abrir_cartoes),
        ],
        spacing=8,
    )

    avisos = [a for a in (criar_aviso_vencimentos(), criar_aviso_receitas()) if a]

    # O aviso de vencimento vem primeiro: é o que exige ação. Depois, o que dá para gastar.
    corpo = ft.Container(
        padding=16,
        content=ft.Column(
            [*avisos, card_disp, card_mes, atalhos],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )

    return ft.Column(
        [cabecalho, corpo],
        spacing=0,
        scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )