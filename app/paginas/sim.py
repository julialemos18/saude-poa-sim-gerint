"""Subtópicos da base SIM (declarações de óbito).

Todas as análises descrevem a DISTRIBUIÇÃO dos óbitos, não o risco de morrer
(falta o denominador populacional).
"""
import plotly.express as px
import streamlit as st

from utils import consultar, fmt, mostrar


def _periodo(k):
    limites = consultar("periodo_obitos").iloc[0]
    periodo = st.date_input("Período do óbito", value=(limites["inicio"], limites["fim"]),
                            min_value=limites["inicio"], max_value=limites["fim"],
                            key=f"{k}_periodo", format="DD/MM/YYYY")
    if len(periodo) != 2:
        st.info("Selecione a data inicial e a final.")
        return None
    return periodo


def indicadores(k):
    periodo = _periodo(k)
    if not periodo:
        return
    inicio, fim = periodo
    r = consultar("mortalidade_resumo", inicio=inicio, fim=fim).iloc[0]
    # 2 x 2 para caber também na tela dividida
    c = st.columns(2) + st.columns(2)
    c[0].metric("Óbitos", fmt(r["obitos"]))
    c[1].metric("Fetais", fmt(r["fetais"]))
    c[2].metric("Prematuros", fmt(r["prematuros"]))
    c[3].metric("Mulheres em idade fértil", fmt(r["mulheres_idade_fertil"]))
    df = consultar("mortalidade_por_mes", inicio=inicio, fim=fim)
    fig = px.line(df, x="mes", y="obitos", markers=True,
                  labels={"mes": "mês", "obitos": "óbitos"}, title="Evolução mensal")
    mostrar(fig, k, df, "obitos_por_mes.csv")


def principais_causas(k):
    periodo = _periodo(k)
    if not periodo:
        return
    inicio, fim = periodo
    limite = st.slider("Quantas causas mostrar", 5, 30, 10, key=f"{k}_lim")
    df = consultar("mortalidade_por_causa", inicio=inicio, fim=fim, limite=limite)
    fig = px.bar(df, x="obitos", y="grupo_cid", orientation="h", text="percentual",
                 labels={"grupo_cid": "categoria CID", "obitos": "óbitos"})
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.update_layout(yaxis=dict(autorange="reversed"), height=max(400, 28 * limite))
    mostrar(fig, k, df, "obitos_por_causa.csv")


def perfil_sociodemografico(k):
    opcoes = {"Raça/cor": ("perfil_raca", "raca"),
              "Escolaridade": ("perfil_escolaridade", "escolaridade"),
              "Faixa etária": ("perfil_faixa_etaria", "faixa_etaria")}
    escolha = st.radio("Dimensão", list(opcoes), horizontal=True, key=f"{k}_dim")
    consulta, coluna = opcoes[escolha]
    df = consultar(consulta)
    fig = px.bar(df, x=coluna, y="obitos", text="percentual",
                 labels={coluna: escolha, "obitos": "óbitos"})
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    mostrar(fig, k, df, f"perfil_{coluna}.csv")
    st.caption("'NÃO INFORMADO' = campo vazio na fonte; "
               "'IGNORADO' = valor registrado como ignorado.")


def sexo_faixa(k):
    df = consultar("s_perfil_sexo_faixa")
    fig = px.bar(df, x="faixa_etaria", y=["masculino", "feminino", "nao_informado"],
                 barmode="group",
                 labels={"faixa_etaria": "faixa etária", "value": "óbitos", "variable": "sexo"})
    mostrar(fig, k, df, "obitos_sexo_faixa.csv")


