"""
Auxiliares de datas para a tela de Calendário.

Tudo aqui é puro (só biblioteca padrão), então pode ser testado sem Flet
e sem banco de dados.
"""

import calendar
from datetime import date

# Limites de navegação, para o usuário não "se perder" em anos absurdos.
ANO_MINIMO = 2000
ANO_MAXIMO = 2100

NOMES_MESES = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
    5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
    9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro",
}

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


def mes_anterior(ano: int, mes: int):
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)


def proximo_mes(ano: int, mes: int):
    return (ano + 1, 1) if mes == 12 else (ano, mes + 1)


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
