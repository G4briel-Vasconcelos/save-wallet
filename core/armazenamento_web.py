"""
Guardar os dados quando o app roda no navegador (versão web / iPhone).

No navegador o Python roda no Pyodide, que tem um sistema de arquivos só em
memória: sem isto, o banco sumiria ao fechar a aba. A pasta de dados é montada
no IDBFS, que copia os arquivos para o IndexedDB do navegador:

  montar(pasta)              -> liga a pasta ao IndexedDB (no import do database)
  await carregar()           -> traz do IndexedDB os arquivos salvos antes
  salvar_ao_gravar(engine)   -> depois de cada commit, salva no IndexedDB
  salvar_logo()              -> pede para salvar agora (ex.: depois de restaurar)

No PC e no APK nada disso roda: no_navegador() é False e as funções não fazem
nada.
"""

import asyncio
import logging
import sys

log = logging.getLogger("save_wallet")

# Pasta (dentro do navegador) onde ficam o banco e os backups automáticos.
PASTA_NO_NAVEGADOR = "/save_wallet_dados"

# Espera um pouco depois do commit, para juntar vários commits seguidos num
# único salvamento.
ATRASO_PARA_SALVAR = 0.3

_pasta_montada = None


def no_navegador(modulo_sys=sys) -> bool:
    """True quando o app roda dentro do navegador (Pyodide / flet build web)."""
    return modulo_sys.platform == "emscripten"


def _fs():
    import pyodide_js  # só existe dentro do Pyodide

    return pyodide_js.FS


def montar(pasta=PASTA_NO_NAVEGADOR) -> None:
    """Liga a pasta ao IndexedDB. Precisa rodar antes de abrir o banco."""
    global _pasta_montada
    if not no_navegador() or _pasta_montada:
        return

    from js import Object
    from pyodide.ffi import to_js

    fs = _fs()
    pasta = str(pasta)
    fs.mkdirTree(pasta)
    fs.mount(fs.filesystems.IDBFS, to_js({}, dict_converter=Object.fromEntries), pasta)
    _pasta_montada = pasta
    _pedir_armazenamento_persistente()


def _pedir_armazenamento_persistente() -> None:
    """Pede ao navegador para não apagar os dados sozinho (quando ele deixa)."""
    try:
        from js import navigator

        armazenamento = getattr(navigator, "storage", None)
        if armazenamento is not None and hasattr(armazenamento, "persist"):
            armazenamento.persist()
    except Exception:  # noqa: BLE001 - é só um pedido; sem ele o app funciona
        log.debug("navigator.storage.persist() indisponível", exc_info=True)


def _sincronizar(carregando: bool) -> asyncio.Future:
    """FS.syncfs como Future: True traz do IndexedDB, False grava nele."""
    from pyodide.ffi import create_once_callable

    futuro = asyncio.get_event_loop().create_future()

    def terminou(erro=None):
        if futuro.done():
            return
        if erro:
            futuro.set_exception(RuntimeError(f"IndexedDB: {erro}"))
        else:
            futuro.set_result(None)

    _fs().syncfs(carregando, create_once_callable(terminou))
    return futuro


async def carregar() -> None:
    """Traz para a memória o banco salvo no navegador (antes do init_db)."""
    if not _pasta_montada:
        return
    await _sincronizar(True)


class _Gravador:
    """Agenda o salvamento no IndexedDB sem rodar dois ao mesmo tempo."""

    def __init__(self):
        self.agendado = False
        self.rodando = False
        self.de_novo = False

    def agendar(self, atraso=ATRASO_PARA_SALVAR):
        if self.agendado:
            return
        self.agendado = True
        laco = asyncio.get_event_loop()
        laco.call_later(atraso, lambda: asyncio.ensure_future(self._gravar()))

    async def _gravar(self):
        self.agendado = False
        if self.rodando:
            self.de_novo = True
            return
        self.rodando = True
        try:
            await _sincronizar(False)
        except Exception:  # noqa: BLE001
            log.exception("não foi possível salvar os dados no navegador")
        finally:
            self.rodando = False
        if self.de_novo:
            self.de_novo = False
            self.agendar(0)


_gravador = _Gravador()


def salvar_logo() -> None:
    """Agenda a gravação no IndexedDB (não faz nada fora do navegador)."""
    if _pasta_montada:
        _gravador.agendar()


def salvar_ao_gravar(engine) -> None:
    """Salva no IndexedDB logo depois de cada commit feito pelo engine."""
    if not _pasta_montada:
        return

    from sqlalchemy import event

    event.listen(engine, "commit", lambda conexao: salvar_logo())
