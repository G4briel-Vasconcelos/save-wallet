import math

import flet as ft
import flet_charts as fch

from datetime import datetime
from sqlalchemy import extract, func

from core.models import Produto
from core.utils import (
    COR_CATEGORIA_PADRAO,
    CORES_CATEGORIAS,
    CORES_SUBCATEGORIAS,
    SUBCATEGORIAS,
    formatar_moeda,
)


MESES = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}


def formatar_compacto(valor: float) -> str:
    """1500 -> 1,5k | 250 -> 250 (rótulos curtos do eixo Y)."""
    if valor >= 1000:
        return f"{valor / 1000:.1f}k".replace(".", ",")
    return f"{valor:.0f}"


def teto_agradavel(valor: float) -> float:
    """Arredonda o topo do gráfico para um número 'redondo' divisível por 4."""
    if valor <= 0:
        return 100

    magnitude = 10 ** math.floor(math.log10(valor))

    for fator in (1, 2, 4, 8, 10):
        if valor <= fator * magnitude:
            return fator * magnitude

    return 10 * magnitude


def criar_legenda(cor: str, texto: str):
    """Bolinha colorida + nome (legenda feita com controles do Flet)."""
    return ft.Row(
        controls=[
            ft.Container(width=10, height=10, bgcolor=cor, border_radius=5),
            ft.Text(texto, size=12, color=ft.Colors.WHITE_70, weight="w500"),
        ],
        spacing=6,
        tight=True,
    )


