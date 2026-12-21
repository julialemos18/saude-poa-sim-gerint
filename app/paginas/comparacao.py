"""Subtópicos de comparação entre GERINT e SIM.

As comparações são DESCRITIVAS: o CID do GERINT é o motivo da solicitação e o
do SIM é a causa básica do óbito. Não há identificador em comum entre as bases
e nada aqui indica relação causal.
"""
import plotly.express as px
import streamlit as st

from utils import consultar, fmt, mostrar

AVISO = ("Comparação descritiva: o CID do GERINT é o motivo da solicitação e o do SIM "
         "é a causa básica do óbito. As bases não têm identificador em comum.")


def ranking_cid(k):
    st.caption(AVISO)
    limite = st.slider("Tamanho do ranking de cada base", 5, 30, 10, key=f"{k}_lim")
    s = consultar("c_sobreposicao_ranking", limite=limite).iloc[0]
    st.metric("Doenças entre as mais frequentes nas duas bases",
              f"{fmt(s['nos_dois_rankings'])} de {limite}")
    df = consultar("c_comparacao_cid", limite=limite)
    df["rotulo"] = df["grupo_cid"] + " " + df["doenca"].fillna("")
    longo = df.melt(id_vars=["rotulo", "destaque"], value_vars=["pct_gerint", "pct_sim"],
                    var_name="base", value_name="percentual")
    longo["base"] = longo["base"].map({"pct_gerint": "GERINT", "pct_sim": "SIM"})
    fig = px.bar(longo, x="percentual", y="rotulo", color="base", orientation="h",
                 barmode="group", hover_data=["destaque"],
                 labels={"percentual": "% dos registros da base"})
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(450, 34 * len(df)))
    mostrar(fig, k, df.drop(columns="rotulo"), "comparacao_cid.csv")


def por_capitulo(k):
    st.caption(AVISO + " Aqui a comparação é por capítulo (área da saúde) do CID-10.")
    df = consultar("c_comparacao_capitulo")
    df["rotulo"] = df["numeral"] + " " + df["area"]
    longo = df.melt(id_vars=["rotulo"], value_vars=["pct_gerint", "pct_sim"],
                    var_name="base", value_name="percentual")
    longo["base"] = longo["base"].map({"pct_gerint": "GERINT", "pct_sim": "SIM"})
    fig = px.bar(longo, x="percentual", y="rotulo", color="base", orientation="h",
                 barmode="group", labels={"percentual": "% dos registros da base"})
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(450, 34 * len(df)))
    mostrar(fig, k, df.drop(columns="rotulo"), "comparacao_capitulo.csv")
    st.caption("diferenca_pp = % no SIM − % no GERINT, em pontos percentuais.")


def qualidade(k):
    st.caption("Cobertura de cada campo e de cada medida, para saber o quanto confiar "
               "em cada análise.")
    df = consultar("q_qualidade_dados")
    fig = px.bar(df, x="percentual", y="indicador", color="base", orientation="h",
                 hover_data=["registros", "total", "leitura"],
                 labels={"percentual": "% dos registros"})
    fig.update_layout(yaxis=dict(title="", categoryorder="total ascending"),
                      height=max(400, 30 * len(df)))
    mostrar(fig, k, df, "qualidade_dados.csv")


def rastreamento(k):
    st.warning("**EXPERIMENTAL.** Os pares abaixo são artificiais (mesmo sexo, idade "
               "compatível e óbito sintético de 1 a 180 dias após a solicitação). "
               "Não provam que os registros sejam da mesma pessoa.")
    resumo = consultar("v_vinculo_resumo")
    cols = st.columns(len(resumo))
    for coluna, (_, linha) in zip(cols, resumo.iterrows()):
        coluna.metric(f"Vínculos {linha['tipo_vinculo'].lower()}s", fmt(linha["vinculos"]))
    if resumo["vinculos"].sum() == 0:
        st.info("O vínculo sintético ainda não foi gerado (etl/04_vinculo_sintetico.py).")
        return
    janela = consultar("e_vinculo_janela_30_dias")
    fig = px.bar(janela, x="grupo", y="pct_em_ate_30_dias", text="vinculos",
                 title="Óbito sintético em até 30 dias, por grupo de espera",
                 labels={"pct_em_ate_30_dias": "% em até 30 dias", "grupo": ""})
    fig.update_traces(texttemplate="n = %{text}", textposition="outside")
    mostrar(fig, k, janela, "vinculo_janela_30_dias.csv")
    st.caption("Por construção, não deve haver associação: a data do óbito é sorteada.")
    cid = consultar("e_vinculo_comparacao_cid").iloc[0]
    c1, c2 = st.columns(2)
    c1.metric("Pares com a mesma categoria CID", f"{cid['pct_mesma_categoria']}%")
    c2.metric("Pares com o mesmo capítulo CID", f"{cid['pct_mesmo_capitulo']}%")
    with st.expander("Amostra de pares vinculados"):
        st.dataframe(consultar("e_vinculo_amostra", limite=50),
                     width="stretch", hide_index=True)


TOPICOS = {
    "CIDs mais frequentes lado a lado": ranking_cid,
    "Comparação por capítulo do CID-10": por_capitulo,
    "Qualidade dos dados": qualidade,
    "Rastreamento (experimental)": rastreamento,
}
