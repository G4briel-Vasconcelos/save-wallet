from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# O banco fica sempre na raiz do projeto, não importa de onde o app for executado.
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "save_wallet.db"

engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}")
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
