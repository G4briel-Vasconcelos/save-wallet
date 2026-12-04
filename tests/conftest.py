from datetime import date

import pytest

from core import models


@pytest.fixture
def congelar_hoje(monkeypatch):
    """
    Faz o "hoje" automático do banco (data_pagamento ao marcar como pago)
    ser um dia fixo, para os testes não dependerem da data em que rodam.
    """

    def congelar(dia: date):
        class DiaFixo(date):
            @classmethod
            def today(cls):
                return dia

        monkeypatch.setattr(models, "date", DiaFixo)

    return congelar
