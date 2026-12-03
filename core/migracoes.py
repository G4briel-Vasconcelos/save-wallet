"""
Migrações do banco SQLite, versionadas na tabela `configuracao`
(chave "schema_version").

Rodam sozinhas ao abrir o app (core/database.py -> init_db). Antes de mudar
um banco existente, é feita uma cópia em `backups/`.

Versões:
  1 -> esquema original (preco em Float, sem séries, sem data de pagamento)
  2 -> valor em centavos (inteiro), séries de parcelas/fixos,
       data de pagamento e receita confirmada (pago = recebida)
  3 -> cartão de crédito: tabela `cartao` (criada pelo create_all) e,
       em Produto, cartao_id + data_compra
  4 -> metas: tabela `meta` (criada pelo create_all) e Produto.meta_id
"""

import logging
import re
import shutil
import uuid
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import inspect, text

log = logging.getLogger(__name__)

VERSAO_ATUAL = 4
CHAVE_VERSAO = "schema_version"

# Colunas que a versão 2 acrescenta na tabela Produto.
COLUNAS_V2 = {
    "valor_centavos": "INTEGER",
    "data_pagamento": "DATE",
    "serie_id": "VARCHAR",
    "parcela_numero": "INTEGER",
    "parcela_total": "INTEGER",
    "recorrente": "BOOLEAN DEFAULT 0",
}

COLUNAS_V3 = {
    "cartao_id": "INTEGER REFERENCES cartao(id)",
    "data_compra": "DATE",
}

PADRAO_PARCELA = re.compile(r"^(?P<nome>.*) \((?P<n>\d+)/(?P<total>\d+)\)$")


def versao_do_banco(conexao) -> int:
    linha = conexao.execute(
        text("SELECT valor FROM configuracao WHERE chave = :c"), {"c": CHAVE_VERSAO}
    ).first()
    return int(linha[0]) if linha and linha[0] else 1


def _gravar_versao(conexao, versao: int) -> None:
    conexao.execute(
        text(
            "INSERT INTO configuracao (chave, valor) VALUES (:c, :v) "
            "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor"
        ),
        {"c": CHAVE_VERSAO, "v": str(versao)},
    )


def fazer_backup(caminho_banco: Path, pasta: Path = None) -> Path:
    """Copia o arquivo do banco para backups/save_wallet.backup-AAAAMMDD-HHMMSS.db."""
    caminho_banco = Path(caminho_banco)
    pasta = Path(pasta) if pasta else caminho_banco.parent / "backups"
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
    destino = pasta / f"{caminho_banco.stem}.backup-{carimbo}{caminho_banco.suffix}"
    shutil.copy2(caminho_banco, destino)
    return destino


def migrar(engine, caminho_banco: Path = None, hoje: date = None) -> int:
    """
    Leva o banco até VERSAO_ATUAL. Idempotente: rodar de novo não faz nada.
    Devolve a versão final.
    """
    hoje = hoje or date.today()

    with engine.connect() as conexao:
        versao = versao_do_banco(conexao)

    if versao >= VERSAO_ATUAL:
        return versao

    colunas = {c["name"] for c in inspect(engine).get_columns("Produto")}
    banco_novo = "preco" not in colunas  # criado já no esquema novo pelo create_all

    if not banco_novo and caminho_banco and Path(caminho_banco).exists():
        destino = fazer_backup(caminho_banco)
        log.info("backup do banco antes da migração: %s", destino)

    with engine.begin() as conexao:  # tudo ou nada
        if versao < 2:
            _migrar_para_v2(conexao, colunas, banco_novo, hoje)
            _gravar_versao(conexao, 2)
        if versao < 3:
            _migrar_para_v3(conexao, colunas)
            _gravar_versao(conexao, 3)
        if versao < 4:
            if "meta_id" not in colunas:
                conexao.execute(text('ALTER TABLE "Produto" ADD COLUMN meta_id INTEGER REFERENCES meta(id)'))
            conexao.execute(text('CREATE INDEX IF NOT EXISTS ix_Produto_meta_id ON "Produto" (meta_id)'))
            _gravar_versao(conexao, 4)

    log.info("banco migrado da versão %s para %s", versao, VERSAO_ATUAL)
    return VERSAO_ATUAL


