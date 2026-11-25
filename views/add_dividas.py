import flet as ft
from core.models import Produto
import calendar


def dividas_view(page, session):
    
    # Guarda os valores
    data_selecionada = {"valor": None}
    categoria_selecionada = {"valor": "Casa"}
    sub_categoria_selecionada = {"valor": "Essencial"}
    tipo_transacao = {"valor": "Despesa"}
    pago_selecionado = {"valor": False}
    
    
    container_icone = ft.Container(
        content=ft.Icon(ft.Icons.LABEL, size=30),
        border_radius=5,
        padding=10,
        ink=True
    )

    def estilizar_campo(titulo, componente):
        return ft.Container(
            content=ft.Row([
                ft.Text(titulo,size=18, color=ft.Colors.BLACK ,weight="bold", expand=True),
                ft.Container(
                    content=componente,
                    expand=True,
                    alignment=ft.Alignment.CENTER
                ),
            ]),
            bgcolor=ft.Colors.WHITE,
            padding=20,
            border_radius=15,
            shadow=ft.BoxShadow(
                blur_radius=10,
                color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
                offset=ft.Offset(0, 4)
            ),
        )

    def pegar_data(e):
        data_selecionada["valor"] = date_picker.value
        texto_data.value = f"Data: {date_picker.value.strftime('%d/%m/%Y')}" # Formatei para ficar bonito
        page.update()

    date_picker = ft.DatePicker(on_change=pegar_data)
    if date_picker not in page.overlay:
        page.overlay.append(date_picker)

    def abrir_calendario(e):
        date_picker.open = True
        page.update()

    
    def selecionar_categoria_icon(e):
        dados = e.control.data
        categoria_selecionada["valor"] = dados["nome"]
        container_icone.content = ft.Icon(dados["icone"], size=30)
        page.update()
    
    def criar_opcao_categoria(icone, nome):
        return ft.Container(
            content=ft.Column([
                ft.Icon(icone, size=30, color="white"),
                ft.Text(nome, color="white", size=12)
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            on_click=selecionar_categoria_icon,
            data= {"nome": nome, "icone": icone},
            padding=10,
            border_radius=10,
            ink=True
        )
    
    seletor_sub= ft.SegmentedButton(
        selected=["Essencial"],
        allow_multiple_selection=False,
        on_change=lambda e: sub_categoria_selecionada.update({"valor": list(e.control.selected)[0]}),
        segments=[
            ft.Segment(value="Essencial",label=ft.Text("Essencial", weight="bold")),
            ft.Segment(value="Não Essencial", label=ft.Text("Não Essencial", weight="bold")),
            ft.Segment(value="Investimentos", label=ft.Text("Investimentos", weight="bold"))
        ],
        
    )
    
    check_pago_gaveta = ft.Checkbox(
        label="Ja está pago?",
        value=False,
        check_color="white",
        on_change=lambda e: pago_selecionado.update({"valor": e.control.value})
    )

    gaveta_categorias = ft.BottomSheet(
        ft.Container(
            height=450,
            padding=20,
            bgcolor=ft.Colors.RED_ACCENT_700,
            content=ft.Column([
                ft.Text("Pioridade do gasto:", color="white", size= 20,weight="bold"),
                ft.Container(content=seletor_sub, alignment=ft.Alignment.CENTER),
                
                ft.Divider(color="white24"),

                ft.Text("Escolha uma Categoria", color="white", size=20, weight="bold"),
                ft.ResponsiveRow([
                    ft.Column([criar_opcao_categoria(ft.Icons.RESTAURANT, "Alimentação")], col={"xs": 4}),
                    ft.Column([criar_opcao_categoria(ft.Icons.DIRECTIONS_CAR, "Transporte")], col={"xs": 4}),
                    ft.Column([criar_opcao_categoria(ft.Icons.HOME, "Casa")], col={"xs": 4}),
                    ft.Column([criar_opcao_categoria(ft.Icons.MEDICAL_SERVICES, "Saúde")], col={"xs": 4}),
                    ft.Column([criar_opcao_categoria(ft.Icons.SCHOOL, "Educação")], col={"xs": 4}),
                    ft.Column([criar_opcao_categoria(ft.Icons.AIRPLANEMODE_ACTIVE, "Lazer")], col={"xs": 4}),
                ], spacing=10),
                ft.Divider(color="white24"),

                

                check_pago_gaveta,
                ft.ElevatedButton(
                    "Confirmar",
                    bgcolor=ft.Colors.WHITE,
                    color="redaccent700",
                    expand=True,
                    on_click=lambda _: setattr(gaveta_categorias, "open", False ) or page.update(),
                )
            ], tight=True, spacing=15, scroll=ft.ScrollMode.AUTO),
        )
    )

    page.overlay.append(gaveta_categorias)

    def abrir_categorias(e):
        gaveta_categorias.open = True
        gaveta_categorias.update()

    container_icone.on_click = abrir_categorias
    
    
    # Caixa de PERGUNTAS
    input_nome = ft.TextField(label="Nome", expand=True)
    input_valor = ft.TextField(label="Valor",expand=True)

    # Caixa de TEXTO
    box_input_nome = estilizar_campo("Insira o nome", input_nome)
    box_input_valor = estilizar_campo("Insira o valor", input_valor)


    # ==========================================
    # LÓGICA DE REPETIÇÃO APLICADA AO SEU DESIGN
    # ==========================================
    campo_parcelas = ft.TextField(
        label="Quantos meses?", 
        value="1",
        bgcolor=ft.Colors.WHITE,
        color=ft.Colors.BLACK,
        expand=True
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

    repetir_divida = estilizar_campo(
        "Repetir",
        container_repetir_conteudo,
    )

    def adicionar_meses(data_original, meses_a_adicionar):
        mes = data_original.month - 1 + meses_a_adicionar
        ano = data_original.year + mes // 12
        mes = mes % 12 + 1
        dia = min(data_original.day, calendar.monthrange(ano, mes)[1])
        return data_original.replace(year=ano, month=mes, day=dia)
    # ==========================================


    texto_data = ft.Text("Nenhuma data selecionada")

    botao_data = estilizar_campo("Data",ft.IconButton(
        icon=ft.Icons.CALENDAR_MONTH,
        on_click=abrir_calendario
    ))

    botao_categoria = estilizar_campo("Categoria", container_icone,)

    def selecionar_tipo(e):
        tipo = e.control.data # Pegamos o valor do botão clicado
        tipo_transacao["valor"] = tipo
        
        if tipo == "Receita":
            btn_receita.style = ft.ButtonStyle(bgcolor=ft.Colors.GREEN_ACCENT_700, color=ft.Colors.WHITE)
            btn_despesa.style = ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE54)
            botao_salvar.controls[0].bgcolor = ft.Colors.GREEN_ACCENT_700
            botao_salvar.controls[0].text = "Salvar Receita"
        else:
            btn_despesa.style = ft.ButtonStyle(bgcolor=ft.Colors.RED_ACCENT_700, color=ft.Colors.WHITE)
            btn_receita.style = ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE54)
            botao_salvar.controls[0].bgcolor = ft.Colors.RED_ACCENT_700
            botao_salvar.controls[0].text = "Salvar Despesa"
        
        page.update()

    # 3. Os botões do seletor
    btn_despesa = ft.ElevatedButton(
        "Despesa", 
        data="Despesa", 
        on_click=selecionar_tipo,
        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_ACCENT_700, color=ft.Colors.WHITE),
        expand=True
    )
    
    btn_receita = ft.ElevatedButton(
        "Receita", 
        data="Receita", 
        on_click=selecionar_tipo,
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLACK_12, color=ft.Colors.WHITE),
        expand=True
    )

    # 4. Colocamos eles em uma Row para parecer um seletor
    seletor_tipo = ft.Container(
        content=ft.Row([btn_despesa, btn_receita], spacing=0),
        bgcolor=ft.Colors.WHITE,
        padding=20,
        border_radius=15,
        shadow=ft.BoxShadow(
            blur_radius=10,
            color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
            offset=ft.Offset(0, 4)
        ),
    )
    
    def add_divida(e):   # Função para adicionar novas transaçoes
        # Validações iniciais e formatação
        try:
            valor_base = float(input_valor.value.replace(",", "."))
            valor_final = -abs(valor_base) if tipo_transacao["valor"] == "Despesa" else abs(valor_base)
            
            qtd_parcelas = int(campo_parcelas.value) if campo_parcelas.value else 1
            if qtd_parcelas < 1: 
                qtd_parcelas = 1
        except ValueError:
            page.snack_bar = ft.SnackBar(ft.Text("Valores inválidos! Verifique o preço e as parcelas."), bgcolor=ft.Colors.RED)
            page.snack_bar.open = True
            page.update()
            return

        if data_selecionada["valor"] is None:
            page.snack_bar = ft.SnackBar(
                ft.Text("Selecione uma data primeiro!")
            )
            page.snack_bar.open = True
            page.update()
            return

        data_base = data_selecionada["valor"]

        # Laço para criar as parcelas no banco
        for i in range(qtd_parcelas):
            data_parcela = adicionar_meses(data_base, i)
            
            # Adiciona (1/5), (2/5) se for parcelado
            titulo_final = input_nome.value
            if qtd_parcelas > 1:
                titulo_final = f"{input_nome.value} ({i+1}/{qtd_parcelas})"

            nova = Produto(
                titulo = titulo_final,
                preco = valor_final,
                data_vencimento = data_parcela,
                categoria= categoria_selecionada["valor"],
                sub_categoria= sub_categoria_selecionada["valor"],
                tipo = tipo_transacao["valor"],
                pago = pago_selecionado["valor"] if i == 0 else False # Só a primeira nasce paga
            )
            session.add(nova)

        session.commit()

        # Feedback visual
        msg = "Transação salva com sucesso!" if qtd_parcelas == 1 else f"{qtd_parcelas} parcelas salvas!"
        page.snack_bar = ft.SnackBar(ft.Text(msg), bgcolor=ft.Colors.GREEN_700)
        page.snack_bar.open = True

        # limpar campos
        input_nome.value = ""
        input_valor.value = ""
        data_selecionada["valor"] = None
        texto_data.value = "Nenhuma data selecionada"
        campo_parcelas.value = "1"
        container_repetir_conteudo.content = botao_repetir_icone

        page.update()

    
    #botao para salvar dividas no banco de dados
    botao_salvar = ft.Row([
        ft.ElevatedButton(
            on_click=add_divida,
            content=ft.Text("Salvar", color="white"),
            style= ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=10),
            ),
            expand=True,
            bgcolor=ft.Colors.RED_ACCENT_700,
        )
    ])

    #Tudo que aparece na tela do App
    layout = ft.Column([
        seletor_tipo,
        box_input_nome, 
        box_input_valor,
        botao_data,
        botao_categoria,
        repetir_divida, # <-- Adicionado logo abaixo do botão de repetir
        botao_salvar,
        
    ],
        spacing=10,
        expand=True
    )


    return layout