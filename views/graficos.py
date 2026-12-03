import math

import flet as ft
import flet_charts as fch

from datetime import datetime
from sqlalchemy import extract

from core import financeiro
from core.formatacao import formatar_percentual
from core.models import Produto
from core.utils import (
    TIPO_DESPESA,
    COR_CATEGORIA_PADRAO,
    CORES_CATEGORIAS,
    CORES_SUBCATEGORIAS,
    SUBCATEGORIAS,
    formatar_moeda,
)
from core.mes import NOMES_MESES
from views.tema import cor_do_tipo, icone_da_categoria


# Paleta do app (a mesma das telas de gastos, home e cadastro): fundo claro,
# cards brancos com sombra suave, vermelho para despesa e verde para receita.
COR_DESPESA = ft.Colors.RED_ACCENT_700
COR_RECEITA = ft.Colors.GREEN_700
COR_CARD = ft.Colors.WHITE
COR_TEXTO = ft.Colors.BLACK
COR_TEXTO_SUAVE = ft.Colors.GREY_600
COR_CHIP_INATIVO = ft.Colors.GREY_200

ALTURA_BARRAS = 180
LARGURA_BARRA = 16
# Fatias menores que isso não ganham rótulo no anel (ficariam coladas umas nas outras);
# o percentual de todas as categorias continua na legenda.
LIMITE_PERCENTUAL_NO_ANEL = 3


def sombra_card():
    """Mesma sombra dos cards da lista de gastos."""
    return ft.BoxShadow(
        blur_radius=10,
        color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
        offset=ft.Offset(0, 4),
    )


# Abreviações (Jan, Fev...) derivadas dos nomes em core/mes.py.
MESES = {numero: nome[:3] for numero, nome in enumerate(NOMES_MESES, start=1)}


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
            ft.Text(texto, size=12, color=ft.Colors.GREY_800, weight="w500"),
        ],
        spacing=6,
        tight=True,
    )


def criar_fatia_donut(valor: float, cor: str, percentual: float):
    """
    Fatia do donut com o percentual FORA do anel, em texto escuro.

    Fatias abaixo de LIMITE_PERCENTUAL_NO_ANEL ficam sem rótulo no anel (o percentual
    delas está na legenda). Se a versão do flet_charts não tiver `title_position`,
    cai para o texto branco dentro da fatia, só nas fatias grandes.
    """
    argumentos = dict(
        value=valor,
        color=cor,
        radius=30,
        title=(
            formatar_percentual(percentual)
            if percentual >= LIMITE_PERCENTUAL_NO_ANEL
            else ""
        ),
        title_style=ft.TextStyle(
            size=12,
            weight=ft.FontWeight.BOLD,
            color=COR_TEXTO,
        ),
    )

    try:
        return fch.PieChartSection(title_position=1.45, **argumentos)
    except TypeError:
        argumentos["title"] = formatar_percentual(percentual) if percentual >= 7 else ""
        argumentos["title_style"] = ft.TextStyle(
            size=12,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        )
        return fch.PieChartSection(**argumentos)