def _migrar_para_v2(conexao, colunas, banco_novo, hoje):
    for nome, tipo in COLUNAS_V2.items():
        if nome not in colunas:
            conexao.execute(text(f'ALTER TABLE "Produto" ADD COLUMN {nome} {tipo}'))

    conexao.execute(text('CREATE INDEX IF NOT EXISTS ix_Produto_serie_id ON "Produto" (serie_id)'))

    if banco_novo:
        return

    # 1) Valor: Float em reais -> inteiro em centavos (com o sinal).
    conexao.execute(text(
        'UPDATE "Produto" SET valor_centavos = CAST(ROUND(preco * 100) AS INTEGER) '
        "WHERE preco IS NOT NULL AND valor_centavos IS NULL"
    ))

    # 2) pago nunca vazio.
    conexao.execute(text('UPDATE "Produto" SET pago = 0 WHERE pago IS NULL'))

    # 3) Receitas: antes contavam como recebidas só pela data. Mantém isso para
    #    o passado (data até hoje = recebida) e deixa as futuras a confirmar.
    conexao.execute(
        text(
            'UPDATE "Produto" SET pago = 1 '
            "WHERE tipo = 'Receita' AND data_vencimento IS NOT NULL AND data_vencimento <= :hoje"
        ),
        {"hoje": hoje.isoformat()},
    )

    # 4) Data de pagamento: o melhor palpite é o vencimento (ou hoje, se a conta
    #    foi paga adiantada e o vencimento ainda não chegou).
    conexao.execute(
        text(
            'UPDATE "Produto" SET data_pagamento = MIN(COALESCE(data_vencimento, :hoje), :hoje) '
            "WHERE pago = 1 AND data_pagamento IS NULL"
        ),
        {"hoje": hoje.isoformat()},
    )

    _ligar_series(conexao)


def _migrar_para_v3(conexao, colunas):
    for nome, tipo in COLUNAS_V3.items():
        if nome not in colunas:
            conexao.execute(text(f'ALTER TABLE "Produto" ADD COLUMN {nome} {tipo}'))
    conexao.execute(text('CREATE INDEX IF NOT EXISTS ix_Produto_cartao_id ON "Produto" (cartao_id)'))


def _ligar_series(conexao):
    """
    Reconstrói as séries a partir dos dados antigos:
      - parcelas: "Nome (i/N)" com o mesmo nome, N, tipo e categoria;
      - fixos: mesmo título, tipo, categoria e valor em 2 ou mais meses diferentes.
    """
    linhas = conexao.execute(text(
        'SELECT id, titulo, tipo, categoria, valor_centavos, data_vencimento '
        'FROM "Produto" WHERE serie_id IS NULL ORDER BY data_vencimento, id'
    )).all()

    parcelas, fixos = {}, {}

    for id_, titulo, tipo, categoria, centavos, venc in linhas:
        achou = PADRAO_PARCELA.match(titulo or "")
        if achou:
            chave = (achou["nome"], int(achou["total"]), tipo, categoria)
            parcelas.setdefault(chave, []).append((id_, int(achou["n"])))
        else:
            chave = (titulo, tipo, categoria, centavos)
            fixos.setdefault(chave, []).append((id_, venc))

    for (_nome, total, _t, _c), itens in parcelas.items():
        if len(itens) < 2:
            continue
        serie = uuid.uuid4().hex
        for id_, numero in itens:
            conexao.execute(
                text(
                    'UPDATE "Produto" SET serie_id = :s, parcela_numero = :n, '
                    "parcela_total = :t, recorrente = 0 WHERE id = :id"
                ),
                {"s": serie, "n": numero, "t": total, "id": id_},
            )

    for itens in fixos.values():
        meses = {str(venc)[:7] for _id, venc in itens if venc}
        if len(itens) < 2 or len(meses) != len(itens):
            continue  # repetido no mesmo mês: provavelmente não é um gasto fixo
        serie = uuid.uuid4().hex
        for id_, _venc in itens:
            conexao.execute(
                text('UPDATE "Produto" SET serie_id = :s, recorrente = 1 WHERE id = :id'),
                {"s": serie, "id": id_},
            )
