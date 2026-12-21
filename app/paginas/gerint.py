"""Subtópicos da base GERINT (solicitações de internação).

Cada função recebe 'k', um prefixo para as chaves dos widgets, porque o mesmo
subtópico pode aparecer na tela dividida ou na tela única.
"""
import plotly.express as px
import streamlit as st

from utils import consultar, fmt, mostrar


def tempo_por_leito(k):
    st.caption("Dias entre a solicitação e a autorização. Linhas com fila "
               "inconsistente ficam de fora.")
    df = consultar("fila_por_leito")
    fig = px.bar(df, x="leito", y=["media_dias", "mediana_dias", "p90_dias"], barmode="group",
                 labels={"value": "dias", "variable": "medida", "leito": "tipo de leito"})
    mostrar(fig, k, df, "espera_por_leito.csv")
    st.caption("A mediana é 0 para a maioria dos leitos: boa parte das solicitações é "
               "autorizada no mesmo dia. A média e o P90 mostram melhor as esperas longas.")

    t = consultar("g_tempo_efetivo", cobertura_minima=0.8).iloc[0]
    st.info(f"Medida de espera recomendada pelos dados: **{t['medida_recomendada']}** "
            f"(a data de internação é coerente em {t['cobertura_internacao_pct']}% "
            "das solicitações; o mínimo exigido é 80%).")


def demanda_por_leito(k):
    st.caption("Quantas solicitações cada tipo de leito recebe e quanto delas é urgência.")
    df = consultar("g_demanda_por_leito")
    fig = px.bar(df, x="leito", y="solicitacoes", text="percentual",
                 hover_data=["urgencias", "pct_urgencia"],
                 labels={"leito": "tipo de leito", "solicitacoes": "solicitações"})
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    mostrar(fig, k, df, "demanda_por_leito.csv")
    st.caption("Conta solicitações registradas, não leitos disponíveis.")


def carater(k):
    st.caption("Urgência, eletiva ou transferência.")
    df = consultar("distribuicao_carater")
    cols = st.columns(len(df))
    for coluna, (_, linha) in zip(cols, df.iterrows()):
        coluna.metric(linha["carater"], fmt(linha["solicitacoes"]),
                      f"{linha['percentual']}%", delta_color="off")
    fig = px.pie(df, names="carater", values="solicitacoes", hole=0.5)
    mostrar(fig, k, df, "carater.csv")


def estabelecimentos_solicitantes(k):
    limite = st.slider("Quantos estabelecimentos mostrar", 5, 50, 15, key=f"{k}_lim")
    df = consultar("solicitacoes_por_estabelecimento", limite=limite)
    fig = px.bar(df, x="solicitacoes", y="solicitante", orientation="h",
                 hover_data=["municipio_solicitante", "percentual"],
                 labels={"solicitacoes": "solicitações"})
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(400, 28 * limite))
    mostrar(fig, k, df, "solicitantes.csv")


def estabelecimentos_executantes(k):
    limite = st.slider("Quantos estabelecimentos mostrar", 5, 50, 15, key=f"{k}_lim")
    df = consultar("g_executantes", limite=limite)
    fig = px.bar(df, x="solicitacoes", y="executante", orientation="h",
                 hover_data=["percentual", "unidades_solicitantes"],
                 labels={"solicitacoes": "solicitações"})
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(400, 28 * limite))
    mostrar(fig, k, df, "executantes.csv")


def fluxos(k):
    st.caption("Caminhos mais comuns de encaminhamento (só quando quem pede é "
               "diferente de quem executa).")
    limite = st.slider("Quantos fluxos mostrar", 5, 40, 15, key=f"{k}_lim")
    df = consultar("g_fluxo_solicitante_executante", limite=limite)
    df["fluxo"] = df["solicitante"] + " → " + df["executante"]
    fig = px.bar(df, x="solicitacoes", y="fluxo", orientation="h",
                 labels={"solicitacoes": "solicitações"})
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(400, 28 * limite))
    mostrar(fig, k, df.drop(columns="fluxo"), "fluxos.csv")


def evolucao_mensal(k):
    meses = st.slider("Janela (meses)", 3, 36, 12, key=f"{k}_meses")
    df = consultar("g_evolucao_mensal", meses=meses)
    fig = px.line(df, x="mes", y=["urgencias", "eletivas", "transferencias"], markers=True,
                  labels={"mes": "mês", "value": "solicitações", "variable": "caráter"})
    mostrar(fig, k, df, "evolucao_mensal.csv")
    st.caption("A base concentra 93,6% das solicitações em 2025 (73% só em junho de 2025). "
               "Leia a série com cautela.")


def perfil_sexo_faixa(k):
    df = consultar("g_perfil_sexo_faixa")
    fig = px.bar(df, x="faixa_etaria", y="solicitacoes", color="sexo", barmode="group",
                 labels={"faixa_etaria": "faixa etária", "solicitacoes": "solicitações"})
    mostrar(fig, k, df, "perfil_sexo_faixa.csv")
    st.caption("Cerca de 2% das solicitações não têm sexo nem idade.")