def criar_card_resumo(titulo: str, valor: str, cor: str, icone):
    """
    Cria um card pequeno de resumo financeiro.
    """

    return ft.Container(
        expand=True,
        padding=16,
        border_radius=22,
        bgcolor=COR_CARD,
        shadow=sombra_card(),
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
                            color=COR_TEXTO_SUAVE,
                            weight="bold",
                        ),
                        ft.Text(
                            valor,
                            size=17,
                            color=COR_TEXTO,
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
        bgcolor=COR_CARD,
        shadow=sombra_card(),
    )

    grafico_categoria_container = ft.Container(
        padding=15,
        border_radius=24,
        bgcolor=COR_CARD,
        shadow=sombra_card(),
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
        color=COR_TEXTO,
    )

    titulo_lista = ft.Text(
        "Transações do mês",
        size=18,
        weight="bold",
        color=COR_TEXTO,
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
        Gastos previstos do ano por mês e prioridade.
        {1: {"Essencial": 1200.0, "Não Essencial": 400.0}, 2: {...}}

        As somas são feitas em Decimal no core/financeiro.py; só aqui,
        na hora de desenhar o gráfico, os valores viram float.
        """

        dados = financeiro.despesas_por_mes_e_subcategoria(session, estado["ano"])

        return {
            mes: {sub: float(total) for sub, total in por_sub.items()}
            for mes, por_sub in dados.items()
        }

    def buscar_gastos_por_categoria_no_mes():
        """
        Despesas previstas do mês selecionado por categoria (maior primeiro).
        """

        dados = financeiro.despesas_por_categoria(
            session, estado["ano"], estado["mes"]
        )

        return {categoria: float(total) for categoria, total in dados.items()}

    def buscar_transacoes_do_mes():
        """
        Busca as despesas do mês selecionado.
        Se uma categoria estiver selecionada, filtra também por categoria.
        """

        inicio, fim = financeiro.intervalo_do_mes(estado["ano"], estado["mes"])

        query = session.query(Produto).filter(
            Produto.tipo == TIPO_DESPESA,
            Produto.data_vencimento >= inicio,
            Produto.data_vencimento < fim,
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
        Resumo do mês (previsto x realizado) vindo do módulo financeiro.
        """

        return financeiro.resumo_do_mes(session, estado["ano"], estado["mes"])

    # ============================================================
    # COMPONENTES INTERATIVOS
    # ============================================================

    def criar_chip(
        texto: str,
        selecionado: bool,
        on_click,
        cor_ativa: str = COR_DESPESA,
    ):
        """
        Chip clicável reutilizável.
        """

        return ft.Container(
            content=ft.Text(
                texto,
                color=ft.Colors.WHITE if selecionado else ft.Colors.GREY_800,
                weight="bold",
                size=13,
            ),
            padding=ft.Padding.symmetric(horizontal=16, vertical=10),
            border_radius=30,
            bgcolor=cor_ativa if selecionado else COR_CHIP_INATIVO,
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
        renderizar_grafico_evolucao()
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
        Renderiza os cards de resumo do mês.

        Receitas, despesas e resultado são PREVISTOS (tudo que tem data no mês).
        A linha de baixo mostra o REALIZADO: o que já foi recebido e pago,
        e o que ainda falta pagar. O "Saldo atual" da home é outro número:
        o dinheiro em caixa hoje, somando todos os meses.
        """

        resumo = calcular_resumo_mes()

        resultado_cor = COR_RECEITA if resumo.resultado_previsto >= 0 else COR_DESPESA

        cards_resumo.controls.clear()

        cards_resumo.controls.extend(
            [
                ft.Column(
                    col={"xs": 12, "sm": 4},
                    controls=[
                        criar_card_resumo(
                            titulo="Receitas",
                            valor=formatar_moeda(resumo.receitas_previstas),
                            cor=COR_RECEITA,
                            icone=ft.Icons.TRENDING_UP,
                        )
                    ],
                ),
                ft.Column(
                    col={"xs": 12, "sm": 4},
                    controls=[
                        criar_card_resumo(
                            titulo="Despesas",
                            valor=formatar_moeda(resumo.despesas_previstas),
                            cor=COR_DESPESA,
                            icone=ft.Icons.TRENDING_DOWN,
                        )
                    ],
                ),
                ft.Column(
                    col={"xs": 12, "sm": 4},
                    controls=[
                        criar_card_resumo(
                            titulo="Resultado do mês",
                            valor=formatar_moeda(resumo.resultado_previsto),
                            cor=resultado_cor,
                            icone=ft.Icons.ACCOUNT_BALANCE_WALLET,
                        )
                    ],
                ),
                ft.Column(
                    col={"xs": 12},
                    controls=[
                        ft.Text(
                            f"Recebido {formatar_moeda(resumo.receitas_recebidas)}"
                            f"  •  Pago {formatar_moeda(resumo.despesas_pagas)}"
                            f"  •  A pagar {formatar_moeda(resumo.despesas_pendentes)}",
                            size=12,
                            color=COR_TEXTO_SUAVE,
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
                    cor_ativa=COR_DESPESA,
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
                cor_ativa=COR_DESPESA,
            )
        )

        for categoria in dados.keys():
            filtros_categorias.controls.append(
                criar_chip(
                    texto=categoria,
                    selecionado=estado["categoria"] == categoria,
                    on_click=lambda e, cat=categoria: selecionar_categoria(cat),
                    cor_ativa=COR_DESPESA,
                )
            )

    def renderizar_grafico_evolucao():
        """
        Barras empilhadas: gasto de cada mês dividido por prioridade.

        Feito só com Container/Column do Flet (sem fch.BarChart), para renderizar igual
        em qualquer plataforma. Tocar numa barra seleciona o mês, como os chips; o
        detalhe do mês selecionado aparece embaixo do gráfico.
        """

        dados = buscar_gastos_por_mes_e_subcategoria()

        titulo = ft.Text(
            f"Evolução dos gastos em {estado['ano']}",
            size=18,
            weight="bold",
            color=COR_TEXTO,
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
                            color=COR_TEXTO_SUAVE,
                            size=14,
                        ),
                    ),
                ],
                spacing=12,
            )
            return

        topo = teto_agradavel(maior_total * 1.05)

        colunas = []

        for mes in range(1, 13):
            gastos_do_mes = dados.get(mes, {})

            # Primeiro as prioridades conhecidas, depois qualquer outra.
            ordem = list(SUBCATEGORIAS) + [
                sub for sub in gastos_do_mes if sub not in SUBCATEGORIAS
            ]

            # A Column desenha de cima para baixo e a barra fica colada embaixo;
            # por isso a ordem é invertida (a primeira prioridade fica na base).
            segmentos = []

            for sub in reversed(ordem):
                valor = gastos_do_mes.get(sub, 0)

                if valor <= 0:
                    continue

                segmentos.append(
                    ft.Container(
                        width=LARGURA_BARRA,
                        height=max(valor / topo * ALTURA_BARRAS, 2),
                        bgcolor=CORES_SUBCATEGORIAS.get(sub, COR_CATEGORIA_PADRAO),
                    )
                )

            selecionado = estado["mes"] == mes

            colunas.append(
                ft.Container(
                    expand=True,
                    ink=True,
                    on_click=lambda e, m=mes: selecionar_mes(m),
                    content=ft.Column(
                        controls=[
                            ft.Column(
                                controls=segmentos,
                                height=ALTURA_BARRAS,
                                spacing=0,
                                alignment=ft.MainAxisAlignment.END,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Container(
                                padding=ft.Padding.symmetric(horizontal=4, vertical=2),
                                border_radius=8,
                                bgcolor=COR_DESPESA if selecionado else None,
                                content=ft.Text(
                                    MESES[mes],
                                    size=10,
                                    weight="bold" if selecionado else "w500",
                                    color=ft.Colors.WHITE if selecionado else COR_TEXTO_SUAVE,
                                ),
                            ),
                        ],
                        spacing=4,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                )
            )

        # Régua do eixo Y: topo, metade e zero (alinhadas com a altura das barras).
        regua = ft.Column(
            controls=[
                ft.Text(formatar_compacto(topo), size=10, color=COR_TEXTO_SUAVE),
                ft.Text(formatar_compacto(topo / 2), size=10, color=COR_TEXTO_SUAVE),
                ft.Text("0", size=10, color=COR_TEXTO_SUAVE),
            ],
            height=ALTURA_BARRAS,
            width=30,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            horizontal_alignment=ft.CrossAxisAlignment.END,
        )

        # Detalhe do mês selecionado (substitui o tooltip do gráfico).
        gastos_sel = dados.get(estado["mes"], {})
        partes = [
            f"{sub}: {formatar_moeda(valor)}"
            for sub, valor in gastos_sel.items()
            if valor > 0
        ]
        detalhe = ft.Text(
            f"{MESES[estado['mes']]}: "
            + ("  •  ".join(partes + [f"Total {formatar_moeda(totais[estado['mes']])}"])
               if partes else "sem gastos"),
            size=12,
            color=COR_TEXTO_SUAVE,
        )

        grafico_evolucao_container.content = ft.Column(
            controls=[
                titulo,
                legenda,
                ft.Row(
                    controls=[regua, *colunas],
                    spacing=2,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                detalhe,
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
                            color=ft.Colors.GREY_400,
                        ),
                        ft.Text(
                            "Nenhum gasto encontrado para este mês.",
                            color=COR_TEXTO_SUAVE,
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

            secoes.append(criar_fatia_donut(valor, cor, percentual))

            linhas_legenda.append(
                ft.Row(
                    controls=[
                        ft.Container(content=criar_legenda(cor, nome), expand=True),
                        ft.Text(
                            formatar_percentual(percentual),
                            size=12,
                            color=COR_TEXTO_SUAVE,
                            weight="bold",
                            width=56,
                            text_align=ft.TextAlign.RIGHT,
                        ),
                        ft.Text(
                            formatar_moeda(valor),
                            size=12,
                            color=COR_TEXTO,
                            weight="bold",
                            width=96,
                            text_align=ft.TextAlign.RIGHT,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )

        donut = fch.PieChart(
            sections=secoes,
            sections_space=2,
            center_space_radius=48,
            expand=True,
        )

        grafico_categoria_container.content = ft.Column(
            controls=[
                ft.Container(content=donut, height=230),
                ft.Row(
                    controls=[
                        ft.Text(
                            "Total do mês",
                            size=13,
                            color=COR_TEXTO_SUAVE,
                            weight="bold",
                        ),
                        ft.Text(
                            formatar_moeda(total_mes),
                            size=16,
                            color=COR_TEXTO,
                            weight="w800",
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Divider(
                    height=1,
                    color=ft.Colors.with_opacity(0.1, ft.Colors.BLACK),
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
                        color=COR_TEXTO_SUAVE,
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
                    bgcolor=COR_CARD,
                    shadow=sombra_card(),
                    content=ft.Row(
                        controls=[
                            ft.Container(
                                width=44,
                                height=44,
                                alignment=ft.Alignment.CENTER,
                                content=ft.Icon(
                                    icone_da_categoria(item.categoria),
                                    color=ft.Colors.WHITE,
                                    size=21,
                                ),
                                bgcolor=cor_do_tipo(item.tipo),
                                border_radius=14,
                            ),
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        item.titulo or "Sem título",
                                        color=COR_TEXTO,
                                        weight="bold",
                                        size=15,
                                    ),
                                    ft.Text(
                                        f"{item.categoria or 'Sem categoria'} • "
                                        f"{item.sub_categoria or 'Sem subcategoria'} • "
                                        f"{data_formatada}",
                                        color=COR_TEXTO_SUAVE,
                                        size=12,
                                    ),
                                ],
                                spacing=3,
                                expand=True,
                            ),
                            ft.Text(
                                formatar_moeda(valor),
                                color=COR_DESPESA,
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
        bgcolor=ft.Colors.WHITE,
        color=ft.Colors.BLACK,
        border_color=ft.Colors.GREY_400,
        focused_border_color=COR_DESPESA,
        label_style=ft.TextStyle(color=ft.Colors.GREY_700),
        text_style=ft.TextStyle(color=ft.Colors.BLACK),
    )

    # ============================================================
    # PRIMEIRA RENDERIZAÇÃO
    # ============================================================

    renderizar_tela()

    # ============================================================
    # LAYOUT FINAL
    # ============================================================

    layout = ft.Container(
        padding=15,
        expand=True,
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
                                    color=COR_TEXTO,
                                ),
                                ft.Text(
                                    "Acompanhe seus gastos por mês, categoria e prioridade.",
                                    size=13,
                                    color=COR_TEXTO_SUAVE,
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
                    color=COR_TEXTO,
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
                    padding=10,
                ),
            ],
            spacing=18,
            scroll=ft.ScrollMode.AUTO,
        ),
    )

    return layout