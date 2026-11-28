from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


# Tipos de transação (ficam aqui para o módulo financeiro não depender do banco)
TIPO_DESPESA = "Despesa"
TIPO_RECEITA = "Receita"


def formatar_moeda(valor) -> str:
    """
    Formata um número como moeda brasileira.

    1234.5  -> R$ 1.234,50
    -89.9   -> -R$ 89,90
    None    -> R$ 0,00
    """
    valor = valor or 0
    sinal = "-" if valor < 0 else ""
    texto = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {texto}"


def converter_valor(texto: str) -> float:
    """
    Converte o texto digitado em número.
    Aceita "35", "35,50", "35.50" e "1.234,56". Levanta ValueError se for inválido.
    """
    texto = (texto or "").strip().replace("R$", "").replace(" ", "")

    if "," in texto:
        # Formato brasileiro: ponto separa milhar, vírgula separa decimal.
        texto = texto.replace(".", "").replace(",", ".")

    try:
        valor = Decimal(texto)
    except InvalidOperation:
        raise ValueError(f"Valor inválido: {texto!r}")

    # Recusa "nan", "inf" e semelhantes, que o Decimal aceita.
    if not valor.is_finite():
        raise ValueError(f"Valor inválido: {texto!r}")

    # Arredonda em centavos antes de guardar (evita 35.099999999 no banco).
    return float(valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


CATEGORIAS_DESPESA = ["Alimentação", "Transporte", "Casa", "Saúde", "Educação", "Lazer"]
CATEGORIAS_RECEITA = ["Salário", "Renda extra"]

# Cores usadas em TODAS as telas (home, gráficos...), para ficarem iguais.
SUBCATEGORIAS = ["Essencial", "Não Essencial", "Investimentos"]

CORES_SUBCATEGORIAS = {
    "Essencial": "#EF4444",
    "Não Essencial": "#F97316",
    "Investimentos": "#22C55E",
}

CORES_CATEGORIAS = {
    "Alimentação": "#F97316",
    "Transporte": "#06B6D4",
    "Casa": "#EF4444",
    "Saúde": "#22C55E",
    "Educação": "#8B5CF6",
    "Lazer": "#EC4899",
}

COR_CATEGORIA_PADRAO = "#64748B"
