"""Carga das tabelas de tradução do CID-10 (capítulos, blocos e categorias).

Uso (na raiz do projeto, com o banco ligado):
    python etl/05_carga_cid.py

Lê os arquivos oficiais do DATASUS em data/cid10/ (sem alteração) e preenche
dom_cid_capitulo, dom_cid_bloco e dom_cid_grupo. Pode ser rodado várias vezes.
No fim, avisa quais códigos usados nas bases NÃO existem na lista oficial.
"""
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import text

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "data" / "cid10"


def ler(nome):
    """Lê um CSV do DATASUS (separador ';', ISO-8859-1)."""
    df = pd.read_csv(PASTA / nome, sep=";", encoding="latin-1", dtype=str,
                     keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    return df.loc[:, [c for c in df.columns if c and not c.startswith("Unnamed")]]


def chave(codigo):
    """'I21' -> número comparável (letra e dígitos), para testar intervalos."""
    return ord(codigo[0]) * 100 + int(codigo[1:3])


def montar_tabelas():
    # Capítulos: "Capítulo IX - Doenças do aparelho circulatório" -> numeral + nome
    cap = ler("CID-10-CAPITULOS.CSV")
    partes = cap["DESCRICAO"].str.extract(r"^Cap[íi]tulo\s+([IVXL]+)\s*-\s*(.*)$")
    capitulos = pd.DataFrame({
        "valor": cap["NUMCAP"].astype(int),
        "numeral": partes[0],
        "cat_inicio": cap["CATINIC"].str.strip(),
        "cat_fim": cap["CATFIM"].str.strip(),
        "descricao": partes[1].str.strip(),
    })

    def capitulo_de(codigo):
        k = chave(codigo)
        for _, c in capitulos.iterrows():
            if chave(c["cat_inicio"]) <= k <= chave(c["cat_fim"]):
                return int(c["valor"])
        return None

    # Blocos: intervalos de categorias (ex.: A00-A09)
    blo = ler("CID-10-GRUPOS.CSV")
    blocos = pd.DataFrame({
        "cat_inicio": blo["CATINIC"].str.strip(),
        "cat_fim": blo["CATFIM"].str.strip(),
        "descricao": blo["DESCRICAO"].str.strip(),
    }).drop_duplicates(["cat_inicio", "cat_fim"])
    blocos["capitulo"] = blocos["cat_inicio"].map(capitulo_de).astype("Int64")

    def bloco_de(codigo):
        """Bloco mais estreito que contém a categoria."""
        k = chave(codigo)
        melhor = None
        for _, b in blocos.iterrows():
            ini, fim = chave(b["cat_inicio"]), chave(b["cat_fim"])
            if ini <= k <= fim and (melhor is None or fim - ini < melhor[0]):
                melhor = (fim - ini, b["cat_inicio"], b["cat_fim"])
        return (melhor[1], melhor[2]) if melhor else (None, None)

    # Categorias (3 caracteres): é o valor guardado em grupo_cid
    cat = ler("CID-10-CATEGORIAS.CSV")
    grupos = pd.DataFrame({
        "valor": cat["CAT"].str.strip(),
        "descricao": cat["DESCRICAO"].str.strip(),
    })
    grupos = grupos[grupos["valor"].str.match(r"^[A-Z][0-9]{2}$")].drop_duplicates("valor")
    grupos["capitulo"] = grupos["valor"].map(capitulo_de).astype("Int64")
    pares = grupos["valor"].map(bloco_de)
    grupos["bloco_inicio"] = pares.map(lambda p: p[0])
    grupos["bloco_fim"] = pares.map(lambda p: p[1])
    return capitulos, blocos, grupos


def main(engine=None):
    if engine is None:
        from db import get_engine
        engine = get_engine()
    capitulos, blocos, grupos = montar_tabelas()

    # 1) cria as tabelas (se ainda não existirem) a partir do arquivo SQL
    ddl = (RAIZ / "sql" / "03_dom_cid.sql").read_text(encoding="utf-8")
    bruta = engine.raw_connection()
    try:
        bruta.cursor().execute(ddl)
        bruta.commit()
    finally:
        bruta.close()

    # 2) recarrega o conteúdo numa transação só
    def gravar(df, tabela, conn):
        df.astype(object).where(df.notna(), None).to_sql(
            tabela, conn, if_exists="append", index=False, method="multi")

    with engine.begin() as conn:
        conn.execute(text("TRUNCATE dom_cid_grupo, dom_cid_bloco, dom_cid_capitulo"))
        gravar(capitulos, "dom_cid_capitulo", conn)
        gravar(blocos, "dom_cid_bloco", conn)
        gravar(grupos, "dom_cid_grupo", conn)

    with engine.connect() as conn:
        for t in ["dom_cid_capitulo", "dom_cid_bloco", "dom_cid_grupo"]:
            print(f"{t}: {conn.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar()} linhas")
        # Conferência: códigos usados nas bases que não existem na lista oficial
        for tabela in ["solicitacao_internacao", "obito"]:
            try:
                falt = conn.execute(text(
                    f"SELECT t.grupo_cid, COUNT(*) AS n FROM {tabela} t "
                    "LEFT JOIN dom_cid_grupo d ON d.valor = t.grupo_cid "
                    "WHERE t.grupo_cid IS NOT NULL AND d.valor IS NULL "
                    "GROUP BY t.grupo_cid ORDER BY n DESC")).fetchall()
            except Exception:
                print(f"{tabela}: ainda não existe (rode 03_transformacao.py antes).")
                continue
            total = sum(n for _, n in falt)
            print(f"{tabela}: {len(falt)} códigos sem tradução ({total} linhas)"
                  + (": " + ", ".join(f"{c} ({n})" for c, n in falt[:15]) if falt else ""))
    print("OK. Agora rode: python etl/aplicar_sql.py sql/04_visoes.sql")


if __name__ == "__main__":
    main()
