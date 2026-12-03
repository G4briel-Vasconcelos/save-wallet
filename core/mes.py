"""
Helpers de navegação por mês (puros, só biblioteca padrão).

Um mês é sempre o par (ano, mes), com mes de 1 a 12.
"""

import calendar
from datetime import date

NOMES_MESES = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)


def mes_atual(hoje: date = None):
    hoje = hoje or date.today()
    return hoje.year, hoje.month


def mes_anterior(ano: int, mes: int):
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)


def mes_seguinte(ano: int, mes: int):
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def rotulo_mes(ano: int, mes: int) -> str:
    """(2026, 11) -> 'Novembro 2026'."""
    return f"{NOMES_MESES[mes - 1]} {ano}"


def adicionar_meses(data: date, meses: int) -> date:
    """Soma meses a uma data respeitando o fim do mês (31/jan + 1 mês = 28/fev)."""
    indice = data.month - 1 + meses
    ano = data.year + indice // 12
    mes = indice % 12 + 1
    dia = min(data.day, calendar.monthrange(ano, mes)[1])
    return date(ano, mes, dia)
