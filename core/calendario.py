"""
Auxiliares de datas para a tela de Calendário.

Tudo aqui é puro (só biblioteca padrão), então pode ser testado sem Flet
e sem banco de dados.
"""

import calendar
from datetime import date

from core.mes import NOMES_MESES as _NOMES_MESES
from core.mes import mes_anterior, mes_seguinte  # noqa: F401 (reexportados)

# Limites de navegação, para o usuário não "se perder" em anos absurdos.
ANO_MINIMO = 2000
ANO_MAXIMO = 2100

# Nomes dos meses vêm de core/mes.py (fonte única); aqui ficam indexados de 1 a 12.
NOMES_MESES = {numero: nome for numero, nome in enumerate(_NOMES_MESES, start=1)}

# A semana começa na segunda-feira (date.weekday(): segunda = 0).
NOMES_DIAS_ABREVIADOS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
NOMES_DIAS = [
    "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
    "Sexta-feira", "Sábado", "Domingo",
]


def semanas_do_mes(ano: int, mes: int):
    """
    Grade do mês, de segunda a domingo.

    Cada semana é uma lista de 7 posições: a data do dia, ou None para os
    dias que pertencem ao mês anterior/seguinte (ficam vazios na tela).
    Funciona para meses de 28, 29, 30 e 31 dias.
    """
    semanas = calendar.Calendar(firstweekday=0).monthdayscalendar(ano, mes)

    return [
        [date(ano, mes, dia) if dia else None for dia in semana]
        for semana in semanas
    ]


# Nome antigo mantido para as telas e testes que já o usam.
proximo_mes = mes_seguinte


def ano_valido(ano: int) -> bool:
    return ANO_MINIMO <= ano <= ANO_MAXIMO


def ajustar_dia(ano: int, mes: int, dia_desejado: int) -> date:
    """
    Mantém o mesmo número de dia ao trocar de mês, respeitando o tamanho
    do mês: 31 de janeiro vira 28 (ou 29) de fevereiro.
    """
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, min(dia_desejado, ultimo_dia))


def nome_do_dia(data: date) -> str:
    """Ex.: 'Domingo, 29/11/2026'."""
    return f"{NOMES_DIAS[data.weekday()]}, {data.strftime('%d/%m/%Y')}"
