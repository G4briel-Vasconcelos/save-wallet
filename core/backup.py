"""
Exportar e restaurar os dados do app (o arquivo SQLite inteiro).

  exportar_bytes(caminho)   -> cópia consistente do banco, pronta para salvar
  ler_backup(conteudo)      -> confere se o arquivo é um backup do Save Wallet
  restaurar(conteudo, ...)  -> guarda o banco atual em backups/ e troca os dados

Usa a API de backup do próprio SQLite, que copia página por página com o
banco aberto (não precisa fechar o app nem apagar arquivo).
"""

import os
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.migracoes import CHAVE_VERSAO, VERSAO_ATUAL, fazer_backup

CABECALHO_SQLITE = b"SQLite format 3\x00"
TABELAS_OBRIGATORIAS = {"Produto", "configuracao"}


class BackupInvalido(ValueError):
    """O arquivo escolhido não é um backup do Save Wallet que dê para usar."""


@dataclass(frozen=True)
class InfoBackup:
    versao: int
    lancamentos: int


def nome_do_arquivo(agora: datetime = None) -> str:
    agora = agora or datetime.now()
    return f"save_wallet-{agora:%Y-%m-%d-%H%M}.db"


def _copiar_sqlite(origem: Path, destino: Path) -> None:
    src = sqlite3.connect(str(origem))
    try:
        dst = sqlite3.connect(str(destino))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def _arquivo_temporario() -> Path:
    descritor, nome = tempfile.mkstemp(suffix=".db")
    os.close(descritor)
    return Path(nome)


def exportar_bytes(caminho_banco: Path) -> bytes:
    """Conteúdo do banco como está agora (inclui o que ainda estiver no -wal)."""
    caminho_banco = Path(caminho_banco)
    if not caminho_banco.exists():
        raise FileNotFoundError(caminho_banco)

    temporario = _arquivo_temporario()
    try:
        _copiar_sqlite(caminho_banco, temporario)
        return temporario.read_bytes()
    finally:
        temporario.unlink(missing_ok=True)


def _info_do_arquivo(caminho: Path) -> InfoBackup:
    try:
        con = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as erro:
        raise BackupInvalido("Não foi possível abrir o arquivo.") from erro

    try:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise BackupInvalido("O arquivo está corrompido.")

        tabelas = {n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not TABELAS_OBRIGATORIAS <= tabelas:
            raise BackupInvalido("Este arquivo não é um backup do Save Wallet.")

        linha = con.execute(
            "SELECT valor FROM configuracao WHERE chave = ?", (CHAVE_VERSAO,)
        ).fetchone()
        versao = int(linha[0]) if linha and linha[0] else 1
        lancamentos = con.execute('SELECT COUNT(*) FROM "Produto"').fetchone()[0]
    except sqlite3.Error as erro:
        raise BackupInvalido("Não foi possível ler o arquivo.") from erro
    finally:
        con.close()

    if versao > VERSAO_ATUAL:
        raise BackupInvalido(
            "Este backup foi feito por uma versão mais nova do app. Atualize o app antes de restaurar."
        )
    return InfoBackup(versao=versao, lancamentos=lancamentos)


def ler_backup(conteudo: bytes) -> InfoBackup:
    """Confere o arquivo sem mexer no banco do app. Lança BackupInvalido se não servir."""
    if not conteudo or not conteudo.startswith(CABECALHO_SQLITE):
        raise BackupInvalido("Este arquivo não é um backup do Save Wallet.")

    temporario = _arquivo_temporario()
    try:
        temporario.write_bytes(conteudo)
        return _info_do_arquivo(temporario)
    finally:
        temporario.unlink(missing_ok=True)


def restaurar(conteudo: bytes, caminho_banco: Path, engine=None, pasta_backups: Path = None):
    """
    Troca os dados do app pelos do backup.

    Antes, copia o banco atual para backups/ (dá para voltar atrás).
    Depois roda as migrações, caso o backup seja de uma versão mais antiga.
    Devolve (InfoBackup, caminho da cópia de segurança ou None).
    """
    from core.database import init_db

    info = ler_backup(conteudo)
    caminho_banco = Path(caminho_banco)

    copia = None
    if caminho_banco.exists():
        copia = fazer_backup(caminho_banco, pasta_backups)

    if engine is not None:
        engine.dispose()  # fecha as conexões abertas antes de trocar os dados

    temporario = _arquivo_temporario()
    try:
        temporario.write_bytes(conteudo)
        _copiar_sqlite(temporario, caminho_banco)
    finally:
        temporario.unlink(missing_ok=True)

    if engine is not None:
        init_db(engine, caminho_banco)

    return info, copia
