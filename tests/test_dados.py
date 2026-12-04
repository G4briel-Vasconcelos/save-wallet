"""Pasta de dados (PC x celular) e exportar/restaurar backup."""

import sqlite3
import types
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core import backup
from core.database import BASE_DIR, init_db, pasta_de_dados, roda_no_celular
from core.migracoes import VERSAO_ATUAL
from core.models import Produto

PC = types.SimpleNamespace(platform="win32")
ANDROID = types.SimpleNamespace(platform="android")


# ---------- pasta de dados ----------
def test_no_pc_fica_na_raiz_do_projeto_mesmo_com_flet_run(tmp_path):
    ambiente = {"FLET_APP_STORAGE_DATA": str(tmp_path / ".flet" / "storage" / "data")}
    assert pasta_de_dados(ambiente, PC) == BASE_DIR


def test_no_android_usa_a_pasta_do_app(tmp_path):
    ambiente = {"FLET_APP_STORAGE_DATA": str(tmp_path / "files" / "data")}
    pasta = pasta_de_dados(ambiente, ANDROID)
    assert pasta == tmp_path / "files" / "data"
    assert pasta.is_dir()


def test_android_reconhecido_pelas_variaveis_do_sistema():
    linux = types.SimpleNamespace(platform="linux")
    assert roda_no_celular({"ANDROID_DATA": "/data", "ANDROID_ROOT": "/system"}, linux)
    assert not roda_no_celular({}, linux)


def test_variavel_propria_vale_em_qualquer_lugar(tmp_path):
    assert pasta_de_dados({"SAVE_WALLET_DADOS": str(tmp_path)}, PC) == tmp_path


def test_android_sem_variavel_do_flet_cai_na_raiz():
    assert pasta_de_dados({}, ANDROID) == BASE_DIR


# ---------- backup ----------
def _banco(caminho, titulos):
    engine = create_engine(f"sqlite:///{caminho.as_posix()}")
    init_db(engine, caminho)
    s = sessionmaker(bind=engine)()
    for t in titulos:
        s.add(Produto(titulo=t, preco=10, tipo="Despesa"))
    s.commit()
    s.close()
    return engine


def _titulos(caminho):
    con = sqlite3.connect(caminho)
    try:
        return sorted(t for (t,) in con.execute('SELECT titulo FROM "Produto"'))
    finally:
        con.close()


def test_nome_do_arquivo():
    assert backup.nome_do_arquivo(datetime(2026, 12, 4, 9, 5)) == "save_wallet-2026-12-04-0905.db"


def test_exportar_e_ler(tmp_path):
    caminho = tmp_path / "save_wallet.db"
    _banco(caminho, ["Mercado", "Luz"]).dispose()

    conteudo = backup.exportar_bytes(caminho)
    info = backup.ler_backup(conteudo)
    assert info.lancamentos == 2
    assert info.versao == VERSAO_ATUAL


@pytest.mark.parametrize("conteudo", [b"", b"qualquer coisa", b"SQLite format 3\x00" + b"\x00" * 50])
def test_arquivo_que_nao_e_backup(conteudo):
    with pytest.raises(backup.BackupInvalido):
        backup.ler_backup(conteudo)


def test_banco_sqlite_de_outro_app(tmp_path):
    outro = tmp_path / "outro.db"
    con = sqlite3.connect(outro)
    con.execute("CREATE TABLE notas (id INTEGER)")
    con.commit()
    con.close()
    with pytest.raises(backup.BackupInvalido, match="não é um backup"):
        backup.ler_backup(outro.read_bytes())


def test_backup_de_versao_mais_nova(tmp_path):
    caminho = tmp_path / "novo.db"
    _banco(caminho, []).dispose()
    con = sqlite3.connect(caminho)
    con.execute("UPDATE configuracao SET valor = ? WHERE chave = 'schema_version'", (str(VERSAO_ATUAL + 1),))
    con.commit()
    con.close()
    with pytest.raises(backup.BackupInvalido, match="mais nova"):
        backup.ler_backup(caminho.read_bytes())


def test_restaurar_troca_os_dados_e_guarda_os_antigos(tmp_path):
    origem = tmp_path / "celular_antigo.db"
    _banco(origem, ["Aluguel", "Internet", "Mercado"]).dispose()
    conteudo = backup.exportar_bytes(origem)

    atual = tmp_path / "save_wallet.db"
    engine = _banco(atual, ["Só no app novo"])
    s = sessionmaker(bind=engine)()
    assert s.query(Produto).count() == 1  # conexão aberta durante a restauração

    info, copia = backup.restaurar(conteudo, atual, engine, tmp_path / "backups")

    assert info.lancamentos == 3
    assert _titulos(atual) == ["Aluguel", "Internet", "Mercado"]
    assert _titulos(copia) == ["Só no app novo"]

    s.close()
    assert s.query(Produto).count() == 3  # a sessão do app segue funcionando
    engine.dispose()


def test_restaurar_arquivo_invalido_nao_mexe_no_banco(tmp_path):
    atual = tmp_path / "save_wallet.db"
    engine = _banco(atual, ["Fica"])
    with pytest.raises(backup.BackupInvalido):
        backup.restaurar(b"lixo", atual, engine, tmp_path / "backups")
    assert _titulos(atual) == ["Fica"]
    assert not (tmp_path / "backups").exists()
    engine.dispose()
