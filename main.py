import flet as ft
import traceback
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.models import Base, Produto 
from views.home import home_view
from views.lista_dividas import lista_divida
from views.add_dividas import dividas_view
from views.graficos import mostrar_graficos
from views.calendario import agenda
 
# 1. Configura o Banco de Dados
engine = create_engine("sqlite:///test_wallet.db")
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)
session = Session()

def main(page: ft.Page):
    page.title = "Save Wallet"
    page.window_width = 450
    page.window_height = 650
    page.theme_mode = ft.ThemeMode.LIGHT
    


    def route_change(e):
        print(f"EVENTO DE ROTA DISPARADO! Rota nova: {page.route}")
        try:
            page.views.clear()


            # ABRIR TELA HOME
            if page.route == "/":
                print("Entrou no IF da Home")
                
                conteudo_home, barra_nav = home_view(page, session, 0)

                page.views.append(
                    ft.View(
                        route= "/",
                        controls= [conteudo_home],
                        navigation_bar=barra_nav,
                        vertical_alignment=ft.MainAxisAlignment.START,
                        padding=0
                    )
                )

            # ABRIR CALENDARIO
            elif page.route == "/calendario":
                print("ENTROU NO ELIF DE CALENDARIO")
                conteudo_home, barra_nav = home_view(page, session, 1)

                page.views.append(
                    ft.View(
                        route= "/calendario",
                        padding=0,
                        controls=[
                            ft.AppBar(
                                title=ft.Text("CALENDARIO", weight="bold"),
                                center_title=True,
                                bgcolor=ft.Colors.RED_ACCENT_700,
                                color= "white"
                            ),
                            agenda(page)
                        ],
                        navigation_bar = barra_nav
                    )
                )
            

            # ABRIR TELA ADICIONAR DIVIDAS
            elif page.route == "/dividas":
                print("ENTROU NO ELIF DE DIVIDAS!")

                conteudo_home, barra_nav = home_view(page, session, 2)
                
                page.views.append(
                        ft.View(
                            route= "/dividas",
                            padding=0,
                            controls=[
                                ft.AppBar(
                                    title=ft.Text("Nova Transação", weight="bold"),
                                    center_title=True,
                                    bgcolor=ft.Colors.RED_ACCENT_700,
                                    color="White"
                                ),
                                ft.Container(
                                    padding=8.5,
                                    content= dividas_view(page, session),
                                    expand=True
                                )
                        ],
                        navigation_bar = barra_nav
                    )
                )

            # ABRIR TELA DE GASTOS
            elif page.route == "/gastos":
                print("ENTROU NO ELIF DE GASTOS!")
                
                conteudo_home, barra_nav = home_view(page, session, 3)

                page.views.append(
                    ft.View(
                        route= "/gastos",
                        padding=0,
                        controls=[
                            ft.AppBar(
                                title= ft.Text("Gastos", weight="bold"),
                                center_title=True,
                                bgcolor=ft.Colors.RED_ACCENT_700,
                                color="White"
                            ),
                            ft.Container(
                                padding=8.5,
                                content= lista_divida(page, session),
                                expand=True
                            )
                        ],
                        navigation_bar = barra_nav
                    )
                )


            # ABRIR TELA DE GRAFICOS
            elif page.route == "/graficos":
                print("ENTROU NO ELIF DE GASTOS")

                conteudo_home, barra_nav = home_view(page, session, 4)

                page.views.append(
                    ft.View(
                        route="/graficos",
                        padding=0,
                        controls=[
                            ft.AppBar(
                                title= ft.Text("GRÁFICOS", weight="bold"),
                                center_title=True,
                                bgcolor=ft.Colors.RED_ACCENT_700,
                                color="white"
                            ),
                            mostrar_graficos(page, session)
                        ],
                        navigation_bar = barra_nav
                    )
                )
            elif page.route.startswith("/detalhes/"):
                print(f"ENTROU NO ELIF DETALHES! ROTA: {page.route}")

                produto_id = page.route.split("/")[2]

                from views.detalhes_divida import detalhes_view
                view_detalhes = detalhes_view(page, session, produto_id)
                page.views.append(view_detalhes)

            page.update()
            
        except Exception as ex:
            print("\n=== erro fatal detectado===")
            traceback.print_exc()
            print("==============\n")

    def view_pop(view):
        page.views.pop()
        top_view = page.views[-1]
        page.go(top_view.route)

    page.on_route_change = route_change
    page.on_view_pop = view_pop
    
    page.route = "/"
    route_change(None)
    page.update()

if __name__ == "__main__":
    ft.run(main)