def causas_por_grupo(k):
    st.caption("Principais causas básicas de óbito dentro de cada grupo.")
    opcoes = {"Sexo": ("s_causas_por_sexo", "sexo"),
              "Raça/cor": ("s_causas_por_raca", "raca"),
              "Faixa etária": ("s_causas_por_faixa_etaria", "faixa_etaria")}
    c1, c2 = st.columns([2, 1])
    escolha = c1.radio("Agrupar por", list(opcoes), horizontal=True, key=f"{k}_dim")
    limite = c2.number_input("Causas por grupo", 3, 10, 5, key=f"{k}_lim")
    consulta, coluna = opcoes[escolha]
    df = consultar(consulta, limite=int(limite))
    df["causa"] = df["grupo_cid"] + " " + df["doenca"].fillna("")
    fig = px.bar(df, x="percentual", y=coluna, color="causa", orientation="h",
                 hover_data=["obitos", "posicao"],
                 labels={"percentual": "% dos óbitos do grupo", coluna: escolha})
    fig.update_layout(legend=dict(orientation="h", y=-0.25), height=500)
    mostrar(fig, k, df.drop(columns="causa"), f"causas_por_{coluna}.csv")
    if escolha == "Raça/cor":
        st.caption("Grupos pequenos (amarela, indígena) são instáveis.")


def causas_externas(k):
    st.caption("Acidentes, homicídios e suicídios. A circunstância só existe para parte "
               "dos óbitos.")
    por_sexo = consultar("s_causas_externas_por_sexo")
    fig = px.bar(por_sexo, x="circunstancia_obito", y=["masculino", "feminino"],
                 barmode="group", title="Por sexo",
                 labels={"circunstancia_obito": "circunstância", "value": "óbitos",
                         "variable": "sexo"})
    mostrar(fig, f"{k}_sexo", por_sexo, "causas_externas_sexo.csv")
    por_faixa = consultar("s_causas_externas_por_faixa")
    fig = px.bar(por_faixa, x="faixa_etaria", y=["acidentes", "homicidios", "suicidios"],
                 barmode="group", title="Por faixa etária",
                 labels={"faixa_etaria": "faixa etária", "value": "óbitos",
                         "variable": "circunstância"})
    mostrar(fig, f"{k}_faixa", por_faixa, "causas_externas_faixa.csv")


def materno_infantil(k):
    df = consultar("s_materno_infantil_anual")
    fig = px.line(df, x="ano", y=["fetais", "prematuros", "mulheres_idade_fertil"],
                  markers=True, labels={"value": "óbitos", "variable": "indicador"})
    mostrar(fig, k, df, "materno_infantil.csv")
    gest = consultar("s_gestacao_gravidez")
    fig = px.bar(gest, x="gestacao", y="obitos", color="gravidez",
                 title="Óbitos associados à gestação",
                 labels={"gestacao": "duração da gestação", "obitos": "óbitos"})
    mostrar(fig, f"{k}_gest", gest, "gestacao_gravidez.csv")


def evolucao_anual(k):
    st.caption("Cada ano comparado com a média dos anos anteriores e com o ano anterior.")
    df = consultar("s_evolucao_anual_comparada")
    fig = px.bar(df, x="ano", y="obitos", text="variacao_pct_vs_media",
                 labels={"obitos": "óbitos"})
    fig.update_traces(texttemplate="%{text:+}%", textposition="outside")
    fig.add_scatter(x=df["ano"], y=df["media_anos_anteriores"], mode="lines+markers",
                    name="média dos anos anteriores")
    mostrar(fig, k, df, "evolucao_anual.csv")
    st.caption("O rótulo de cada barra é a variação em relação à média dos anos anteriores.")


TOPICOS = {
    "Indicadores e evolução mensal": indicadores,
    "Principais causas de óbito": principais_causas,
    "Causas por sexo, raça/cor ou idade": causas_por_grupo,
    "Perfil sociodemográfico": perfil_sociodemografico,
    "Sexo e faixa etária": sexo_faixa,
    "Causas externas": causas_externas,
    "Materno-infantil": materno_infantil,
    "Evolução anual comparada": evolucao_anual,
}
