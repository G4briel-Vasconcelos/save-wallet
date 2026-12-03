"""Formatação de números para a tela (pura, só biblioteca padrão)."""


def formatar_percentual(percentual: float) -> str:
    """
    Percentual legível mesmo para fatias minúsculas:

        45.2 -> '45%' | 3.46 -> '3,5%' | 0.04 -> '<0,1%' | 0 -> '0%'
    """
    if percentual <= 0:
        return "0%"

    if percentual < 0.1:
        return "<0,1%"

    arredondado = round(percentual, 1)

    if arredondado < 10:
        return f"{arredondado:.1f}%".replace(".", ",")

    return f"{percentual:.0f}%"
