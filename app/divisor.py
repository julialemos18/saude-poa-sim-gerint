"""Tela dividida com barra arrastável entre os dois painéis.

O Streamlit não tem um divisor redimensionável pronto. A solução usa três
colunas (painel esquerdo, barra, painel direito), identificadas pelas chaves
dos contêineres ('st-key-...'), e:
  - CSS: a largura do painel esquerdo vem da variável --split (padrão 50%);
    o direito ocupa o resto. Cada painel rola de forma independente.
  - JS: ao arrastar a barra, atualiza --split e guarda o valor no navegador
    (localStorage), para manter o tamanho entre recargas. Clique duplo na
    barra volta para 50%.
"""
import streamlit as st

CHAVE_ESQ = "painel_gerint"
CHAVE_DIR = "painel_sim"
CHAVE_BARRA = "divisor"

_CSS = f"""
<style>
/* menos espaço vazio no topo, para os painéis ocuparem a altura da tela */
[data-testid="stMainBlockContainer"] {{ padding-top: 3.5rem; padding-bottom: 0.5rem; }}

[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-{CHAVE_BARRA}) {{
    flex-wrap: nowrap !important;
    gap: 0.25rem !important;
    align-items: stretch !important;
}}
[data-testid="stColumn"]:has(.st-key-{CHAVE_ESQ}) {{
    flex: 0 0 calc(var(--split, 50%) - 0.75rem) !important;
    width: auto !important; max-width: none !important; min-width: 0 !important;
}}
[data-testid="stColumn"]:has(.st-key-{CHAVE_DIR}) {{
    flex: 1 1 0 !important;
    width: auto !important; max-width: none !important; min-width: 0 !important;
}}
/* a barra do meio */
[data-testid="stColumn"]:has(.st-key-{CHAVE_BARRA}) {{
    flex: 0 0 14px !important;
    width: 14px !important; min-width: 14px !important;
    align-self: stretch !important;
    display: flex !important; align-items: center; justify-content: center;
    cursor: col-resize;
    border-radius: 7px;
    background: linear-gradient(to right, transparent 6px, rgba(128,128,128,.35) 6px,
                                rgba(128,128,128,.35) 8px, transparent 8px);
    touch-action: none;
}}
[data-testid="stColumn"]:has(.st-key-{CHAVE_BARRA}):hover,
body.divisor-arrastando [data-testid="stColumn"]:has(.st-key-{CHAVE_BARRA}) {{
    background: linear-gradient(to right, transparent 5px, #ff4b4b 5px,
                                #ff4b4b 9px, transparent 9px);
}}
.divisor-alca {{
    width: 14px; height: 44px; border-radius: 7px;
    background: rgba(128,128,128,.55);
    pointer-events: none;
}}
/* cada painel ocupa a altura da tela e rola sozinho */
.st-key-{CHAVE_ESQ}, .st-key-{CHAVE_DIR} {{
    height: calc(100vh - 4.5rem);
    overflow-y: auto; overflow-x: hidden;
}}
body.divisor-arrastando {{ cursor: col-resize !important; user-select: none !important; }}
</style>
"""

_JS = """
<script>
(function () {
  if (window.__divisorInstalado) return;
  window.__divisorInstalado = true;

  const raiz = document.documentElement;
  const salvo = localStorage.getItem("divisor-split");
  if (salvo) raiz.style.setProperty("--split", salvo);

  const MIN = 20, MAX = 80;            // limites, em % da largura
  let linha = null;                    // linha (stHorizontalBlock) sendo redimensionada
  let pedido = 0;

  function barraDe(alvo) {
    const col = alvo.closest('[data-testid="stColumn"]');
    return col && col.querySelector(".st-key-divisor") && !col.querySelector(".st-key-painel_gerint")
      ? col : null;
  }
  function avisarResize() {
    cancelAnimationFrame(pedido);
    pedido = requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
  }

  document.addEventListener("pointerdown", (e) => {
    const barra = barraDe(e.target);
    if (!barra) return;
    linha = barra.closest('[data-testid="stHorizontalBlock"]');
    barra.setPointerCapture(e.pointerId);
    document.body.classList.add("divisor-arrastando");
    e.preventDefault();
  });
  document.addEventListener("pointermove", (e) => {
    if (!linha) return;
    const r = linha.getBoundingClientRect();
    let p = (e.clientX - r.left) / r.width * 100;
    p = Math.min(MAX, Math.max(MIN, p));
    raiz.style.setProperty("--split", p.toFixed(1) + "%");
    avisarResize();
  });
  function soltar() {
    if (!linha) return;
    linha = null;
    document.body.classList.remove("divisor-arrastando");
    localStorage.setItem("divisor-split", raiz.style.getPropertyValue("--split"));
    avisarResize();
  }
  document.addEventListener("pointerup", soltar);
  document.addEventListener("pointercancel", soltar);
  document.addEventListener("dblclick", (e) => {
    if (!barraDe(e.target)) return;
    raiz.style.setProperty("--split", "50%");
    localStorage.setItem("divisor-split", "50%");
    avisarResize();
  });
})();
</script>
"""


def instalar_divisor():
    """Injeta o CSS e o JS da tela dividida (chamar só no modo dividido)."""
    st.html(_CSS + _JS, unsafe_allow_javascript=True)


def barra():
    """Desenha a barra arrastável (chamar dentro da coluna do meio)."""
    with st.container(key=CHAVE_BARRA):
        st.html('<div class="divisor-alca" title="Arraste para redimensionar '
                '(clique duplo: 50%)"></div>')
