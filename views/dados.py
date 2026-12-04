"""
Tela "Backup dos dados": exportar o banco para um arquivo e restaurar a
partir de um arquivo exportado antes.

No celular é o jeito de não perder os lançamentos ao trocar de aparelho ou
reinstalar o app: exporte para o Drive/Downloads e restaure depois.

Na versão web (iPhone) os dados ficam só naquele navegador: o backup é baixado
como arquivo e a restauração usa o envio de arquivo do navegador.
"""

from pathlib import Path

import flet as ft

from core import armazenamento_web, backup
from core.database import BACKUP_DIR, DB_PATH, engine
from views.comum import COR_TEMA, cartao, tela_com_voltar, titulo_secao
from views.tema import COR_TEXTO_SUAVE


def _no_celular_ou_web(page) -> bool:
    return page.web or page.platform.is_mobile()


def dados_view(page, session):
    status = ft.Text("", size=12, color=COR_TEXTO_SUAVE)

    def avisar(mensagem, cor=ft.Colors.GREEN_700):
        page.show_dialog(ft.SnackBar(content=ft.Text(mensagem, color=ft.Colors.WHITE if cor else None), bgcolor=cor))

    # ---------- exportar ----------
    async def exportar(e):
        try:
            session.commit()
            conteudo = backup.exportar_bytes(DB_PATH)
            nome = backup.nome_do_arquivo()
            caminho = await ft.FilePicker().save_file(
                dialog_title="Salvar backup do Save Wallet",
                file_name=nome,
                src_bytes=conteudo,
            )
            if not caminho:
                return  # cancelou
            if not _no_celular_ou_web(page):
                # No PC o seletor só devolve o caminho: quem grava é o app.
                Path(caminho).write_bytes(conteudo)
            avisar("Backup salvo.")
        except Exception as erro:  # noqa: BLE001
            avisar(f"Não foi possível exportar: {erro}", ft.Colors.RED_700)

    # ---------- restaurar ----------
    async def escolher_arquivo(e):
        arquivos = await ft.FilePicker().pick_files(
            dialog_title="Escolha o backup do Save Wallet (.db)",
            with_data=True,
        )
        await conferir_arquivo(arquivos)

    async def ao_escolher_no_navegador(e):  # versão web
        await conferir_arquivo(e.files)

    async def conferir_arquivo(arquivos):
        if not arquivos:
            return

        arquivo = arquivos[0]
        conteudo = arquivo.bytes
        if conteudo is None and arquivo.path:
            conteudo = Path(arquivo.path).read_bytes()

        try:
            info = backup.ler_backup(conteudo or b"")
        except backup.BackupInvalido as erro:
            avisar(str(erro), ft.Colors.RED_700)
            return

        confirmar(arquivo.name, conteudo, info)

    def confirmar(nome, conteudo, info):
        async def fechar(e):
            page.pop_dialog()

        async def restaurar(e):
            page.pop_dialog()
            try:
                session.rollback()
                session.close()
                _, copia = backup.restaurar(conteudo, DB_PATH, engine, BACKUP_DIR)
                armazenamento_web.salvar_logo()  # versão web: grava já no navegador
            except Exception as erro:  # noqa: BLE001
                avisar(f"Não foi possível restaurar: {erro}", ft.Colors.RED_700)
                return
            if copia:
                status.value = f"Os dados anteriores foram guardados em backups/{copia.name}."
            avisar(f"Dados restaurados: {info.lancamentos} lançamentos.")
            await page.push_route("/")

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Restaurar este backup?"),
                content=ft.Text(
                    f"{nome}\n{info.lancamentos} lançamentos.\n\n"
                    "Os dados atuais do app serão substituídos. Uma cópia deles fica "
                    "guardada em backups/ antes da troca."
                ),
                actions=[
                    ft.TextButton("Cancelar", on_click=fechar),
                    ft.TextButton(
                        "Restaurar",
                        on_click=restaurar,
                        style=ft.ButtonStyle(color=COR_TEMA),
                    ),
                ],
            )
        )

    # No navegador do iPhone o seletor de arquivo só abre se for aberto no
    # próprio toque (sem passar pelo Python antes): por isso a ação PickFiles.
    if page.web:  # versão web
        seletor = ft.FilePicker(on_result=ao_escolher_no_navegador)
        botao_restaurar = ft.OutlinedButton(
            content="Escolher arquivo",
            icon=ft.Icons.DOWNLOAD,
            action=ft.PickFiles(
                seletor,
                dialog_title="Escolha o backup do Save Wallet (.db)",
                with_data=True,
                cancel_upload_on_window_blur=False,
            ),
        )
        dica = (
            "Importante: nesta versão web os dados ficam guardados só neste navegador. "
            "Exporte com frequência e guarde o arquivo no iCloud Drive (app Arquivos) "
            "ou no Google Drive. Se o navegador apagar os dados, é só restaurar."
        )
    else:
        botao_restaurar = ft.OutlinedButton(
            content="Escolher arquivo",
            icon=ft.Icons.DOWNLOAD,
            on_click=escolher_arquivo,
        )
        dica = (
            "Dica: exporte de vez em quando e guarde o arquivo no Google Drive. "
            "Ao reinstalar o app ou trocar de celular, é só restaurar."
        )

    conteudo = ft.Column(
        [
            cartao(
                ft.Column(
                    [
                        titulo_secao(
                            "Exportar dados",
                            "Salva um arquivo .db com todos os lançamentos, cartões, metas e configurações.",
                        ),
                        ft.Button(
                            content="Exportar backup",
                            icon=ft.Icons.UPLOAD_FILE,
                            bgcolor=COR_TEMA,
                            color="white",
                            on_click=exportar,
                        ),
                    ],
                    spacing=12,
                )
            ),
            cartao(
                ft.Column(
                    [
                        titulo_secao(
                            "Restaurar dados",
                            "Troca os dados do app pelos de um backup exportado antes.",
                        ),
                        botao_restaurar,
                    ],
                    spacing=12,
                )
            ),
            ft.Text(
                dica,
                size=12,
                color=COR_TEXTO_SUAVE,
            ),
            status,
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    return tela_com_voltar(page, "/dados", "Backup dos dados", conteudo)
