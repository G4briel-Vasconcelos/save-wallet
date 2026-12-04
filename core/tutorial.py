"""
Tutorial de primeiro acesso: os passos e a marca de "já visto".

A marca fica na tabela `configuracao` (chave/valor que já existe), na chave
"tutorial_visto". Não há migração: se o tutorial for removido do app, essa
linha simplesmente fica sem uso e nada quebra.

Puro (sem Flet), fácil de testar.
"""

CHAVE_TUTORIAL = "tutorial_visto"

# Cada passo: (ícone do Flet como texto, título, explicação).
# O ícone vai como nome para este módulo não depender do Flet.
PASSOS = [
    (
        "ACCOUNT_BALANCE_WALLET",
        "Seu saldo e seus lançamentos",
        "Na tela inicial você vê quanto tem em conta e o que precisa de atenção. "
        "Use \"Adicionar\", na barra de baixo, para lançar despesas e receitas, "
        "parceladas ou fixas.",
    ),
    (
        "CALENDAR_MONTH",
        "Calendário",
        "Veja em que dia vence cada conta e quando cada receita entra. "
        "Toque em um dia para ver os lançamentos dele e marcar como pago.",
    ),
    (
        "CREDIT_CARD",
        "Cartões de crédito",
        "Cadastre seus cartões com o dia de fechamento e de vencimento. "
        "As compras vão direto para a fatura certa, e a fatura aparece "
        "como uma conta só.",
    ),
    (
        "SAVINGS",
        "Planejamento e metas",
        "Divida sua renda entre essenciais, desejos e o que guardar, veja os "
        "compromissos dos próximos meses e acompanhe sua reserva e seus objetivos.",
    ),
    (
        "SETTINGS_BACKUP_RESTORE",
        "Backup dos dados",
        "Seus dados ficam só no aparelho. No ícone de backup, no alto da tela "
        "inicial, exporte uma cópia e restaure quando trocar de celular.",
    ),
]


def tutorial_ja_visto(session) -> bool:
    from core.models import Configuracao

    registro = session.get(Configuracao, CHAVE_TUTORIAL)
    return registro is not None and registro.valor == "1"


def marcar_tutorial_visto(session, visto: bool = True) -> None:
    """Grava a marca. Faz commit; em erro, rollback e relança."""
    from core.models import Configuracao

    valor = "1" if visto else "0"
    registro = session.get(Configuracao, CHAVE_TUTORIAL)
    if registro is None:
        session.add(Configuracao(chave=CHAVE_TUTORIAL, valor=valor))
    else:
        registro.valor = valor
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise


def rota_inicial(session) -> str:
    """Primeira tela ao abrir o app: o tutorial na primeira vez, depois a inicial."""
    return "/" if tutorial_ja_visto(session) else "/tutorial"
