import os
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from core import armazenamento_web  # versão web

# Pasta do código (raiz do projeto).
BASE_DIR = Path(__file__).resolve().parent.parent


def roda_no_celular(ambiente=None, modulo_sys=sys) -> bool:
    """True quando o app está rodando instalado no Android ou no iOS."""
    ambiente = os.environ if ambiente is None else ambiente
    return (
        modulo_sys.platform in ("android", "ios")
        or hasattr(modulo_sys, "getandroidapilevel")
        or ("ANDROID_DATA" in ambiente and "ANDROID_ROOT" in ambiente)
    )


def pasta_de_dados(ambiente=None, modulo_sys=sys) -> Path:
    """
    Onde ficam o banco, os backups e o log.

      - SAVE_WALLET_DADOS definida: usa essa pasta (útil para testes e para
        apontar o app para outro lugar sem mexer no código);
      - no celular (APK): FLET_APP_STORAGE_DATA, a pasta privada e permanente
        do app (o código do APK é só leitura e é trocado a cada atualização);
      - no navegador (versão web / iPhone): uma pasta que core/armazenamento_web
        liga ao IndexedDB do navegador, senão os dados sumiriam ao fechar;
      - no PC: a raiz do projeto, como sempre foi. Isso vale também para o
        `flet run`, que define FLET_APP_STORAGE_DATA como .flet/storage/data:
        lá ela é ignorada, para o banco atual continuar sendo usado.
    """
    ambiente = os.environ if ambiente is None else ambiente

    escolhida = ambiente.get("SAVE_WALLET_DADOS")
    if not escolhida and armazenamento_web.no_navegador(modulo_sys):  # versão web
        escolhida = armazenamento_web.PASTA_NO_NAVEGADOR
    if not escolhida and roda_no_celular(ambiente, modulo_sys):
        escolhida = ambiente.get("FLET_APP_STORAGE_DATA")

    if not escolhida:
        return BASE_DIR

    pasta = Path(escolhida)
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


DATA_DIR = pasta_de_dados()
armazenamento_web.montar(DATA_DIR)  # versão web: só faz algo no navegador
DB_PATH = DATA_DIR / "save_wallet.db"
BACKUP_DIR = DATA_DIR / "backups"
LOG_PATH = DATA_DIR / "save_wallet.log"

engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}")
armazenamento_web.salvar_ao_gravar(engine)  # versão web: só faz algo no navegador
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def init_db(engine_=None, caminho=None):
    """Cria as tabelas que ainda não existem e aplica as migrações pendentes."""
    # Importar aqui registra os modelos no Base (evita import circular).
    from core import models  # noqa: F401
    from core.migracoes import migrar

    engine_ = engine_ or engine
    Base.metadata.create_all(engine_)
    migrar(engine_, caminho if caminho is not None else DB_PATH)


def criar_sessao():
    return SessionLocal()
