import flet as ft

from core.cartoes import listar_cartoes
from core.metas import listar_metas
from core.models import Produto
from core.servicos import (
    ErroDeValidacao,
    gerar_lancamentos,
    ler_quantidade_parcelas,
    ler_valor_positivo,
)
from core.utils import (
    CATEGORIAS_DESPESA,
    CATEGORIAS_RECEITA,
    TIPO_DESPESA,
    TIPO_RECEITA,
    formatar_moeda,
)
from views.tema import icone_da_categoria

CATEGORIA_PADRAO = {TIPO_DESPESA: "Casa", TIPO_RECEITA: "Salário"}


def dividas_view(page, session):
    # Guarda os valores escolhidos pelo usuário
    data_selecionada = {"valor": None}
    categoria_selecionada = {"valor": CATEGORIA_PADRAO[TIPO_DESPESA]}
    sub_categoria_selecionada = {"valor": "Essencial"}
    tipo_transacao = {"valor": TIPO_DESPESA}

    def avisar(mensagem, cor=None):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem), bgcolor=cor))

    container_icone = ft.Container(
        content=ft.Icon(icone_da_categoria(CATEGORIA_PADRAO[TIPO_DESPESA]), size=30),
        border_radius=5,
        padding=10,
        ink=True,
    )

    def estilizar_campo(titulo, componente):
        # O título pode ser um texto simples ou um ft.Text que muda depois (ex.: "Data").
        if isinstance(titulo, str):
            titulo = ft.Text(
                titulo, size=18, color=ft.Colors.BLACK, weight="bold", expand=True
            )

        return ft.Container(
            content=ft.Row(
                [
                    titulo,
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
    # Despesa: data de vencimento. Receita: data de recebimento.
    titulo_data = ft.Text(
        "Data de vencimento", size=18, color=ft.Colors.BLACK, weight="bold", expand=True
    )
    texto_data = ft.Text("", size=16, weight="bold")
    icone_data = ft.Icon(ft.Icons.CALENDAR_MONTH, size=30)

    def pegar_data(e):
        if date_picker.value is None:
            return
        data_selecionada["valor"] = date_picker.value
        texto_data.value = date_picker.value.strftime("%d/%m/%Y")
        container_data.content = texto_data  # troca o ícone pela data escolhida
        page.update()

    date_picker = ft.DatePicker(on_change=pegar_data)

    def abrir_calendario(e):
        page.show_dialog(date_picker)

    # Começa só com o ícone; depois de escolher, mostra só a data.
    # Clicar em qualquer um dos dois abre o calendário de novo.
    container_data = ft.Container(
        content=icone_data,
        on_click=abrir_calendario,
        border_radius=5,
        padding=10,
        ink=True,
    )

    botao_data = estilizar_campo(titulo_data, container_data)

    # ---------------- CATEGORIA ----------------
    def selecionar_categoria_icon(e):
        dados = e.control.data
        categoria_selecionada["valor"] = dados["nome"]
        container_icone.content = ft.Icon(dados["icone"], size=30)
        page.update()

    def criar_opcao_categoria(nome):
        icone = icone_da_categoria(nome)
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
        on_change=lambda e: escolher_prioridade(list(e.control.selected)[0]),
        segments=[
            ft.Segment(value="Essencial", label=ft.Text("Essencial", weight="bold")),
            ft.Segment(value="Não Essencial", label=ft.Text("Não Essencial", weight="bold")),
            ft.Segment(value="Investimentos", label=ft.Text("Investimentos", weight="bold")),
        ],
    )

    # "Já está pago?" fica visível no formulário (antes ficava escondido na gaveta de
    # categorias) e é lido direto do Switch ao salvar: não existe uma cópia do estado
    # que possa ficar velha e vazar para o próximo lançamento.
    switch_pago = ft.Switch(value=False)
    box_pago = estilizar_campo("Já está pago?", switch_pago)

    # Partes da gaveta que só existem para despesas
    secao_prioridade = ft.Column(
        [
            ft.Text("Prioridade do gasto:", color="white", size=20, weight="bold"),
            ft.Container(content=seletor_sub, alignment=ft.Alignment.CENTER),
            ft.Divider(color="white24"),
        ],
        spacing=15,
    )

    # Categorias: uma grade para despesas e outra para receitas
    grade_despesa = ft.ResponsiveRow(
        [ft.Column([criar_opcao_categoria(nome)], col={"xs": 4}) for nome in CATEGORIAS_DESPESA],
        spacing=10,
    )

    grade_receita = ft.ResponsiveRow(
        [ft.Column([criar_opcao_categoria(nome)], col={"xs": 6}) for nome in CATEGORIAS_RECEITA],
        spacing=10,
        visible=False,
    )

    def fechar_gaveta(e):
        page.pop_dialog()

    gaveta_container = ft.Container(
        height=400,
        padding=20,
        bgcolor=ft.Colors.RED_ACCENT_700,
        content=ft.Column(
            [
                secao_prioridade,
                ft.Text("Escolha uma Categoria", color="white", size=20, weight="bold"),
                grade_despesa,
                grade_receita,
                ft.Button(
                    content="Confirmar",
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

    gaveta_categorias = ft.BottomSheet(content=gaveta_container)

    def abrir_categorias(e):
        page.show_dialog(gaveta_categorias)

    container_icone.on_click = abrir_categorias

    # ---------------- META (despesa de Investimentos) ----------------
    # Ao escolher a prioridade "Investimentos", a pessoa pode dizer para qual
    # meta o dinheiro vai (reserva de emergência, viagem...).
    SEM_META = "nenhuma"
    metas = {str(p.id): p for p in listar_metas(session)}
    seletor_meta = ft.Dropdown(
        value=SEM_META,
        options=[ft.DropdownOption(key=SEM_META, text="Nenhuma meta")]
        + [ft.DropdownOption(key=k, text=p.nome) for k, p in metas.items()],
        expand=True,
    )
    box_meta = estilizar_campo("Para qual meta?", seletor_meta)
    box_meta.visible = False

    def escolher_prioridade(valor):
        sub_categoria_selecionada["valor"] = valor
        box_meta.visible = (
            bool(metas) and valor == "Investimentos" and tipo_transacao["valor"] == TIPO_DESPESA
        )
        if not box_meta.visible:
            seletor_meta.value = SEM_META
        page.update()

    # ---------------- FORMA DE PAGAMENTO (despesa) ----------------
    # "Conta" = sai do saldo no vencimento. Cartão = cai na fatura e só sai
    # do saldo quando a fatura é paga.
    CONTA = "conta"
    cartoes = {str(c.id): c for c in listar_cartoes(session)}

    def ao_escolher_pagamento(e=None):
        no_cartao = seletor_pagamento.value in cartoes and tipo_transacao["valor"] == TIPO_DESPESA
        titulo_data.value = (
            "Data da compra" if no_cartao
            else "Data de recebimento" if tipo_transacao["valor"] == TIPO_RECEITA
            else "Data de vencimento"
        )
        # No cartão, "já está pago" não se aplica: paga-se a fatura.
        box_pago.visible = not no_cartao and tipo_transacao["valor"] == TIPO_DESPESA
        if no_cartao:
            switch_pago.value = False
        page.update()

    seletor_pagamento = ft.Dropdown(
        value=CONTA,
        options=[ft.DropdownOption(key=CONTA, text="Débito")]
        + [ft.DropdownOption(key=k, text=f"Cartão {c.nome}") for k, c in cartoes.items()],
        on_select=ao_escolher_pagamento,
        expand=True,
    )
    box_pagamento = estilizar_campo("Pagar com", seletor_pagamento)
    box_pagamento.visible = bool(cartoes)  # sem cartão cadastrado, nem aparece

    # ---------------- CAMPOS DE TEXTO ----------------
    input_nome = ft.TextField(label="Nome", expand=True)
    input_valor = ft.TextField(label="Valor", expand=True)

    box_input_nome = estilizar_campo("Insira o nome", input_nome)
    box_input_valor = estilizar_campo("Insira o valor", input_valor)
    botao_categoria = estilizar_campo("Categoria", container_icone)

    # ---------------- REPETIÇÃO ----------------
    # Parcelar (só despesa): repete por N meses, com "(2/10)" no nome.
    # Sempre (despesa e receita): gasto/receita fixa, mesmo nome nos próximos 12 meses.
    campo_parcelas = ft.TextField(
        label="Quantos meses?",
        value="1",
        bgcolor=ft.Colors.WHITE,
        color=ft.Colors.BLACK,
        expand=True,
    )

    # Em parcelas, a pessoa diz se o valor digitado é o de cada parcela ou o total.
    switch_total = ft.Switch(label="O valor digitado é o total da compra", value=False)
    box_parcelas = ft.Column([campo_parcelas, switch_total], spacing=6, tight=True)

    def mostrar_input_repeticao(e):
        # Parcelar e gasto fixo não combinam: abrir as parcelas volta o fixo para "Não".
        zerar_sempre()
        container_repetir_conteudo.content = box_parcelas
        page.update()

    botao_repetir_icone = ft.IconButton(
        icon=ft.Icons.REPEAT,
        on_click=mostrar_input_repeticao,
    )

    sempre = {"valor": False}  # True = gasto/receita fixa (repete por 12 meses)

    # Mostra só a opção atual ("Não" ou "Sim"); clicar alterna para a outra.
    texto_sempre = ft.Text("Não", size=16, weight="bold")

    def alternar_sempre(e):
        sempre["valor"] = not sempre["valor"]
        texto_sempre.value = "Sim" if sempre["valor"] else "Não"

        if sempre["valor"]:
            # Gasto fixo não é parcelado: volta as parcelas para 1.
            campo_parcelas.value = "1"
            container_repetir_conteudo.content = botao_repetir_icone

        page.update()

    container_sempre = ft.Container(
        content=texto_sempre,
        on_click=alternar_sempre,
        border_radius=5,
        padding=10,
        ink=True,
    )

    def zerar_sempre():
        sempre["valor"] = False
        texto_sempre.value = "Não"

    container_repetir_conteudo = ft.Container(
        content=botao_repetir_icone,
        expand=True,
        alignment=ft.Alignment.CENTER,
    )

    # Caixa de parcelas (só aparece para despesa)
    repetir_divida = estilizar_campo("Parcelar", container_repetir_conteudo)

    # Caixa "sempre" (despesa: "Gasto fixo" | receita: "Repetir")
    titulo_sempre = ft.Text(
        "Gasto fixo", size=18, color=ft.Colors.BLACK, weight="bold", expand=True
    )
    box_sempre = estilizar_campo(titulo_sempre, container_sempre)

    # ---------------- TIPO (DESPESA / RECEITA) ----------------
    btn_salvar = ft.Button(
        on_click=lambda e: add_divida(e),
        content=ft.Text("Salvar Despesa", color="white"),
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
        expand=True,
        bgcolor=ft.Colors.RED_ACCENT_700,
    )
    botao_salvar = ft.Row([btn_salvar])

    def aplicar_tipo(tipo):
        """Ajusta a tela inteira para despesa ou receita."""
        tipo_transacao["valor"] = tipo
        eh_receita = tipo == TIPO_RECEITA

        # Categoria: volta para a padrão do tipo (as listas são diferentes)
        padrao = CATEGORIA_PADRAO[tipo]
        categoria_selecionada["valor"] = padrao
        container_icone.content = ft.Icon(icone_da_categoria(padrao), size=30)

        # Gaveta: receita não tem prioridade nem "já está pago"
        secao_prioridade.visible = not eh_receita
        box_pago.visible = not eh_receita
        grade_despesa.visible = not eh_receita
        grade_receita.visible = eh_receita
        gaveta_container.height = 280 if eh_receita else 400
        switch_pago.value = False

        # Data de vencimento (despesa) ou de recebimento (receita)
        titulo_data.value = "Data de recebimento" if eh_receita else "Data de vencimento"

        # Receita não usa cartão nem meta.
        box_meta.visible = False
        seletor_meta.value = SEM_META
        seletor_pagamento.value = CONTA
        box_pagamento.visible = bool(cartoes) and not eh_receita

        # Repetição: receita só tem "Repetir: Sempre/Não"; despesa também pode parcelar
        repetir_divida.visible = not eh_receita
        titulo_sempre.value = "Repetir" if eh_receita else "Gasto fixo"
        campo_parcelas.value = "1"
        switch_total.value = False
        container_repetir_conteudo.content = botao_repetir_icone
        zerar_sempre()

        # Botões
        if eh_receita:
            btn_receita.style = ft.ButtonStyle(bgcolor=ft.Colors.GREEN_ACCENT_700, color=ft.Colors.WHITE)
            btn_despesa.style = ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE_54)
            btn_salvar.bgcolor = ft.Colors.GREEN_ACCENT_700
            btn_salvar.content = ft.Text("Salvar Receita", color="white")
        else:
            btn_despesa.style = ft.ButtonStyle(bgcolor=ft.Colors.RED_ACCENT_700, color=ft.Colors.WHITE)
            btn_receita.style = ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE_54)
            btn_salvar.bgcolor = ft.Colors.RED_ACCENT_700
            btn_salvar.content = ft.Text("Salvar Despesa", color="white")

        page.update()

    def selecionar_tipo(e):
        tipo = e.control.data
        if tipo == tipo_transacao["valor"]:
            return
        aplicar_tipo(tipo)

    btn_despesa = ft.Button(
        content="Despesa",
        data=TIPO_DESPESA,
        on_click=selecionar_tipo,
        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_ACCENT_700, color=ft.Colors.WHITE),
        expand=True,
    )

    btn_receita = ft.Button(
        content="Receita",
        data=TIPO_RECEITA,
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
        eh_receita = tipo_transacao["valor"] == TIPO_RECEITA

        try:
            if not (input_nome.value or "").strip():
                raise ErroDeValidacao("Digite um nome para a transação.")
            valor_base = ler_valor_positivo(input_valor.value)
            parcelas = (
                1
                if eh_receita or sempre["valor"]
                else ler_quantidade_parcelas(campo_parcelas.value)
            )
            if data_selecionada["valor"] is None:
                raise ErroDeValidacao(
                    "Selecione a data de recebimento!" if eh_receita
                    else "Selecione uma data primeiro!"
                )
            novos = gerar_lancamentos(
                nome=input_nome.value,
                valor=valor_base,
                data_base=data_selecionada["valor"],
                tipo=tipo_transacao["valor"],
                categoria=categoria_selecionada["valor"],
                sub_categoria=sub_categoria_selecionada["valor"],
                parcelas=parcelas,
                fixo=sempre["valor"],
                ja_pago=bool(switch_pago.value),
                valor_e_total=bool(switch_total.value),
                cartao=cartoes.get(seletor_pagamento.value) if not eh_receita else None,
                meta_id=(
                    int(seletor_meta.value)
                    if box_meta.visible and seletor_meta.value in metas else None
                ),
            )
        except ErroDeValidacao as erro:
            avisar(str(erro), ft.Colors.RED)
            return

        quantidade = len(novos)

        try:
            session.add_all(Produto(**dados) for dados in novos)
            session.commit()
        except Exception:
            session.rollback()
            avisar("Não foi possível salvar. Tente novamente.", ft.Colors.RED)
            raise

        if sempre["valor"]:
            tipo_texto = "Receita salva" if eh_receita else "Gasto fixo salvo"
            mensagem = f"{tipo_texto} para os próximos {quantidade} meses!"
        elif eh_receita:
            mensagem = "Receita salva com sucesso!"
        else:
            mensagem = (
                "Transação salva com sucesso!"
                if quantidade == 1
                else f"{quantidade} parcelas de {formatar_moeda(abs(novos[-1]['preco']))} salvas!"
            )
        if novos[0]["cartao_id"] is not None:
            mensagem = (
                f"Compra no cartão: cai na fatura de {novos[0]['data_vencimento']:%d/%m/%Y}"
                + (f" ({quantidade} parcelas até {novos[-1]['data_vencimento']:%m/%Y})" if quantidade > 1 else "")
                + "."
            )
        avisar(mensagem, ft.Colors.GREEN_700)

        # Limpa os campos para a próxima transação
        switch_pago.value = False
        input_nome.value = ""
        input_valor.value = ""
        data_selecionada["valor"] = None
        container_data.content = icone_data  # volta para o ícone do calendário
        campo_parcelas.value = "1"
        switch_total.value = False
        zerar_sempre()
        container_repetir_conteudo.content = botao_repetir_icone
        page.update()

    # Tudo que aparece na tela
    return ft.Column(
        [
            seletor_tipo,
            box_input_nome,
            box_input_valor,
            box_pagamento,
            box_sempre,
            box_meta,
            botao_data,
            botao_categoria,
            repetir_divida,
            box_pago,
            botao_salvar,
        ],
        spacing=10,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )
