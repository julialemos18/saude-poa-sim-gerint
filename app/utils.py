"""Funções compartilhadas do painel: conexão, execução das consultas e gráficos.

As consultas ficam em sql/02_consultas_basicas.sql e sql/05_consultas_gestao.sql
(cada uma com um '-- name: nome'). Aqui lemos esses arquivos e executamos pelo nome.
Os valores digitados pelo usuário vão como PARÂMETROS (:nome), nunca
concatenados no texto SQL (isso evita injeção SQL).
"""
import re
import sys
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import text

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "etl"))  # para reaproveitar etl/db.py
from db import get_engine  # noqa: E402  # type: ignore

ARQUIVOS_SQL = [
    RAIZ / "sql" / "02_consultas_basicas.sql",
    RAIZ / "sql" / "05_consultas_gestao.sql",
]


@st.cache_resource
def engine():
    return get_engine()


@st.cache_data
def carregar_consultas():
    """Lê os arquivos .sql e devolve {nome: texto_sql}."""
    consultas = {}
    for arquivo in ARQUIVOS_SQL:
        conteudo = arquivo.read_text(encoding="utf-8")
        for bloco in re.split(r"^-- name:\s*", conteudo, flags=re.MULTILINE)[1:]:
            nome, _, corpo = bloco.partition("\n")
            # tira os comentários (um ":" dentro de comentário confundiria os parâmetros)
            linhas = [l for l in corpo.splitlines()
                      if not l.strip().startswith("--")]
            consultas[nome.strip()] = "\n".join(linhas).strip().rstrip(";")
    return consultas


@st.cache_data(ttl=600, show_spinner=False)
def consultar(nome, **parametros):
    """Executa a consulta 'nome' e devolve um DataFrame."""
    sql = carregar_consultas()[nome]
    with engine().connect() as conn:
        df = pd.read_sql(text(sql), conn, params=parametros)
    for coluna in df.columns:  # o banco devolve numeric como Decimal
        if df[coluna].map(lambda v: isinstance(v, Decimal)).any():
            df[coluna] = df[coluna].astype(float)
    return df


def csv_para_download(df):
    """CSV com acentos corretos ao abrir no Excel."""
    return df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")


def fmt(n):
    """Número inteiro com ponto de milhar (padrão brasileiro)."""
    return f"{int(n):,}".replace(",", ".")


def mostrar(fig, k, df=None, nome_csv=None):
    """Mostra o gráfico e, opcionalmente, a tabela (recolhida) com botão de download."""
    fig.update_layout(margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, width="stretch", key=f"{k}_grafico")
    if df is not None:
        with st.expander("Ver tabela"):
            st.dataframe(df, width="stretch", hide_index=True)
            if nome_csv:
                st.download_button("Baixar CSV", csv_para_download(df),
                                   file_name=nome_csv, mime="text/csv",
                                   key=f"{k}_csv")
