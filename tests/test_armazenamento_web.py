"""Versão web: onde ficam os dados no navegador e nada muda no PC/celular."""

import asyncio
import types

from core import armazenamento_web
from core.database import BASE_DIR, pasta_de_dados

NAVEGADOR = types.SimpleNamespace(platform="emscripten")
PC = types.SimpleNamespace(platform="win32")


def test_reconhece_o_navegador():
    assert armazenamento_web.no_navegador(NAVEGADOR)
    assert not armazenamento_web.no_navegador(PC)
    assert not armazenamento_web.no_navegador()  # os testes rodam no PC


def test_no_navegador_o_banco_fica_na_pasta_ligada_ao_indexeddb(tmp_path, monkeypatch):
    monkeypatch.setattr(armazenamento_web, "PASTA_NO_NAVEGADOR", str(tmp_path / "dados"))
    assert pasta_de_dados({}, NAVEGADOR) == tmp_path / "dados"


def test_variavel_propria_vale_tambem_no_navegador(tmp_path):
    assert pasta_de_dados({"SAVE_WALLET_DADOS": str(tmp_path)}, NAVEGADOR) == tmp_path


def test_no_pc_continua_na_raiz_do_projeto():
    assert pasta_de_dados({}, PC) == BASE_DIR


def test_fora_do_navegador_nao_faz_nada(tmp_path):
    from sqlalchemy import create_engine

    armazenamento_web.montar(tmp_path)  # não monta nada (e não quebra)
    asyncio.run(armazenamento_web.carregar())
    armazenamento_web.salvar_logo()

    engine = create_engine("sqlite://")
    armazenamento_web.salvar_ao_gravar(engine)
    assert len(engine.dispatch.commit) == 0
    assert armazenamento_web._pasta_montada is None


def test_varios_commits_seguidos_viram_um_salvamento_so(monkeypatch):
    chamadas = []

    async def sincronizar_falso(carregando):
        chamadas.append(carregando)
        await asyncio.sleep(0)

    monkeypatch.setattr(armazenamento_web, "_sincronizar", sincronizar_falso)

    async def cenario():
        gravador = armazenamento_web._Gravador()
        for _ in range(5):
            gravador.agendar(atraso=0.01)
        await asyncio.sleep(0.05)
        return gravador

    gravador = asyncio.run(cenario())
    assert chamadas == [False]  # False = gravar no IndexedDB
    assert not gravador.agendado and not gravador.rodando


def test_commit_durante_um_salvamento_salva_de_novo_depois(monkeypatch):
    chamadas = []

    async def cenario():
        gravador = armazenamento_web._Gravador()

        async def sincronizar_lento(carregando):
            chamadas.append(carregando)
            if len(chamadas) == 1:
                gravador.agendar(atraso=0)  # novo commit no meio do salvamento
                await asyncio.sleep(0.02)

        monkeypatch.setattr(armazenamento_web, "_sincronizar", sincronizar_lento)
        gravador.agendar(atraso=0)
        await asyncio.sleep(0.1)

    asyncio.run(cenario())
    assert chamadas == [False, False]
