import calendar

import flet as ft

from core.models import Produto
from core.utils import converter_valor

CATEGORIA_PADRAO = "Casa"
ICONE_PADRAO = ft.Icons.HOME  # ícone da categoria padrão ("Casa")
MAX_PARCELAS = 120


def adicionar_meses(data_original, meses_a_adicionar):
    """Soma meses a uma data respeitando o fim do mês (31/jan + 1 mês = 28/fev)."""
    mes = data_original.month - 1 + meses_a_adicionar
    ano = data_original.year + mes // 12
    mes = mes % 12 + 1
    dia = min(data_original.day, calendar.monthrange(ano, mes)[1])
    return data_original.replace(year=ano, month=mes, day=dia)


def dividas_view(page, session):
    # Guarda os valores escolhidos pelo usuário
    data_selecionada = {"valor": None}
    categoria_selecionada = {"valor": CATEGORIA_PADRAO}
    sub_categoria_selecionada = {"valor": "Essencial"}
    tipo_transacao = {"valor": "Despesa"}
    pago_selecionado = {"valor": False}

    def avisar(mensagem, cor=None):
        page.snack_bar = ft.SnackBar(ft.Text(mensagem), bgcolor=cor)
        page.snack_bar.open = True
        page.update()

    container_icone = ft.Container(
        content=ft.Icon(ICONE_PADRAO, size=30),
        border_radius=5,
        padding=10,
        ink=True,
    )

    def estilizar_campo(titulo, componente):
        return ft.Container(
            content=ft.Row(
                [
                    ft.Text(titulo, size=18, color=ft.Colors.BLACK, weight="bold", expand=True),
                    ft.Container(
                        content=componente,
                        expand=True,
                        alignment=ft.Alignment.CENTER,
                    ),
                ]
            ),
            bgcolor=ft.Colors.WHITE,
            padding=20,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
                offset=ft.Offset(0, 4),
            ),
        )

    # ---------------- DATA ----------------
    texto_data = ft.Text("Selecione", size=13)

    def pegar_data(e):
        if date_picker.value is None:
            return
        data_selecionada["valor"] = date_picker.value
        texto_data.value = date_picker.value.strftime("%d/%m/%Y")
        page.update()

    date_picker = ft.DatePicker(on_change=pegar_data)
    # O main.py limpa o overlay a cada troca de tela, então não acumula.
    page.overlay.append(date_picker)

    def abrir_calendario(e):
        date_picker.open = True
        page.update()

    botao_data = estilizar_campo(
        "Data",
        ft.Row(
            [
                texto_data,
                ft.IconButton(icon=ft.Icons.CALENDAR_MONTH, on_click=abrir_calendario),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=0,
        ),
    )

    # ---------------- CATEGORIA ----------------
    def selecionar_categoria_icon(e):
        dados = e.control.data
        categoria_selecionada["valor"] = dados["nome"]
        container_icone.content = ft.Icon(dados["icone"], size=30)
        page.update()

    def criar_opcao_categoria(icone, nome):
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(icone, size=30, color="white"),
                    ft.Text(nome, color="white", size=12),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            on_click=selecionar_categoria_icon,
            data={"nome": nome, "icone": icone},
            padding=10,
            border_radius=10,
            ink=True,
        )

    seletor_sub = ft.SegmentedButton(
        selected=["Essencial"],
        allow_multiple_selection=False,
        on_change=lambda e: sub_categoria_selecionada.update(
            {"valor": list(e.control.selected)[0]}
        ),
        segments=[
            ft.Segment(value="Essencial", label=ft.Text("Essencial", weight="bold")),
            ft.Segment(value="Não Essencial", label=ft.Text("Não Essencial", weight="bold")),
            ft.Segment(value="Investimentos", label=ft.Text("Investimentos", weight="bold")),
        ],
    )

    check_pago_gaveta = ft.Checkbox(
        label="Já está pago?",
        value=False,
        check_color="white",
        on_change=lambda e: pago_selecionado.update({"valor": e.control.value}),
    )

    def fechar_gaveta(e):
        gaveta_categorias.open = False
        page.update()

    gaveta_categorias = ft.BottomSheet(
        ft.Container(
            height=450,
            padding=20,
            bgcolor=ft.Colors.RED_ACCENT_700,
            content=ft.Column(
                [
                    ft.Text("Prioridade do gasto:", color="white", size=20, weight="bold"),
                    ft.Container(content=seletor_sub, alignment=ft.Alignment.CENTER),
                    ft.Divider(color="white24"),
                    ft.Text("Escolha uma Categoria", color="white", size=20, weight="bold"),
                    ft.ResponsiveRow(
                        [
                            ft.Column([criar_opcao_categoria(ft.Icons.RESTAURANT, "Alimentação")], col={"xs": 4}),
                            ft.Column([criar_opcao_categoria(ft.Icons.DIRECTIONS_CAR, "Transporte")], col={"xs": 4}),
                            ft.Column([criar_opcao_categoria(ft.Icons.HOME, "Casa")], col={"xs": 4}),
                            ft.Column([criar_opcao_categoria(ft.Icons.MEDICAL_SERVICES, "Saúde")], col={"xs": 4}),
                            ft.Column([criar_opcao_categoria(ft.Icons.SCHOOL, "Educação")], col={"xs": 4}),
                            ft.Column([criar_opcao_categoria(ft.Icons.AIRPLANEMODE_ACTIVE, "Lazer")], col={"xs": 4}),
                        ],
                        spacing=10,
                    ),
                    ft.Divider(color="white24"),
                    check_pago_gaveta,
                    ft.ElevatedButton(
                        "Confirmar",
                        bgcolor=ft.Colors.WHITE,
                        color="redaccent700",
                        expand=True,
                        on_click=fechar_gaveta,
                    ),
                ],
                tight=True,
                spacing=15,
                scroll=ft.ScrollMode.AUTO,
            ),
        )
    )

    page.overlay.append(gaveta_categorias)

    def abrir_categorias(e):
        gaveta_categorias.open = True
        gaveta_categorias.update()

    container_icone.on_click = abrir_categorias

    # ---------------- CAMPOS DE TEXTO ----------------
    input_nome = ft.TextField(label="Nome", expand=True)
    input_valor = ft.TextField(label="Valor", expand=True)

    box_input_nome = estilizar_campo("Insira o nome", input_nome)
    box_input_valor = estilizar_campo("Insira o valor", input_valor)
    botao_categoria = estilizar_campo("Categoria", container_icone)

    # ---------------- REPETIÇÃO / PARCELAS ----------------
    campo_parcelas = ft.TextField(
        label="Quantos meses?",
        value="1",
        bgcolor=ft.Colors.WHITE,
        color=ft.Colors.BLACK,
        expand=True,
    )

    def mostrar_input_repeticao(e):
        container_repetir_conteudo.content = campo_parcelas
        page.update()

    botao_repetir_icone = ft.IconButton(
        icon=ft.Icons.REPEAT,
        on_click=mostrar_input_repeticao,
    )

    container_repetir_conteudo = ft.Container(
        content=botao_repetir_icone,
        expand=True,
        alignment=ft.Alignment.CENTER,
    )

    repetir_divida = estilizar_campo("Repetir", container_repetir_conteudo)

    # ---------------- TIPO (DESPESA / RECEITA) ----------------
    btn_salvar = ft.ElevatedButton(
        on_click=lambda e: add_divida(e),
        content=ft.Text("Salvar", color="white"),
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
        expand=True,
        bgcolor=ft.Colors.RED_ACCENT_700,
    )
    botao_salvar = ft.Row([btn_salvar])

    def selecionar_tipo(e):
        tipo = e.control.data
        tipo_transacao["valor"] = tipo

        if tipo == "Receita":
            btn_receita.style = ft.ButtonStyle(bgcolor=ft.Colors.GREEN_ACCENT_700, color=ft.Colors.WHITE)
            btn_despesa.style = ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE54)
            btn_salvar.bgcolor = ft.Colors.GREEN_ACCENT_700
            btn_salvar.content = ft.Text("Salvar Receita", color="white")
        else:
            btn_despesa.style = ft.ButtonStyle(bgcolor=ft.Colors.RED_ACCENT_700, color=ft.Colors.WHITE)
            btn_receita.style = ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE54)
            btn_salvar.bgcolor = ft.Colors.RED_ACCENT_700
            btn_salvar.content = ft.Text("Salvar Despesa", color="white")

        page.update()

    btn_despesa = ft.ElevatedButton(
        "Despesa",
        data="Despesa",
        on_click=selecionar_tipo,
        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_ACCENT_700, color=ft.Colors.WHITE),
        expand=True,
    )

    btn_receita = ft.ElevatedButton(
        "Receita",
        data="Receita",
        on_click=selecionar_tipo,
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE),
        expand=True,
    )

    seletor_tipo = ft.Container(
        content=ft.Row([btn_despesa, btn_receita], spacing=0),
        bgcolor=ft.Colors.WHITE,
        padding=20,
        border_radius=15,
        shadow=ft.BoxShadow(
            blur_radius=10,
            color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
            offset=ft.Offset(0, 4),
        ),
    )

    # ---------------- SALVAR ----------------
    def add_divida(e):
        nome = (input_nome.value or "").strip()
        if not nome:
            avisar("Digite um nome para a transação.", ft.Colors.RED)
            return

        try:
            valor_base = converter_valor(input_valor.value)
        except ValueError:
            avisar("Valor inválido! Exemplo: 35,50", ft.Colors.RED)
            return

        if valor_base <= 0:
            avisar("O valor precisa ser maior que zero.", ft.Colors.RED)
            return

        try:
            qtd_parcelas = int(campo_parcelas.value) if campo_parcelas.value else 1
        except ValueError:
            avisar("Quantidade de meses inválida.", ft.Colors.RED)
            return

        if qtd_parcelas < 1 or qtd_parcelas > MAX_PARCELAS:
            avisar(f"Informe entre 1 e {MAX_PARCELAS} meses.", ft.Colors.RED)
            return

        if data_selecionada["valor"] is None:
            avisar("Selecione uma data primeiro!", ft.Colors.RED)
            return

        # O DatePicker devolve datetime; o banco guarda só a data.
        data_base = data_selecionada["valor"]
        if hasattr(data_base, "date"):
            data_base = data_base.date()

        # O sinal final é ajustado pelo modelo (despesa negativa, receita positiva).
        valor_final = (
            -valor_base if tipo_transacao["valor"] == "Despesa" else valor_base
        )

        try:
            for i in range(qtd_parcelas):
                titulo_final = nome
                if qtd_parcelas > 1:
                    titulo_final = f"{nome} ({i + 1}/{qtd_parcelas})"

                session.add(
                    Produto(
                        titulo=titulo_final,
                        preco=valor_final,
                        data_vencimento=adicionar_meses(data_base, i),
                        categoria=categoria_selecionada["valor"],
                        sub_categoria=sub_categoria_selecionada["valor"],
                        tipo=tipo_transacao["valor"],
                        # Só a primeira parcela nasce paga, se o usuário marcou.
                        pago=pago_selecionado["valor"] if i == 0 else False,
                    )
                )

            session.commit()
        except Exception:
            session.rollback()
            avisar("Não foi possível salvar. Tente novamente.", ft.Colors.RED)
            raise

        mensagem = (
            "Transação salva com sucesso!"
            if qtd_parcelas == 1
            else f"{qtd_parcelas} parcelas salvas!"
        )
        avisar(mensagem, ft.Colors.GREEN_700)

        # Limpa os campos para a próxima transação
        input_nome.value = ""
        input_valor.value = ""
        data_selecionada["valor"] = None
        texto_data.value = "Selecione"
        campo_parcelas.value = "1"
        container_repetir_conteudo.content = botao_repetir_icone
        page.update()

    # Tudo que aparece na tela
    return ft.Column(
        [
            seletor_tipo,
            box_input_nome,
            box_input_valor,
            botao_data,
            botao_categoria,
            repetir_divida,
            botao_salvar,
        ],
        spacing=10,
        expand=True,
    )