def criar_card_resumo(titulo: str, valor: str, cor: str, icone):
    """
    Cria um card pequeno de resumo financeiro.
    """

    return ft.Container(
        expand=True,
        padding=16,
        border_radius=22,
        bgcolor="#111827",
        shadow=ft.BoxShadow(
            blur_radius=14,
            color=ft.Colors.with_opacity(0.16, ft.Colors.BLACK),
            offset=ft.Offset(0, 6),
        ),
        content=ft.Row(
            controls=[
                ft.Container(
                    width=42,
                    height=42,
                    border_radius=14,
                    bgcolor=ft.Colors.with_opacity(0.15, cor),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(
                        icone,
                        color=cor,
                        size=22,
                    ),
                ),
                ft.Column(
                    controls=[
                        ft.Text(
                            titulo,
                            size=12,
                            color=ft.Colors.WHITE_54,
                            weight="bold",
                        ),
                        ft.Text(
                            valor,
                            size=17,
                            color="white",
                            weight="w800",
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def mostrar_graficos(page: ft.Page, session):
    """
    Tela de gráficos financeiros.

    Interações principais:
    - Selecionar ano pelo Dropdown.
    - Selecionar mês pelos chips horizontais.
    - Selecionar categoria pelos chips horizontais.
    - Atualizar gráfico donut e lista automaticamente.
    """

    ano_atual = datetime.now().year

    estado = {
        "ano": ano_atual,
        "mes": datetime.now().month,
        "categoria": None,
    }

    # ============================================================
    # CONTROLES PRINCIPAIS
    # ============================================================

    cards_resumo = ft.ResponsiveRow(
        columns=12,
        spacing=12,
        run_spacing=12,
    )

    grafico_evolucao_container = ft.Container(
        padding=15,
        border_radius=24,
        bgcolor="#111827",
        shadow=ft.BoxShadow(
            blur_radius=18,
            color=ft.Colors.with_opacity(0.18, ft.Colors.BLACK),
            offset=ft.Offset(0, 8),
        ),
    )

    grafico_categoria_container = ft.Container(
        padding=15,
        border_radius=24,
        bgcolor="#111827",
        shadow=ft.BoxShadow(
            blur_radius=18,
            color=ft.Colors.with_opacity(0.18, ft.Colors.BLACK),
            offset=ft.Offset(0, 8),
        ),
    )

    filtros_meses = ft.Row(
        scroll=ft.ScrollMode.AUTO,
        spacing=8,
    )

    filtros_categorias = ft.Row(
        scroll=ft.ScrollMode.AUTO,
        spacing=8,
    )

    lista_transacoes = ft.ListView(
        expand=True,
        spacing=10,
        padding=10,
    )

    titulo_categoria = ft.Text(
        "Categorias do mês",
        size=18,
        weight="bold",
        color="white",
    )

    titulo_lista = ft.Text(
        "Transações do mês",
        size=18,
        weight="bold",
        color="white",
    )

    # ============================================================
    # CONSULTAS AO BANCO
    # ============================================================

    def buscar_anos_disponiveis():
        """
        Busca os anos existentes nas transações.
        Se o banco estiver vazio, retorna o ano atual.
        """

        resultado = session.query(
            extract("year", Produto.data_vencimento)
        ).filter(
            Produto.data_vencimento.isnot(None)
        ).distinct().order_by(
            extract("year", Produto.data_vencimento).desc()
        ).all()

        anos = []

        for item in resultado:
            ano = item[0]

            if ano:
                anos.append(int(ano))

        if not anos:
            anos.append(ano_atual)

        return anos

    def buscar_gastos_por_mes_e_subcategoria():
        """
        Agrupa gastos por mês e subcategoria.

        Retorno:
        {
            1: {"Essencial": 1200, "Não Essencial": 400},
            2: {"Investimentos": 300}
        }
        """

        resultado = session.query(
            extract("month", Produto.data_vencimento).label("mes"),
            Produto.sub_categoria,
            func.sum(Produto.preco).label("total"),
        ).filter(
            Produto.tipo == "Despesa",
            extract("year", Produto.data_vencimento) == estado["ano"],
        ).group_by(
            "mes",
            Produto.sub_categoria,
        ).all()

        dados = {}

        for mes_texto, sub_categoria, total in resultado:
            if not mes_texto:
                continue

            mes = int(mes_texto)
            sub = sub_categoria or "Sem subcategoria"

            if mes not in dados:
                dados[mes] = {}

            dados[mes][sub] = abs(total or 0)

        return dados

    def buscar_gastos_por_categoria_no_mes():
        """
        Agrupa despesas do mês selecionado por categoria.
        """

        resultado = session.query(
            Produto.categoria,
            func.sum(Produto.preco).label("total"),
        ).filter(
            Produto.tipo == "Despesa",
            extract("year", Produto.data_vencimento) == estado["ano"],
            extract("month", Produto.data_vencimento) == estado["mes"],
        ).group_by(
            Produto.categoria
        ).all()

        return {
            categoria or "Sem categoria": abs(total or 0)
            for categoria, total in resultado
            if total
        }

    def buscar_transacoes_do_mes():
        """
        Busca transações do mês selecionado.
        Se uma categoria estiver selecionada, filtra também por categoria.
        """

        query = session.query(Produto).filter(
            Produto.tipo == "Despesa",
            extract("year", Produto.data_vencimento) == estado["ano"],
            extract("month", Produto.data_vencimento) == estado["mes"],
        )

        if estado["categoria"]:
            query = query.filter(
                Produto.categoria == estado["categoria"]
            )

        return query.order_by(
            Produto.data_vencimento.asc()
        ).all()

    def calcular_resumo_mes():
        """
        Calcula os dados principais do mês selecionado.
        """

        despesas = session.query(
            func.sum(Produto.preco)
        ).filter(
            Produto.tipo == "Despesa",
            extract("year", Produto.data_vencimento) == estado["ano"],
            extract("month", Produto.data_vencimento) == estado["mes"],
        ).scalar() or 0

        receitas = session.query(
            func.sum(Produto.preco)
        ).filter(
            Produto.tipo == "Receita",
            extract("year", Produto.data_vencimento) == estado["ano"],
            extract("month", Produto.data_vencimento) == estado["mes"],
        ).scalar() or 0

        despesas_absolutas = abs(despesas)
        saldo_mes = receitas - despesas_absolutas

        return {
            "receitas": receitas,
            "despesas": despesas_absolutas,
            "saldo": saldo_mes,
        }

    # ============================================================
    # COMPONENTES INTERATIVOS
    # ============================================================

    def criar_chip(
        texto: str,
        selecionado: bool,
        on_click,
        cor_ativa: str = "#EF4444",
    ):
        """
        Chip clicável reutilizável.
        """

        return ft.Container(
            content=ft.Text(
                texto,
                color="white" if selecionado else ft.Colors.WHITE_70,
                weight="bold",
                size=13,
            ),
            padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            border_radius=30,
            bgcolor=cor_ativa if selecionado else "#1F2937",
            ink=True,
            on_click=on_click,
        )

    def selecionar_mes(numero_mes: int):
        """
        Atualiza o mês selecionado.
        Também limpa o filtro de categoria.
        """

        estado["mes"] = numero_mes
        estado["categoria"] = None

        dados_categoria = buscar_gastos_por_categoria_no_mes()

        renderizar_resumo()
        renderizar_filtros_meses()
        renderizar_grafico_categoria(dados_categoria)
        renderizar_filtros_categorias(dados_categoria)
        renderizar_lista_transacoes()

        page.update()

    def selecionar_categoria(categoria):
        """
        Atualiza categoria selecionada.
        """

        estado["categoria"] = categoria

        renderizar_filtros_categorias()
        renderizar_lista_transacoes()

        page.update()

    def trocar_ano(e):
        """
        Atualiza o ano selecionado pelo Dropdown.
        """

        if not e.control.value:
            return

        estado["ano"] = int(e.control.value)
        estado["categoria"] = None

        renderizar_tela()

        page.update()

    # ============================================================
    # RENDERIZAÇÕES
    # ============================================================

    def renderizar_resumo():
        """
        Renderiza cards de resumo do mês.
        """

        resumo = calcular_resumo_mes()

        saldo_cor = "#22C55E" if resumo["saldo"] >= 0 else "#EF4444"

        cards_resumo.controls.clear()

        cards_resumo.controls.extend(
            [
                ft.Column(
                    col={"xs": 12, "sm": 4},
                    controls=[
                        criar_card_resumo(
                            titulo="Receitas",
                            valor=formatar_moeda(resumo["receitas"]),
                            cor="#22C55E",
                            icone=ft.Icons.TRENDING_UP,
                        )
                    ],
                ),
                ft.Column(
                    col={"xs": 12, "sm": 4},
                    controls=[
                        criar_card_resumo(
                            titulo="Despesas",
                            valor=formatar_moeda(resumo["despesas"]),
                            cor="#EF4444",
                            icone=ft.Icons.TRENDING_DOWN,
                        )
                    ],
                ),
                ft.Column(
                    col={"xs": 12, "sm": 4},
                    controls=[
                        criar_card_resumo(
                            titulo="Saldo do mês",
                            valor=formatar_moeda(resumo["saldo"]),
                            cor=saldo_cor,
                            icone=ft.Icons.ACCOUNT_BALANCE_WALLET,
                        )
                    ],
                ),
            ]
        )

    def renderizar_filtros_meses():
        """
        Renderiza os meses como chips clicáveis.
        """

        filtros_meses.controls.clear()

        for numero_mes, nome_mes in MESES.items():
            filtros_meses.controls.append(
                criar_chip(
                    texto=nome_mes,
                    selecionado=estado["mes"] == numero_mes,
                    on_click=lambda e, mes=numero_mes: selecionar_mes(mes),
                    cor_ativa="#EF4444",
                )
            )

    def renderizar_filtros_categorias(dados=None):
        """
        Renderiza as categorias existentes no mês selecionado.
        """

        filtros_categorias.controls.clear()

        if dados is None:
            dados = buscar_gastos_por_categoria_no_mes()

        filtros_categorias.controls.append(
            criar_chip(
                texto="Todas",
                selecionado=estado["categoria"] is None,
                on_click=lambda e: selecionar_categoria(None),
                cor_ativa="#EF4444",
            )
        )

        for categoria in dados.keys():
            filtros_categorias.controls.append(
                criar_chip(
                    texto=categoria,
                    selecionado=estado["categoria"] == categoria,
                    on_click=lambda e, cat=categoria: selecionar_categoria(cat),
                    cor_ativa="#EF4444",
                )
            )

    def renderizar_grafico_evolucao():
        """
        Barras empilhadas: gasto de cada mês dividido por prioridade.
        Título e legenda são controles do Flet, fora do gráfico, então
        nunca ficam um em cima do outro.
        """

        dados = buscar_gastos_por_mes_e_subcategoria()

        titulo = ft.Text(
            f"Evolução dos gastos em {estado['ano']}",
            size=18,
            weight="bold",
            color="white",
        )

        legenda = ft.Row(
            controls=[
                criar_legenda(CORES_SUBCATEGORIAS[nome], nome)
                for nome in SUBCATEGORIAS
            ],
            wrap=True,
            spacing=16,
            run_spacing=6,
        )

        totais = {
            mes: sum(dados.get(mes, {}).values())
            for mes in range(1, 13)
        }
        maior_total = max(totais.values())

        if maior_total <= 0:
            grafico_evolucao_container.content = ft.Column(
                controls=[
                    titulo,
                    ft.Container(
                        height=160,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Text(
                            "Nenhum gasto encontrado neste ano.",
                            color=ft.Colors.WHITE_54,
                            size=14,
                        ),
                    ),
                ],
                spacing=12,
            )
            return

        topo = teto_agradavel(maior_total * 1.05)

        grupos = []

        for mes in range(1, 13):
            gastos_do_mes = dados.get(mes, {})

            # Primeiro as prioridades conhecidas, depois qualquer outra.
            ordem = list(SUBCATEGORIAS) + [
                sub for sub in gastos_do_mes if sub not in SUBCATEGORIAS
            ]

            acumulado = 0.0
            fatias = []
            linhas_tooltip = [MESES[mes]]

            for sub in ordem:
                valor = gastos_do_mes.get(sub, 0)

                if valor <= 0:
                    continue

                fatias.append(
                    fch.BarChartRodStackItem(
                        from_y=acumulado,
                        to_y=acumulado + valor,
                        color=CORES_SUBCATEGORIAS.get(sub, COR_CATEGORIA_PADRAO),
                    )
                )
                linhas_tooltip.append(f"{sub}: {formatar_moeda(valor)}")
                acumulado += valor

            if acumulado > 0:
                linhas_tooltip.append(f"Total: {formatar_moeda(acumulado)}")

            grupos.append(
                fch.BarChartGroup(
                    x=mes - 1,
                    rods=[
                        fch.BarChartRod(
                            from_y=0,
                            to_y=acumulado,
                            width=14,
                            color=CORES_SUBCATEGORIAS["Essencial"],
                            border_radius=4,
                            stack_items=fatias,
                            tooltip=fch.BarChartRodTooltip("\n".join(linhas_tooltip)),
                        )
                    ],
                )
            )

        passos = 4

        grafico = fch.BarChart(
            groups=grupos,
            min_y=0,
            max_y=topo,
            interactive=True,
            expand=True,
            horizontal_grid_lines=fch.ChartGridLines(
                color=ft.Colors.with_opacity(0.08, ft.Colors.WHITE),
                width=1,
            ),
            tooltip=fch.BarChartTooltip(
                bgcolor="#1F2937",
                border_radius=ft.BorderRadius.all(10),
            ),
            left_axis=fch.ChartAxis(
                label_size=40,
                labels=[
                    fch.ChartAxisLabel(
                        value=topo * i / passos,
                        label=ft.Text(
                            formatar_compacto(topo * i / passos),
                            size=10,
                            color=ft.Colors.WHITE_54,
                        ),
                    )
                    for i in range(passos + 1)
                ],
            ),
            bottom_axis=fch.ChartAxis(
                label_size=26,
                labels=[
                    fch.ChartAxisLabel(
                        value=numero - 1,
                        label=ft.Text(
                            nome,
                            size=10,
                            color=ft.Colors.WHITE_54,
                        ),
                    )
                    for numero, nome in MESES.items()
                ],
            ),
            right_axis=fch.ChartAxis(show_labels=False),
            top_axis=fch.ChartAxis(show_labels=False),
        )

        grafico_evolucao_container.content = ft.Column(
            controls=[
                titulo,
                legenda,
                ft.Container(content=grafico, height=260),
            ],
            spacing=12,
        )

    def renderizar_grafico_categoria(dados=None):
        """
        Rosca (donut) com os gastos do mês por categoria,
        mais uma legenda com valor de cada categoria.
        """

        if dados is None:
            dados = buscar_gastos_por_categoria_no_mes()

        nome_mes = MESES[estado["mes"]]

        titulo_categoria.value = f"Categorias em {nome_mes}/{estado['ano']}"

        if not dados:
            grafico_categoria_container.content = ft.Container(
                height=200,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    controls=[
                        ft.Icon(
                            ft.Icons.PIE_CHART_OUTLINE,
                            size=54,
                            color=ft.Colors.WHITE_24,
                        ),
                        ft.Text(
                            "Nenhum gasto encontrado para este mês.",
                            color=ft.Colors.WHITE_54,
                            size=16,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            )
            return

        total_mes = sum(dados.values())

        secoes = []
        linhas_legenda = []

        for nome, valor in dados.items():
            cor = CORES_CATEGORIAS.get(nome, COR_CATEGORIA_PADRAO)
            percentual = valor / total_mes * 100

            secoes.append(
                fch.PieChartSection(
                    value=valor,
                    # Fatias muito pequenas ficam sem texto para não embolar.
                    title=f"{percentual:.0f}%" if percentual >= 7 else "",
                    title_style=ft.TextStyle(
                        size=12,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.WHITE,
                    ),
                    color=cor,
                    radius=38,
                )
            )

            linhas_legenda.append(
                ft.Row(
                    controls=[
                        criar_legenda(cor, nome),
                        ft.Text(
                            formatar_moeda(valor),
                            size=12,
                            color="white",
                            weight="bold",
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                )
            )

        donut = fch.PieChart(
            sections=secoes,
            sections_space=2,
            center_space_radius=62,
            expand=True,
        )

        grafico_categoria_container.content = ft.Column(
            controls=[
                ft.Container(content=donut, height=200),
                ft.Row(
                    controls=[
                        ft.Text(
                            "Total do mês",
                            size=13,
                            color=ft.Colors.WHITE_54,
                            weight="bold",
                        ),
                        ft.Text(
                            formatar_moeda(total_mes),
                            size=16,
                            color="white",
                            weight="w800",
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Divider(
                    height=1,
                    color=ft.Colors.with_opacity(0.1, ft.Colors.WHITE),
                ),
                ft.Column(controls=linhas_legenda, spacing=8),
            ],
            spacing=12,
        )

    def renderizar_lista_transacoes():
        """
        Renderiza as transações do mês selecionado.
        """

        lista_transacoes.controls.clear()

        transacoes = buscar_transacoes_do_mes()

        nome_mes = MESES[estado["mes"]]

        if estado["categoria"]:
            titulo_lista.value = f"Transações de {estado['categoria']} - {nome_mes}/{estado['ano']}"
        else:
            titulo_lista.value = f"Transações do mês - {nome_mes}/{estado['ano']}"

        if not transacoes:
            lista_transacoes.controls.append(
                ft.Container(
                    height=120,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Nenhuma transação encontrada para este filtro.",
                        color=ft.Colors.WHITE_54,
                        size=15,
                    ),
                )
            )
            return

        for item in transacoes:
            valor = abs(item.preco or 0)

            data_formatada = (
                item.data_vencimento.strftime("%d/%m/%Y")
                if item.data_vencimento
                else "Sem data"
            )

            lista_transacoes.controls.append(
                ft.Container(
                    padding=15,
                    border_radius=18,
                    bgcolor="#111827",
                    border=ft.Border.all(
                        1,
                        ft.Colors.with_opacity(0.06, ft.Colors.WHITE),
                    ),
                    shadow=ft.BoxShadow(
                        blur_radius=10,
                        color=ft.Colors.with_opacity(0.12, ft.Colors.BLACK),
                        offset=ft.Offset(0, 4),
                    ),
                    content=ft.Row(
                        controls=[
                            ft.Container(
                                width=44,
                                height=44,
                                alignment=ft.Alignment.CENTER,
                                content=ft.Icon(
                                    item.icone_nome,
                                    color="white",
                                    size=21,
                                ),
                                bgcolor=item.icone_cor,
                                border_radius=14,
                            ),
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        item.titulo or "Sem título",
                                        color="white",
                                        weight="bold",
                                        size=15,
                                    ),
                                    ft.Text(
                                        f"{item.categoria or 'Sem categoria'} • "
                                        f"{item.sub_categoria or 'Sem subcategoria'} • "
                                        f"{data_formatada}",
                                        color=ft.Colors.WHITE_54,
                                        size=12,
                                    ),
                                ],
                                spacing=3,
                                expand=True,
                            ),
                            ft.Text(
                                formatar_moeda(valor),
                                color="#EF4444",
                                weight="w800",
                                size=14,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                )
            )

    def renderizar_tela():
        """
        Renderiza a tela completa.
        """

        dados_categoria = buscar_gastos_por_categoria_no_mes()

        renderizar_resumo()
        renderizar_filtros_meses()
        renderizar_grafico_evolucao()
        renderizar_grafico_categoria(dados_categoria)
        renderizar_filtros_categorias(dados_categoria)
        renderizar_lista_transacoes()

    # ============================================================
    # DROPDOWN DE ANO
    # ============================================================

    anos_disponiveis = buscar_anos_disponiveis()

    if estado["ano"] not in anos_disponiveis:
        estado["ano"] = anos_disponiveis[0]

    seletor_ano = ft.Dropdown(
        label="Ano",
        value=str(estado["ano"]),
        width=140,
        options=[
            ft.DropdownOption(
                key=str(ano),
                text=str(ano),
            )
            for ano in anos_disponiveis
        ],
        on_select=trocar_ano,
        bgcolor="#111827",
        color="white",
        border_color="#374151",
        focused_border_color="#EF4444",
        label_style=ft.TextStyle(color=ft.Colors.WHITE_70),
        text_style=ft.TextStyle(color="white"),
    )

    # ============================================================
    # PRIMEIRA RENDERIZAÇÃO
    # ============================================================

    renderizar_tela()

    # ============================================================
    # LAYOUT FINAL
    # ============================================================

    layout = ft.Container(
        padding=25,
        expand=True,
        bgcolor="#0B1120",
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Column(
                            controls=[
                                ft.Text(
                                    "Análise Financeira",
                                    size=26,
                                    weight="w900",
                                    color="white",
                                ),
                                ft.Text(
                                    "Acompanhe seus gastos por mês, categoria e prioridade.",
                                    size=13,
                                    color=ft.Colors.WHITE_54,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        seletor_ano,
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),

                cards_resumo,

                ft.Text(
                    "Selecione o mês",
                    size=15,
                    weight="bold",
                    color="white",
                ),

                ft.Container(
                    content=filtros_meses,
                    padding=ft.Padding.only(top=2, bottom=6),
                ),

                grafico_evolucao_container,

                titulo_categoria,

                

                grafico_categoria_container,

                titulo_lista,

                ft.Container(
                    content=filtros_categorias,
                    padding=ft.Padding.only(top=2, bottom=6),
                ),

                ft.Container(
                    content=lista_transacoes,
                    height=340,
                    border_radius=24,
                    bgcolor="#0F172A",
                    padding=10,
                    border=ft.Border.all(
                        1,
                        ft.Colors.with_opacity(0.05, ft.Colors.WHITE),
                    ),
                ),
            ],
            spacing=18,
            scroll=ft.ScrollMode.AUTO,
        ),
    )

    return layout