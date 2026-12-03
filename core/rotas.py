"""
Rotas que carregam a "origem" da navegação, para os botões de voltar
levarem o usuário de volta à tela de onde ele veio.

    /detalhes/12              -> volta para /gastos
    /detalhes/12/calendario   -> volta para /calendario
    /editar/12/calendario     -> volta para /detalhes/12/calendario

Puro (só biblioteca padrão), fácil de testar.
"""

ORIGENS = {"calendario": "/calendario"}
ROTA_PADRAO_DE_VOLTA = "/gastos"


def sufixo_origem(origem) -> str:
    """'calendario' -> '/calendario' (para montar rotas); desconhecida -> ''."""
    return f"/{origem}" if origem in ORIGENS else ""


def destino_de_volta(origem) -> str:
    return ORIGENS.get(origem, ROTA_PADRAO_DE_VOLTA)


def interpretar_rota_de_registro(rota: str, prefixo: str):
    """
    '/detalhes/12/calendario' com prefixo '/detalhes' -> (12, 'calendario').
    Rota inválida -> (None, None).
    """
    if not rota.startswith(prefixo + "/"):
        return None, None

    partes = rota[len(prefixo) + 1:].split("/")

    try:
        registro_id = int(partes[0])
    except ValueError:
        return None, None

    origem = partes[1] if len(partes) > 1 and partes[1] in ORIGENS else None
    return registro_id, origem


def origem_da_rota(rota: str):
    """Última parte da rota, se for uma origem conhecida."""
    ultima = rota.rstrip("/").rsplit("/", 1)[-1]
    return ultima if ultima in ORIGENS else None


def rota_de_volta(rota: str) -> str:
    """
    Para onde o "voltar" do sistema (seta do Android, Esc) leva a partir de `rota`:

        /editar/12/calendario   -> /detalhes/12/calendario
        /detalhes/12            -> /gastos
        /detalhes/12/calendario -> /calendario
        qualquer outra          -> /
    """
    registro_id, origem = interpretar_rota_de_registro(rota, "/editar")
    if registro_id is not None:
        return f"/detalhes/{registro_id}{sufixo_origem(origem)}"

    registro_id, origem = interpretar_rota_de_registro(rota, "/detalhes")
    if registro_id is not None:
        return destino_de_volta(origem)

    if rota.startswith("/fatura/"):
        return "/cartoes"

    return "/"
