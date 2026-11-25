import flet as ft
import flet_charts as fch
import plotly.graph_objects as go

from datetime import datetime
from sqlalchemy import func
from core.models import Produto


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


SUBCATEGORIAS = [
    "Essencial",
    "Não Essencial",
    "Investimentos",
]


CORES_SUBCATEGORIAS = {
    "Essencial": "#EF4444",
    "Não Essencial": "#F97316",
    "Investimentos": "#22C55E",
}


CORES_CATEGORIAS = [
    "#EF4444",
    "#F97316",
    "#FACC15",
    "#22C55E",
    "#06B6D4",
    "#8B5CF6",
    "#EC4899",
    "#64748B",
]


def formatar_moeda(valor: float) -> str:
    """
    Formata número float para moeda brasileira.
    Exemplo:
    1234.5 -> R$ 1.234,50
    """

    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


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
        height=360,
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
        height=340,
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
            func.strftime("%Y", Produto.data_vencimento)
        ).filter(
            Produto.data_vencimento.isnot(None)
        ).distinct().order_by(
            func.strftime("%Y", Produto.data_vencimento).desc()
        ).all()

        anos = []

        for item in resultado:
            ano = item[0]

            if ano:
                anos.append(int(ano))

        if not anos:
            anos.append(ano_atual)

        return anos

    def buscar_transacoes_do_ano():
        """
        Busca todas as transações do ano selecionado.
        """

        return session.query(Produto).filter(
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"])
        ).all()

    def buscar_despesas_do_ano():
        """
        Busca somente despesas do ano selecionado.
        """

        return session.query(Produto).filter(
            Produto.tipo == "Despesa",
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"]),
        ).all()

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
            func.strftime("%m", Produto.data_vencimento).label("mes"),
            Produto.sub_categoria,
            func.sum(Produto.preco).label("total"),
        ).filter(
            Produto.tipo == "Despesa",
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"]),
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

        mes_formatado = f"{estado['mes']:02d}"

        resultado = session.query(
            Produto.categoria,
            func.sum(Produto.preco).label("total"),
        ).filter(
            Produto.tipo == "Despesa",
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"]),
            func.strftime("%m", Produto.data_vencimento) == mes_formatado,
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

        mes_formatado = f"{estado['mes']:02d}"

        query = session.query(Produto).filter(
            Produto.tipo == "Despesa",
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"]),
            func.strftime("%m", Produto.data_vencimento) == mes_formatado,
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

        mes_formatado = f"{estado['mes']:02d}"

        despesas = session.query(
            func.sum(Produto.preco)
        ).filter(
            Produto.tipo == "Despesa",
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"]),
            func.strftime("%m", Produto.data_vencimento) == mes_formatado,
        ).scalar() or 0

        receitas = session.query(
            func.sum(Produto.preco)
        ).filter(
            Produto.tipo == "Receita",
            func.strftime("%Y", Produto.data_vencimento) == str(estado["ano"]),
            func.strftime("%m", Produto.data_vencimento) == mes_formatado,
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

        renderizar_resumo()
        renderizar_filtros_meses()
        renderizar_grafico_categoria()
        renderizar_filtros_categorias()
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

    def renderizar_filtros_categorias():
        """
        Renderiza as categorias existentes no mês selecionado.
        """

        filtros_categorias.controls.clear()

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
        Renderiza gráfico de área empilhada por subcategoria.
        """

        dados = buscar_gastos_por_mes_e_subcategoria()
        nomes_meses = [MESES[numero] for numero in range(1, 13)]

        fig = go.Figure()

        for subcategoria in SUBCATEGORIAS:
            valores = [
                dados.get(mes, {}).get(subcategoria, 0)
                for mes in range(1, 13)
            ]

            fig.add_trace(
                go.Scatter(
                    x=nomes_meses,
                    y=valores,
                    mode="lines",
                    name=subcategoria,
                    stackgroup="one",
                    line=dict(
                        width=3,
                        color=CORES_SUBCATEGORIAS.get(subcategoria, "#64748B"),
                        shape="spline",
                    ),
                    fillcolor=CORES_SUBCATEGORIAS.get(subcategoria, "#64748B"),
                    hovertemplate=(
                        f"<b>{subcategoria}</b><br>"
                        "Mês: %{x}<br>"
                        "Total: R$ %{y:.2f}"
                        "<extra></extra>"
                    ),
                )
            )

        fig.update_layout(
            height=520,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=10, r=10, t=40, b=10),
            font=dict(
                family="Arial Bold",
                color="white",
                size=24,
            ),
            title=dict(
                text=f"Evolução dos gastos em {estado['ano']}",
                font=dict(size=30, color="white"),
            ),
            xaxis=dict(
                showgrid=False,
                zeroline=False,
                color="rgba(255,255,255,0.65)",
            ),
            yaxis=dict(
                showgrid=True,
                gridcolor="rgba(255,255,255,0.08)",
                zeroline=False,
                color="rgba(255,255,255,0.65)",
            ),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                font=dict(color="white"),
            ),
            hoverlabel=dict(
                bgcolor="#111827",
                font_size=13,
                font_color="white",
            ),
        )

        grafico_evolucao_container.content = fch.PlotlyChart(
            figure=fig,
            expand=True,
        )

    def renderizar_grafico_categoria():
        """
        Renderiza gráfico donut por categoria do mês selecionado.
        """

        dados = buscar_gastos_por_categoria_no_mes()
        nome_mes = MESES[estado["mes"]]

        titulo_categoria.value = f"Categorias em {nome_mes}/{estado['ano']}"

        if not dados:
            grafico_categoria_container.content = ft.Container(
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

        fig = go.Figure(
            data=[
                go.Pie(
                    labels=list(dados.keys()),
                    values=list(dados.values()),
                    hole=0.62,
                    marker=dict(
                        colors=CORES_CATEGORIAS,
                        line=dict(color="#111827", width=6),
                    
                    ),
                    textinfo="percent",
                    textposition="outside",
                    automargin=True,
                    hovertemplate=(
                        "<b>%{label}</b><br>"
                        "Total: R$ %{value:.2f}<br>"
                        "Percentual: %{percent}"
                        "<extra></extra>"
                    ),
                )
            ]
        )

        fig.update_layout(
            height=480,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=40, r=40, t=10, b=10),
            uniformtext=dict(
                minsize=14,
                mode="hide"
                ),
            font=dict(
                family="Arial Bold",
                color="white",
                size=18,
            ),
            showlegend=False,
            annotations=[
                dict(
                    text=formatar_moeda(total_mes),
                    x=0.5,
                    y=0.5,
                    font=dict(size=26, color="white" ),
                    showarrow=False,
                )
            ],
            hoverlabel=dict(
                bgcolor="#111827",
                font_size=13,
                font_color="white",
            ),
        )

        grafico_categoria_container.content = fch.PlotlyChart(
            figure=fig,
            expand=True,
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

        renderizar_resumo()
        renderizar_filtros_meses()
        renderizar_grafico_evolucao()
        renderizar_grafico_categoria()
        renderizar_filtros_categorias()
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