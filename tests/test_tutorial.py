"""Tutorial de primeiro acesso: marca de "já visto" e rota inicial."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.database import init_db
from core.models import Configuracao
from core.tutorial import (
    CHAVE_TUTORIAL,
    PASSOS,
    marcar_tutorial_visto,
    rota_inicial,
    tutorial_ja_visto,
)


@pytest.fixture
def session(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    init_db(engine, tmp_path / "t.db")
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def test_banco_novo_abre_no_tutorial(session):
    assert not tutorial_ja_visto(session)
    assert rota_inicial(session) == "/tutorial"


def test_depois_de_visto_abre_na_inicial(session):
    marcar_tutorial_visto(session)
    assert tutorial_ja_visto(session)
    assert rota_inicial(session) == "/"
    assert session.get(Configuracao, CHAVE_TUTORIAL).valor == "1"


def test_marcar_duas_vezes_nao_duplica(session):
    marcar_tutorial_visto(session)
    marcar_tutorial_visto(session)
    assert session.query(Configuracao).filter_by(chave=CHAVE_TUTORIAL).count() == 1


def test_pode_desmarcar_para_ver_de_novo(session):
    marcar_tutorial_visto(session)
    marcar_tutorial_visto(session, visto=False)
    assert rota_inicial(session) == "/tutorial"


def test_passos_cobrem_as_areas_principais():
    titulos = " ".join(t for _, t, _ in PASSOS).lower()
    assert len(PASSOS) == 5
    for area in ("saldo", "calendário", "cartões", "metas", "backup"):
        assert area in titulos


def test_icones_existem_no_flet():
    import flet as ft

    for nome, _, _ in PASSOS:
        assert hasattr(ft.Icons, nome), nome
