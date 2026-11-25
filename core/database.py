from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# O banco fica sempre na raiz do projeto, não importa de onde o app for executado.
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "test_wallet.db"

engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}")
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def init_db():
    """Cria as tabelas que ainda não existem."""
    # Importar aqui registra os modelos no Base (evita import circular).
    from core import models  # noqa: F401

    Base.metadata.create_all(engine)


def criar_sessao():
    return SessionLocal()
