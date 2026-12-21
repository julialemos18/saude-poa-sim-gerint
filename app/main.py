"""Painel Streamlit: GERINT e SIM lado a lado ou em tela única.

Como rodar (na raiz do projeto, com o banco ligado e a carga feita):
    streamlit run app/main.py

Modos:
  - Tela dividida: GERINT à esquerda e SIM à direita, com uma barra no meio
    para redimensionar e um "x" em cada painel para fechá-lo.
  - Tela única: menu à esquerda com GERINT, SIM e Comparação; cada item
    abre a lista de subtópicos (consultas) daquela área.
"""
import streamlit as st

from divisor import CHAVE_DIR, CHAVE_ESQ, barra, instalar_divisor
from paginas import comparacao, gerint, sim

st.set_page_config(page_title="SIM + GERINT - Porto Alegre", page_icon="🏥",
                   layout="wide", initial_sidebar_state="expanded")

AREAS = {
    "GERINT": {
        "titulo": "GERINT · Internações",
        "icone": ":material/local_hospital:",
        "descricao": "Solicitações de internação hospitalar e regulação de leitos.",
        "topicos": gerint.TOPICOS,
    },
    "SIM": {
        "titulo": "SIM · Mortalidade",
        "icone": ":material/monitor_heart:",
        "descricao": "Declarações de óbito (2011 a 2021).",
        "topicos": sim.TOPICOS,
    },
    "Comparação": {
        "titulo": "Comparação GERINT × SIM",
        "icone": ":material/compare_arrows:",
        "descricao": "Comparações descritivas entre as bases, sem relação causal.",
        "topicos": comparacao.TOPICOS,
    },
}

# chaves só com ASCII (o Streamlit troca acentos por "-" nas classes CSS)
CHAVES = {"GERINT": "gerint", "SIM": "sim", "Comparação": "comparacao"}

ss = st.session_state
ss.setdefault("modo", "dividida")      # "dividida" ou "unica"
ss.setdefault("area", "GERINT")        # área mostrada na tela única
ss.setdefault("topico", {a: next(iter(i["topicos"])) for a, i in AREAS.items()})


# ---------------------------------------------------------------------
# AÇÕES (callbacks dos botões)
# ---------------------------------------------------------------------
def abrir_area(area):
    ss.modo, ss.area = "unica", area


def abrir_divisao():
    ss.modo = "dividida"


def fechar_painel(area):
    """Fecha um painel da tela dividida: o outro passa a ocupar a tela toda."""
    ss.modo, ss.area = "unica", ("SIM" if area == "GERINT" else "GERINT")


def guardar_topico(area, chave):
    ss.topico[area] = ss[chave]


def seletor_topico(area, chave, widget):
    """Escolha do subtópico; o valor fica guardado por área ao trocar de modo."""
    topicos = list(AREAS[area]["topicos"])
    widget("Subtópico", topicos, index=topicos.index(ss.topico[area]), key=chave,
           on_change=guardar_topico, args=(area, chave), label_visibility="collapsed")


def mostrar_topico(area, k):
    AREAS[area]["topicos"][ss.topico[area]](k)


# ---------------------------------------------------------------------
# MENU LATERAL
# ---------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏥 SIM + GERINT")
    st.caption("Dados abertos do SUS em Porto Alegre")

    st.button("Tela dividida (GERINT | SIM)", icon=":material/vertical_split:",
              on_click=abrir_divisao, width="stretch",
              type="primary" if ss.modo == "dividida" else "secondary")

    st.caption("**ANALISAR**")
    for area, info in AREAS.items():
        ativo = ss.modo == "unica" and ss.area == area
        st.button(f"Perguntas: {area}", icon=info["icone"], key=f"menu_{CHAVES[area]}",
                  on_click=abrir_area, args=(area,), width="stretch",
                  type="primary" if ativo else "secondary")
        if ativo:
            seletor_topico(area, f"lateral_{CHAVES[area]}", st.radio)

    st.divider()
    with st.expander("Leia antes de interpretar"):
        st.markdown(
            "- As bases **não compartilham identificadores confiáveis**.\n"
            "- O **tempo em fila** é o número de dias entre a solicitação e a "
            "**autorização** (a coluna original de horas é inconsistente).\n"
            "- O SIM cobre 2011 a 2021 e a maior parte do GERINT é de 2025: "
            "os dois conjuntos **não** descrevem o mesmo período.\n"
            "- Resultados com vínculo sintético são **experimentais**.")


# ---------------------------------------------------------------------
# CONTEÚDO
# ---------------------------------------------------------------------
def painel(area, chave_container):
    info = AREAS[area]
    with st.container(border=True, key=chave_container):
        c1, c2 = st.columns([1, 0.12], vertical_alignment="center")
        c1.markdown(f"#### {info['titulo']}")
        c2.button("", icon=":material/close:", key=f"fechar_{area}",
                  help="Fechar esta tela", on_click=fechar_painel, args=(area,),
                  type="tertiary")
        seletor_topico(area, f"painel_{area}", st.selectbox)
        mostrar_topico(area, k=f"d_{area}")


if ss.modo == "dividida":
    instalar_divisor()
    esquerda, meio, direita = st.columns([1, 0.03, 1])
    with esquerda:
        painel("GERINT", CHAVE_ESQ)
    with meio:
        barra()
    with direita:
        painel("SIM", CHAVE_DIR)
else:
    info = AREAS[ss.area]
    st.title(info["titulo"])
    st.caption(info["descricao"])
    st.subheader(ss.topico[ss.area])
    mostrar_topico(ss.area, k=f"u_{ss.area}")
