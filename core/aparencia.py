"""
Aparência do app: claro, escuro ou seguir o sistema.

A escolha fica na tabela `configuracao` (chave/valor que já existe), na chave
"tema". Não há migração: sem a linha, o app abre no claro, como sempre abriu.

Puro (sem Flet), fácil de testar. Quem traduz para o Flet é views/tema.py.
"""

CHAVE_TEMA = "tema"

TEMA_CLARO = "claro"
TEMA_ESCURO = "escuro"
TEMA_SISTEMA = "sistema"

# Ordem em que aparecem no menu, com o texto mostrado.
OPCOES_TEMA = [
    (TEMA_CLARO, "Claro"),
    (TEMA_ESCURO, "Escuro"),
    (TEMA_SISTEMA, "Seguir o sistema"),
]

TEMA_PADRAO = TEMA_CLARO


def ler_tema(session) -> str:
    """Tema salvo, ou o padrão se não houver (ou se o valor for desconhecido)."""
    from core.models import Configuracao

    registro = session.get(Configuracao, CHAVE_TEMA)
    valor = registro.valor if registro is not None else None
    return valor if valor in dict(OPCOES_TEMA) else TEMA_PADRAO


def salvar_tema(session, tema: str) -> None:
    """Grava a escolha. Faz commit; em erro, rollback e relança."""
    from core.models import Configuracao

    if tema not in dict(OPCOES_TEMA):
        raise ValueError(f"Tema desconhecido: {tema!r}")

    registro = session.get(Configuracao, CHAVE_TEMA)
    if registro is None:
        session.add(Configuracao(chave=CHAVE_TEMA, valor=tema))
    else:
        registro.valor = tema
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