def origem_territorial(k):
    r = consultar("g_origem_resumo").iloc[0]
    c1, c2 = st.columns(2)
    c1.metric("Pacientes de outro município", f"{r['pct_outro_municipio']}%")
    c2.metric("Sem município informado", fmt(r["sem_municipio_informado"]))
    limite = st.slider("Quantos municípios mostrar", 5, 40, 15, key=f"{k}_lim")
    df = consultar("g_origem_territorial", limite=limite)
    fig = px.bar(df, x="solicitacoes", y="municipio_residencia", orientation="h",
                 text="percentual", labels={"solicitacoes": "solicitações"})
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(400, 28 * limite))
    mostrar(fig, k, df, "origem_territorial.csv")


def ranking_cid(k):
    st.caption("Categorias do CID-10 que mais motivam solicitações de internação.")
    limite = st.slider("Quantas doenças mostrar", 5, 40, 15, key=f"{k}_lim")
    df = consultar("g_ranking_cid", limite=limite)
    df["rotulo"] = df["grupo_cid"] + " " + df["doenca"].fillna("")
    fig = px.bar(df, x="solicitacoes", y="rotulo", orientation="h", text="percentual",
                 hover_data=["capitulo"], labels={"solicitacoes": "solicitações"})
    fig.update_traces(texttemplate="%{text}%", textposition="outside")
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(400, 28 * limite))
    mostrar(fig, k, df.drop(columns="rotulo"), "ranking_cid_gerint.csv")
    st.caption("O CID do GERINT é o motivo da solicitação, não a causa de morte.")


def espera_por_estabelecimento(k):
    c1, c2 = st.columns(2)
    minimo = c1.number_input("Mínimo de solicitações por unidade", 1, 1000, 30,
                             key=f"{k}_min")
    limite = c2.number_input("Quantas unidades mostrar", 5, 50, 15, key=f"{k}_lim")
    df = consultar("g_espera_por_estabelecimento", minimo=int(minimo), limite=int(limite))
    fig = px.bar(df, x="media_dias", y="solicitante", orientation="h",
                 hover_data=["solicitacoes", "mediana_dias", "p90_dias", "maximo_dias"],
                 labels={"media_dias": "média de dias até a autorização"})
    fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                      height=max(400, 28 * len(df)))
    mostrar(fig, k, df, "espera_por_estabelecimento.csv")


def espera_por_perfil(k):
    st.caption("Combinações de leito, caráter, sexo, faixa etária e CID (GROUPING SETS). "
               "Colunas vazias significam \"todos\".")
    minimo = st.number_input("Mínimo de solicitações por grupo", 1, 5000, 50, key=f"{k}_min")
    df = consultar("g_espera_multidimensional", minimo=int(minimo))
    dims = sorted(df["dimensoes"].fillna("").unique())
    escolha = st.selectbox("Dimensões", dims,
                           format_func=lambda d: d or "geral (todas as solicitações)",
                           index=dims.index("leito") if "leito" in dims else 0,
                           key=f"{k}_dim")
    sub = df[df["dimensoes"].fillna("") == escolha].dropna(axis=1, how="all")
    rotulo_cols = [c for c in ["tipo_leito", "carater", "sexo", "faixa_etaria", "grupo_cid"]
                   if c in sub.columns]
    if rotulo_cols:
        sub = sub.assign(grupo=sub[rotulo_cols].astype(str).agg(" · ".join, axis=1))
        sub = sub.sort_values("media_dias", ascending=False).head(30)
        fig = px.bar(sub, x="media_dias", y="grupo", orientation="h",
                     hover_data=["solicitacoes", "mediana_dias", "q3_dias", "p90_dias"],
                     labels={"media_dias": "média de dias até a autorização"})
        fig.update_layout(yaxis=dict(autorange="reversed", title=""),
                          height=max(400, 26 * len(sub)))
        mostrar(fig, k, sub.drop(columns="grupo"), "espera_por_perfil.csv")
    else:
        st.dataframe(sub, width="stretch", hide_index=True)


TOPICOS = {
    "Tempo até a autorização por leito": tempo_por_leito,
    "Demanda por tipo de leito": demanda_por_leito,
    "Caráter das solicitações": carater,
    "CIDs que mais motivam internações": ranking_cid,
    "Estabelecimentos solicitantes": estabelecimentos_solicitantes,
    "Estabelecimentos executantes": estabelecimentos_executantes,
    "Fluxos entre estabelecimentos": fluxos,
    "Evolução mensal": evolucao_mensal,
    "Perfil por sexo e faixa etária": perfil_sexo_faixa,
    "Origem territorial": origem_territorial,
    "Espera por estabelecimento": espera_por_estabelecimento,
    "Espera por perfil (multidimensional)": espera_por_perfil,
}
