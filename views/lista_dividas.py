from datetime import date

import flet as ft
from sqlalchemy import or_

from components.components import criar_divida
from core import financeiro
from core.mes import mes_atual
from core.models import Produto
from core.utils import TIPO_DESPESA, TIPO_RECEITA, formatar_moeda
from views.seletor_mes import seletor_de_mes
from views.tema import COR_CARTAO, COR_TEXTO_SUAVE, COR_POSITIVO, COR_NEGATIVO, COR_SOMBRA

# Mês que está sendo olhado. Fica guardado aqui (e não dentro da função) para a lista
# continuar no mesmo mês depois de abrir um lançamento (detalhes/editar) e voltar.
# Tocar no nome do mês volta para o mês atual.
_mes_escolhido = {"valor": None}


def lista_divida(page, session):
    if _mes_escolhido["valor"] is None:
        _mes_escolhido["valor"] = mes_atual()

    divida_list = ft.ListView(expand=True, spacing=10, padding=10)

    texto_info = ft.Text("", size=12, color=COR_TEXTO_SUAVE)

    # Filtro de tipo/situação ativo (combina com o mês). Guardado para a lista
    # continuar filtrada ao trocar de mês.
    estado = {"filtro": None, "nome": "Todas"}

    # ---------------- RESUMO DO MÊS ----------------
    txt_receitas = ft.Text("", size=14, weight="bold", color=COR_POSITIVO)
    txt_despesas = ft.Text("", size=14, weight="bold", color=COR_NEGATIVO)
    txt_resultado = ft.Text("", size=14, weight="bold")

    def bloco_resumo(rotulo, texto_valor):
        return ft.Column(
            [ft.Text(rotulo, size=11, color=COR_TEXTO_SUAVE), texto_valor],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    resumo_mes = ft.Container(
        padding=10,
        border_radius=12,
        bgcolor=COR_CARTAO,
        content=ft.Row(
            [
                bloco_resumo("Receitas", txt_receitas),
                bloco_resumo("Despesas", txt_despesas),
                bloco_resumo("Resultado", txt_resultado),
            ],
            alignment=ft.MainAxisAlignment.SPACE_AROUND,
        ),
    )

    # ---------------- NAVEGAÇÃO POR MÊS ----------------
    # Mesmo seletor do Calendário: setas, toque no nome para escolher mês/ano
    # e "Mês atual" para voltar ao mês de hoje.
    caixa_seletor = ft.Container()

    def ir_para_mes(ano, mes):
        _mes_escolhido["valor"] = (ano, mes)
        recarregar()

    def ir_mes_atual(e):
        _mes_escolhido["valor"] = mes_atual()
        recarregar()

    # ---------------- LISTA ----------------
    def criar_card_divida(produto):
        async def abrir_detalhes(e):
            await page.push_route(f"/detalhes/{produto.id}")

        return ft.Container(
            content=criar_divida(produto),
            on_click=abrir_detalhes,
            ink=True,
            bgcolor=COR_CARTAO,
            padding=20,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=COR_SOMBRA,
                offset=ft.Offset(0, 4),
            ),
        )

    def recarregar():
        """Redesenha a lista com o mês escolhido + o filtro ativo."""
        ano, mes = _mes_escolhido["valor"]
        inicio, fim = financeiro.intervalo_do_mes(ano, mes)
        caixa_seletor.content = seletor_de_mes(
            page, ano, mes, ir_para_mes, texto_atalho="Mês atual", ao_atalho=ir_mes_atual
        )

        query = session.query(Produto).filter(
            Produto.data_vencimento >= inicio,
            Produto.data_vencimento < fim,
        )

        if estado["filtro"] is not None:
            query = query.filter(estado["filtro"])

        produtos = query.order_by(Produto.data_vencimento.asc(), Produto.id.asc()).all()

        divida_list.controls.clear()

        if not produtos:
            divida_list.controls.append(
                ft.Container(
                    padding=30,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Nenhuma transação neste mês"
                        + ("" if estado["filtro"] is None else " com este filtro"),
                        color=COR_TEXTO_SUAVE,
                    ),
                )
            )

        for p in produtos:
            divida_list.controls.append(criar_card_divida(p))

        # O resumo é sempre do mês inteiro, independente do filtro da lista.
        resumo = financeiro.resumo_do_mes(session, ano, mes, date.today())
        txt_receitas.value = formatar_moeda(resumo.receitas_previstas)
        txt_despesas.value = formatar_moeda(resumo.despesas_previstas)
        txt_resultado.value = formatar_moeda(resumo.resultado_previsto)
        txt_resultado.color = (
            COR_POSITIVO if resumo.resultado_previsto >= 0 else COR_NEGATIVO
        )

        texto_info.value = f"{len(produtos)} transação(ões) · {estado['nome']}"
        page.update()

    def definir_filtro(filtro, nome):
        estado["filtro"] = filtro
        estado["nome"] = nome
        recarregar()

    def filtrar_pago(e):
        definir_filtro((Produto.tipo == TIPO_DESPESA) & (Produto.pago.is_(True)), "Quitadas")

    def filtrar_nao_pago(e):
        # Mesma regra do core/financeiro.py: pago vazio (None) também é pendente.
        definir_filtro(
            (Produto.tipo == TIPO_DESPESA)
            & or_(Produto.pago.is_(False), Produto.pago.is_(None)),
            "Pendentes",
        )

    def filtrar_receitas(e):
        definir_filtro(Produto.tipo == TIPO_RECEITA, "Receitas")

    def mostrar_todas(e=None):
        definir_filtro(None, "Todas")

    filtros_row = ft.Row(
        [
            ft.Button(
                content="Quitado", on_click=filtrar_pago,
                bgcolor=ft.Colors.RED_ACCENT_700, color="white",
            ),
            ft.Button(
                content="Pendente", on_click=filtrar_nao_pago,
                bgcolor=ft.Colors.RED_ACCENT_700, color="white",
            ),
            ft.Button(
                content="Receitas", on_click=filtrar_receitas,
                bgcolor=ft.Colors.GREEN_ACCENT_700, color="white",
            ),
            ft.IconButton(
                icon=ft.Icons.REFRESH,
                tooltip="Mostrar todas",
                on_click=mostrar_todas,
            ),
        ],
        scroll=ft.ScrollMode.AUTO,
    )

    layout = ft.Column(
        [caixa_seletor, resumo_mes, texto_info, filtros_row, divida_list],
        spacing=10,
        expand=True,
    )

    recarregar()

    return layout
