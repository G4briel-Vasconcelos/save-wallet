"""Tela de metas: reserva de emergência e objetivos (viagem, carro...)."""

from datetime import date, datetime

import flet as ft

from core import metas as m
from core.servicos import ErroDeValidacao, ler_valor_positivo
from core.utils import formatar_moeda
from views.comum import cartao as card, tela_com_voltar, titulo_secao
from views.tema import COR_TEXTO_SUAVE, COR_TRILHA, COR_POSITIVO, COR_NEGATIVO

COR_OK = COR_POSITIVO
COR_ATENCAO = ft.Colors.AMBER_800
COR_RUIM = COR_NEGATIVO


def _meses(x: float) -> str:
    texto = f"{x:.1f}".replace(".", ",").replace(",0", "")
    return f"{texto} {'mês' if x == 1 else 'meses'}"


def metas_view(page, session):
    hoje = date.today()
    raiz = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def avisar(mensagem, cor=ft.Colors.GREEN_700):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    # ---------------- DIÁLOGOS ----------------
    def abrir_movimento(meta: m.ProgressoMeta, resgate: bool):
        valor = ft.TextField(label="Valor", hint_text="Ex.: 500,00", autofocus=True)
        erro = ft.Text("", color=COR_RUIM, size=12)

        def confirmar(e):
            try:
                m.movimentar(session, meta.id, ler_valor_positivo(valor.value), hoje, resgate=resgate)
            except (ValueError, ErroDeValidacao) as err:
                erro.value = str(err)
                page.update()
                return
            page.pop_dialog()
            avisar("Resgate registrado!" if resgate else "Dinheiro guardado!")
            montar()

        explicacao = (
            "O valor volta para a sua conta (entra como receita recebida hoje)."
            if resgate else
            "O valor sai da sua conta hoje e conta como \"Guardei\" no Planejamento."
        )
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text(f"{'Resgatar de' if resgate else 'Guardar em'} {meta.nome}"),
            content=ft.Column([ft.Text(explicacao, size=13), valor, erro], tight=True, spacing=10),
            actions=[
                ft.TextButton(content=ft.Text("Cancelar"), on_click=lambda e: page.pop_dialog()),
                ft.TextButton(content=ft.Text("Confirmar"), on_click=confirmar),
            ],
        ))

    def abrir_formulario(tipo: str, existente=None):
        from core.models import Meta

        registro = session.get(Meta, existente.id) if existente else None
        nome = ft.TextField(
            label="Nome",
            value=registro.nome if registro else ("Reserva de emergência" if tipo == m.TIPO_RESERVA else ""),
        )
        valor = ft.TextField(
            label="Valor fixo (opcional)" if tipo == m.TIPO_RESERVA else "Quanto quer juntar",
            hint_text="Ex.: 6.000,00",
            value=formatar_moeda(registro.valor_alvo).replace("R$ ", "") if registro and registro.valor_alvo else "",
        )
        meses = ft.TextField(
            label="Quantos meses de gastos essenciais?", keyboard_type=ft.KeyboardType.NUMBER,
            value=str(registro.meses_reserva if registro and registro.meses_reserva else m.MESES_RESERVA_PADRAO),
            visible=tipo == m.TIPO_RESERVA,
        )
        prazo = {"valor": registro.prazo if registro else None}
        texto_prazo = ft.Text(prazo["valor"].strftime("%d/%m/%Y") if prazo["valor"] else "Sem prazo", size=14)

        def pegar_prazo(e):
            if picker.value:
                v = picker.value
                prazo["valor"] = v.date() if isinstance(v, datetime) else v
                texto_prazo.value = prazo["valor"].strftime("%d/%m/%Y")
                page.update()

        picker = ft.DatePicker(on_change=pegar_prazo, first_date=datetime(hoje.year, hoje.month, hoje.day))
        linha_prazo = ft.Row(
            [ft.Text("Prazo:", size=14, weight="bold"), texto_prazo,
             ft.IconButton(ft.Icons.CALENDAR_MONTH, on_click=lambda e: page.show_dialog(picker))],
            visible=tipo == m.TIPO_OBJETIVO,
        )
        erro = ft.Text("", color=COR_RUIM, size=12)

        def salvar(e):
            try:
                alvo = ler_valor_positivo(valor.value) if (valor.value or "").strip() else None
                try:
                    qtd_meses = int((meses.value or "").strip()) if tipo == m.TIPO_RESERVA else None
                except ValueError:
                    raise ValueError("Informe o número de meses (1 a 24).")
                m.salvar_meta(session, nome.value, tipo, alvo, prazo["valor"], qtd_meses,
                              existente.id if existente else None)
            except (ValueError, ErroDeValidacao) as err:
                erro.value = str(err)
                page.update()
                return
            page.pop_dialog()
            avisar("Meta salva!")
            montar()

        acoes = [
            ft.TextButton(content=ft.Text("Cancelar"), on_click=lambda e: page.pop_dialog()),
            ft.TextButton(content=ft.Text("Salvar"), on_click=salvar),
        ]
        if existente:
            def arquivar(e):
                m.arquivar_meta(session, existente.id)
                page.pop_dialog()
                avisar("Meta arquivada. Os lançamentos continuam no extrato.")
                montar()
            acoes.insert(0, ft.TextButton(content=ft.Text("Arquivar", color=COR_RUIM), on_click=arquivar))

        ajuda = (
            "Deixe o valor vazio para o app calcular: meses x média dos seus gastos "
            "essenciais dos últimos 3 meses."
            if tipo == m.TIPO_RESERVA else
            "Com prazo, o app mostra quanto guardar por mês."
        )
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Reserva de emergência" if tipo == m.TIPO_RESERVA else ("Editar meta" if existente else "Nova meta")),
            content=ft.Column([nome, meses, valor, linha_prazo, ft.Text(ajuda, size=12, color=COR_TEXTO_SUAVE), erro],
                              tight=True, spacing=10),
            actions=acoes,
        ))

    # ---------------- CARDS ----------------
    def botoes(p):
        return ft.Row(
            [
                ft.Button(content="Guardar", icon=ft.Icons.ADD, bgcolor=ft.Colors.GREEN_700, color="white",
                          on_click=lambda e: abrir_movimento(p, False), expand=True),
                ft.OutlinedButton(content="Resgatar", icon=ft.Icons.REMOVE,
                                  on_click=lambda e: abrir_movimento(p, True), expand=True,
                                  disabled=p.guardado <= 0),
            ],
            spacing=8,
        )

    def cabecalho(p, icone, cor):
        return ft.Row(
            [
                ft.Icon(icone, color=cor),
                ft.Text(p.nome, size=16, weight="bold", expand=True),
                ft.IconButton(ft.Icons.EDIT_OUTLINED, tooltip="Editar",
                              on_click=lambda e: abrir_formulario(p.tipo, p)),
            ]
        )

    def barra(p, cor):
        return ft.ProgressBar(value=p.fracao, color=cor, bgcolor=COR_TRILHA, bar_height=10, border_radius=5)

    def card_reserva(p: m.ProgressoMeta):
        cobertos = p.meses_cobertos
        cor = COR_OK if p.concluida else COR_ATENCAO if (cobertos or 0) >= 3 else COR_RUIM
        linhas = [
            cabecalho(p, ft.Icons.SHIELD_OUTLINED, cor),
            ft.Text(f"{formatar_moeda(p.guardado)} de {formatar_moeda(p.alvo)}", size=20, weight="bold"),
            barra(p, cor),
        ]
        if cobertos is not None:
            linhas.append(ft.Text(
                f"Cobre {_meses(cobertos)} dos seus gastos essenciais "
                f"({formatar_moeda(p.custo_essencial)}/mês).",
                size=13, weight="bold", color=cor,
            ))
        else:
            linhas.append(ft.Text("Cadastre suas despesas essenciais para o app calcular a reserva ideal.",
                                  size=12, color=COR_TEXTO_SUAVE))
        linhas.append(ft.Text(
            "Reserva completa! Agora os próximos aportes podem ir para outras metas." if p.concluida
            else f"Faltam {formatar_moeda(p.falta)}. A reserva vem antes dos outros investimentos: "
                 "é ela que evita dívida quando algo inesperado acontece.",
            size=12, color=COR_TEXTO_SUAVE,
        ))
        linhas.append(botoes(p))
        return card(ft.Column(linhas, spacing=8))

    def card_objetivo(p: m.ProgressoMeta):
        cor = COR_OK if p.concluida else COR_RUIM if p.atrasada else ft.Colors.BLUE_700
        if p.concluida:
            detalhe = "Meta alcançada!"
        elif p.atrasada:
            detalhe = f"O prazo ({p.prazo:%d/%m/%Y}) passou. Faltam {formatar_moeda(p.falta)}."
        elif p.aporte_mensal is not None:
            detalhe = (f"Guarde {formatar_moeda(p.aporte_mensal)} por mês até {p.prazo:%m/%Y} "
                       f"({p.meses_restantes} {'mês' if p.meses_restantes == 1 else 'meses'}).")
        else:
            detalhe = f"Faltam {formatar_moeda(p.falta)}. Sem prazo definido."
        return card(ft.Column(
            [
                cabecalho(p, ft.Icons.FLAG_OUTLINED, cor),
                ft.Text(f"{formatar_moeda(p.guardado)} de {formatar_moeda(p.alvo)}", size=18, weight="bold"),
                barra(p, cor),
                ft.Text(f"{p.fracao * 100:.0f}% · {detalhe}", size=13, color=cor, weight="bold"),
                botoes(p),
            ],
            spacing=8,
        ))

    def montar():
        progresso = m.listar_metas(session, hoje)
        reserva = next((p for p in progresso if p.tipo == m.TIPO_RESERVA), None)
        objetivos = [p for p in progresso if p.tipo != m.TIPO_RESERVA]

        controles = []
        if reserva:
            controles.append(card_reserva(reserva))
        else:
            custo = m.custo_essencial(session, hoje)
            sugestao = (f"Com seus gastos essenciais de {formatar_moeda(custo)}/mês, "
                        f"o ideal são {formatar_moeda(custo * m.MESES_RESERVA_PADRAO)} (6 meses)."
                        if custo else "O ideal é ter de 3 a 6 meses dos seus gastos essenciais guardados.")
            controles.append(card(ft.Column([
                titulo_secao("Reserva de emergência", "O primeiro passo antes de qualquer outro investimento."),
                ft.Text(sugestao, size=13),
                ft.Row([ft.Button(content="Criar minha reserva", icon=ft.Icons.SHIELD_OUTLINED,
                                  bgcolor=ft.Colors.GREEN_700, color="white", expand=True,
                                  on_click=lambda e: abrir_formulario(m.TIPO_RESERVA))]),
            ], spacing=8)))

        controles.append(ft.Row([ft.OutlinedButton(content="Nova meta", icon=ft.Icons.ADD, expand=True,
                                                   on_click=lambda e: abrir_formulario(m.TIPO_OBJETIVO))]))
        controles += [card_objetivo(p) for p in objetivos]
        raiz.controls = controles
        page.update()

    montar()
    return tela_com_voltar(page, "/metas", "Metas", raiz)
