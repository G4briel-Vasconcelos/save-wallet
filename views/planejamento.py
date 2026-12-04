"""
Tela "Planejamento": orçamento do mês por prioridade (50/30/20 configurável),
quanto foi gasto x guardado e os compromissos dos próximos meses.
"""

import flet as ft

from core import planejamento as pl
from core.mes import mes_anterior, mes_atual, mes_seguinte, rotulo_mes
from core.utils import CORES_SUBCATEGORIAS, SUBCATEGORIAS, formatar_moeda
from views.comum import cartao, tela_com_voltar, titulo_secao
from views.tema import COR_TEXTO_SUAVE, COR_TRILHA, COR_POSITIVO, COR_NEGATIVO

COR_OK = COR_POSITIVO
COR_ATENCAO = ft.Colors.AMBER_800
COR_RUIM = COR_NEGATIVO
ABREV = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")


def planejamento_view(page, session):
    estado = {"mes": mes_atual()}
    raiz = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def avisar(mensagem, cor=ft.Colors.GREEN_700):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    # ---------------- ORÇAMENTO ----------------
    def linha_orcamento(l: pl.LinhaOrcamento):
        situacao = l.situacao
        cor = {"ok": COR_OK, "atencao": COR_ATENCAO, "estourou": COR_RUIM, "falta": COR_ATENCAO}[situacao]

        if l.eh_meta:
            detalhe = (
                f"Meta batida! {formatar_moeda(l.excesso)} acima" if situacao == "ok" and l.excesso
                else "Meta batida!" if situacao == "ok"
                else f"Faltam {formatar_moeda(l.restante)} para a meta"
            )
        else:
            detalhe = (
                f"Passou {formatar_moeda(l.excesso)} do limite" if situacao == "estourou"
                else f"Ainda cabem {formatar_moeda(l.restante)}"
            )

        return ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(width=10, height=10, border_radius=5,
                                     bgcolor=CORES_SUBCATEGORIAS.get(l.prioridade)),
                        ft.Text(f"{l.prioridade} ({l.percentual}%)", size=14, weight="bold", expand=True),
                        ft.Text(f"{formatar_moeda(l.usado)} de {formatar_moeda(l.limite)}", size=13),
                    ],
                ),
                ft.ProgressBar(value=min(l.fracao, 1.0), color=cor, bgcolor=COR_TRILHA,
                               bar_height=8, border_radius=4),
                ft.Text(detalhe, size=12, color=cor, weight="bold"),
            ],
            spacing=4,
        )

    def abrir_edicao_percentuais(e):
        atuais = pl.ler_percentuais(session)
        campos = {
            sub: ft.TextField(label=f"{sub} (%)", value=str(atuais[sub]), width=200,
                              keyboard_type=ft.KeyboardType.NUMBER)
            for sub in SUBCATEGORIAS
        }
        erro = ft.Text("", color=COR_RUIM, size=12)

        def salvar(ev):
            try:
                pl.gravar_percentuais(session, {s: (c.value or "0").strip() for s, c in campos.items()})
            except ValueError as err:
                erro.value = str(err)
                page.update()
                return
            page.pop_dialog()
            avisar("Orçamento atualizado!")
            montar()

        def padrao(ev):
            for sub, campo in campos.items():
                campo.value = str(pl.PERCENTUAIS_PADRAO[sub])
            page.update()

        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Percentuais do orçamento"),
            content=ft.Column(
                [
                    ft.Text("Quanto da renda do mês vai para cada prioridade. "
                            "Essencial e Não Essencial são tetos; Investimentos é meta.", size=13),
                    *campos.values(),
                    erro,
                ],
                tight=True,
                spacing=10,
            ),
            actions=[
                ft.TextButton(content=ft.Text("Usar 50/30/20"), on_click=padrao),
                ft.TextButton(content=ft.Text("Cancelar"), on_click=lambda ev: page.pop_dialog()),
                ft.TextButton(content=ft.Text("Salvar"), on_click=salvar),
            ],
        ))

    def card_orcamento(o: pl.Orcamento):
        if o.renda <= 0:
            corpo = [ft.Text("Cadastre as receitas deste mês para o app calcular o orçamento.",
                             size=13, color=COR_TEXTO_SUAVE)]
        else:
            corpo = [linha_orcamento(l) for l in o.linhas]
            if o.sem_prioridade:
                corpo.append(ft.Text(f"Gastos sem prioridade: {formatar_moeda(o.sem_prioridade)}",
                                     size=12, color=COR_TEXTO_SUAVE))

        return cartao(ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            content=titulo_secao("Orçamento do mês", f"Renda prevista: {formatar_moeda(o.renda)}"),
                            expand=True,
                        ),
                        ft.IconButton(ft.Icons.TUNE, tooltip="Mudar percentuais", on_click=abrir_edicao_percentuais),
                    ]
                ),
                *corpo,
            ],
            spacing=10,
        ))

    # ---------------- GASTEI x GUARDEI ----------------
    def card_gastei_guardei(o: pl.Orcamento):
        taxa = o.taxa_poupanca * 100
        cor_taxa = COR_OK if taxa >= 20 else COR_ATENCAO if taxa >= 10 else COR_RUIM
        sobra = o.renda - o.consumo - o.guardado

        def bloco(rotulo, valor, cor):
            return ft.Column(
                [ft.Text(rotulo, size=11, color=COR_TEXTO_SUAVE),
                 ft.Text(valor, size=15, weight="bold", color=cor)],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )

        return cartao(ft.Column(
            [
                titulo_secao("Gastei x Guardei", "Investimento não é consumo: aparece separado."),
                ft.Row(
                    [
                        bloco("Gastei", formatar_moeda(o.consumo), COR_RUIM),
                        bloco("Guardei", formatar_moeda(o.guardado), COR_OK),
                        bloco("Sobra prevista", formatar_moeda(sobra), COR_OK if sobra >= 0 else COR_RUIM),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_AROUND,
                ),
                ft.Text(
                    f"Taxa de poupança: {taxa:.1f}%".replace(".", ",")
                    + (" (boa: 20% ou mais)" if taxa < 20 else ""),
                    size=13, weight="bold", color=cor_taxa,
                ),
            ],
            spacing=10,
        ))

    # ---------------- COMPROMISSOS FUTUROS ----------------
    def card_compromissos(lista):
        maior = max((c.total for c in lista), default=0) or 1

        linhas = [
            ft.Row(
                [
                    ft.Text(f"{ABREV[c.mes - 1]}/{str(c.ano)[2:]}", width=52, size=12, weight="bold"),
                    ft.Container(
                        content=ft.ProgressBar(value=float(c.total / maior), color=ft.Colors.RED_ACCENT_400,
                                               bgcolor=COR_TRILHA, bar_height=10, border_radius=5),
                        expand=True,
                    ),
                    ft.Text(formatar_moeda(c.total), size=12, width=95, text_align=ft.TextAlign.RIGHT),
                ],
                tooltip=(f"Parcelas {formatar_moeda(c.parcelas)} · Fixos {formatar_moeda(c.fixos)}"
                         f" · Cartão à vista {formatar_moeda(c.cartao)}"),
            )
            for c in lista
        ]

        if not any(c.total for c in lista):
            linhas = [ft.Text("Nenhuma parcela ou gasto fixo pendente nos próximos meses.",
                              size=13, color=COR_TEXTO_SUAVE)]

        return cartao(ft.Column(
            [
                titulo_secao(
                    "Compromissos dos próximos 12 meses",
                    "Parcelas, gastos fixos e faturas do cartão ainda não pagos. Antes de parcelar algo novo, olhe aqui.",
                ),
                *linhas,
            ],
            spacing=6,
        ))

    # ---------------- MONTAGEM ----------------
    def trocar_mes(funcao):
        def handler(e):
            estado["mes"] = funcao(*estado["mes"]) if funcao else mes_atual()
            montar()
        return handler

    def montar():
        ano, mes = estado["mes"]
        orcamento = pl.orcamento_do_mes(session, ano, mes)

        raiz.controls = [
            ft.Row(
                [
                    ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Mês anterior", on_click=trocar_mes(mes_anterior)),
                    ft.TextButton(content=ft.Text(rotulo_mes(ano, mes), size=16, weight="bold"),
                                  tooltip="Voltar ao mês atual", on_click=trocar_mes(None)),
                    ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Próximo mês", on_click=trocar_mes(mes_seguinte)),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            card_orcamento(orcamento),
            card_gastei_guardei(orcamento),
            card_compromissos(pl.compromissos_futuros(session)),
        ]
        page.update()

    montar()
    return tela_com_voltar(page, "/planejamento", "Planejamento", raiz)
