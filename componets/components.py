import flet as ft
 


class Divida(ft.Row):
    def __init__(self, produto, session, atualizar_lista, atualizar_total, page):
        super().__init__()
        self.atualizar_total = atualizar_total
        self.atualizar_lista = atualizar_lista
        self.page_ref = page
        self.session = session
        self.produto = produto
        data_inicial = produto.data_vencimento
        

        if hasattr(data_inicial, "strftime"):
            data_inicial = data_inicial.strftime("%d/%m/%y")

        self.data_selecionada = data_inicial

        icone_cor = self.produto.tipo
        if icone_cor == "Receita":
            pass
        else:
            pass

        # TEXTOS
        
        self.text_nome = ft.Text(f"{produto.titulo}", size=18, weight="bold", expand=True)
        self.text_valor = ft.Text(f"R$ {produto.preco:.2f} >", size=16,weight="bold", expand=True,)
        self.text_data = ft.Text(f"{self.data_selecionada}", size=12, weight="bold", color="grey",)
        
        
        self.nome_edit = ft.TextField(value=produto.titulo, visible=False, expand=True)
        self.valor_edit = ft.TextField(value=str(produto.preco), visible=False, expand=True)


        # CHECK_BOX
        self.check_pago = ft.Checkbox(value=self.produto.pago, label="Pago",
                                      visible=self.produto.preco < 0,
                                    on_change=self.marcar_como_pago)

        # BOTOES
        self.edit_button = ft.IconButton(icon=ft.Icons.EDIT, on_click= self.edit) 
        self.save_button = ft.IconButton(icon=ft.Icons.SAVE, on_click= self.save, visible= False, icon_color="green")
        self.delete_button = ft.IconButton(icon=ft.Icons.DELETE, on_click= self.delete, icon_color="red")
        self.tag_button = ft.IconButton(icon=ft.Icons.LABEL)
        self.data_edit_button = ft.IconButton(icon=ft.Icons.CALENDAR_MONTH, on_click=self.abrir_calendario, visible=False)

        #date picker
        self.date_picker = ft.DatePicker(on_change=self.pegar_data)
        self.page_ref.overlay.append(self.date_picker)
        


        self.controls = [
            ft.Container(
                content=ft.Icon(self.produto.icone_nome, color=ft.Colors.WHITE),
                bgcolor=self.produto.icone_cor,
                padding=10,
                border_radius=10,
            ),

            ft.Column([
                self.text_nome,
                self.text_data
                        
            ], expand=True, spacing=5),

            ft.Column([
                self.text_valor,
                self.nome_edit,
                self.valor_edit,
                self.data_edit_button,
                #self.edit_button,
                #self.save_button,
                #self.delete_button, 
            ], horizontal_alignment=ft.CrossAxisAlignment.END),
        ]
    
    def marcar_como_pago(self, e):
        self.produto.pago = self.check_pago.value
        self.session.commit()
        self.atualizar_total()
        self.page_ref.update()
        
    def pegar_data(self, e):
        if self.date_picker.value:

            data_br = self.date_picker.value.strftime("%d/%m/%y")
            self.data_selecionada = data_br

            self.text_data.value = data_br
            self.update()

    def abrir_calendario(self, e):
        self.date_picker.open = True
        self.page_ref.update()

    def save(self, e):
        
        self.produto.titulo = self.nome_edit.value
        self.produto.preco = float(self.valor_edit.value)
        self.produto.data_vencimento = self.data_selecionada
        self.session.commit()

        # atualiza texto
        self.text_nome.value = self.produto.titulo
        self.text_valor.value = f"R$ {self.produto.preco} >"
        self.text_data.value = {self.data_selecionada}
    
        self.toggle_mode(False)
        self.update()
        self.atualizar_lista()
        self.atualizar_total()

    def edit(self, e):
        self.toggle_mode(True)
        self.update()

    def toggle_mode(self, editing):
        self.text_nome.visible = not editing
        self.text_valor.visible = not editing
        self.text_data.visible = not editing
        self.edit_button.visible = not editing
        self.delete_button.visible = not editing

        self.nome_edit.visible = editing
        self.valor_edit.visible = editing
        self.data_edit_button.visible = editing
        self.save_button.visible = editing
    
        

    def delete(self, e):
        self.session.delete(self.produto)
        self.session.commit()
        self.atualizar_lista()
        self.atualizar_total()

    