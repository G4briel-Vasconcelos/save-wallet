"""Modo escuro: escolha do tema salva na configuração."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.aparencia import (
    CHAVE_TEMA,
    OPCOES_TEMA,
    TEMA_CLARO,
    TEMA_ESCURO,
    TEMA_SISTEMA,
    ler_tema,
    salvar_tema,
)
from core.database import init_db
from core.models import Configuracao


@pytest.fixture
def session(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 't.db').as_posix()}")
    init_db(engine, tmp_path / "t.db")
    s = sessionmaker(bind=engine)()
    yield s
    s.close()


def test_banco_novo_abre_no_claro(session):
    assert ler_tema(session) == TEMA_CLARO


@pytest.mark.parametrize("tema", [TEMA_ESCURO, TEMA_SISTEMA, TEMA_CLARO])
def test_salva_e_le_o_tema(session, tema):
    salvar_tema(session, tema)
    assert ler_tema(session) == tema


def test_trocar_varias_vezes_nao_duplica(session):
    salvar_tema(session, TEMA_ESCURO)
    salvar_tema(session, TEMA_SISTEMA)
    assert session.query(Configuracao).filter_by(chave=CHAVE_TEMA).count() == 1
    assert ler_tema(session) == TEMA_SISTEMA


def test_valor_estranho_no_banco_volta_para_o_claro(session):
    session.add(Configuracao(chave=CHAVE_TEMA, valor="roxo"))
    session.commit()
    assert ler_tema(session) == TEMA_CLARO


def test_nao_salva_tema_desconhecido(session):
    with pytest.raises(ValueError):
        salvar_tema(session, "roxo")
    assert ler_tema(session) == TEMA_CLARO


def test_tres_opcoes_no_menu():
    assert [chave for chave, _ in OPCOES_TEMA] == [TEMA_CLARO, TEMA_ESCURO, TEMA_SISTEMA]


def test_tema_do_flet_para_cada_opcao():
    import flet as ft

    from views.tema import modo_do_flet

    assert modo_do_flet(TEMA_CLARO) == ft.ThemeMode.LIGHT
    assert modo_do_flet(TEMA_ESCURO) == ft.ThemeMode.DARK
    assert modo_do_flet(TEMA_SISTEMA) == ft.ThemeMode.SYSTEM
    assert modo_do_flet("qualquer") == ft.ThemeMode.LIGHT
