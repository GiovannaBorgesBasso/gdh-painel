"""
Leitos HC-UFG · página única com rolagem (relatório interativo).

Ordem da página:
  Capa (100vh) → 01 Situação agora (filtros + KPIs + alertas)
               → 02 Panorama por ala (gráficos + tabela 72 h)
               → 03 Análise detalhada (previsão, SHAP, histórico, modelos, simulador)

Rodar com:  streamlit run app.py
"""
import streamlit as st

from core.dados import ALAS, carregar_historico, estado_atual, prever
from core.estilo import aplicar_estilo, html_bloco, texto_fonte_dados
from secoes import detalhes, panorama, situacao
from secoes.capa import capa

st.set_page_config(page_title="Leitos HC-UFG", page_icon="🏥", layout="wide",
                   initial_sidebar_state="collapsed")
aplicar_estilo()


@st.cache_data(show_spinner="Calculando previsões...")
def carregar():
    estado = estado_atual()
    previsoes = {ala: prever(ala) for ala in ALAS}
    return estado, previsoes, carregar_historico()


estado, previsoes, hist = carregar()

# Barra lateral (fechada ao abrir): só um índice das seções e a fonte dos dados
with st.sidebar:
    st.markdown(html_bloco("""<div class="indice">
        <div class="rotulo-bloco" style="margin-top:0.5rem">Nesta página</div>
        <a href="#topo" target="_self"><span>00</span>Capa</a>
        <a href="#secao-1" target="_self"><span>01</span>Situação agora</a>
        <a href="#secao-2" target="_self"><span>02</span>Panorama por ala</a>
        <a href="#secao-3" target="_self"><span>03</span>Análise detalhada</a></div>"""),
                unsafe_allow_html=True)
    st.caption(texto_fonte_dados())

capa()
filtros = situacao.secao(estado, previsoes, hist)
panorama.secao(estado, previsoes, filtros)
detalhes.secao(estado, previsoes, hist, filtros)

st.markdown(html_bloco(f"""<div class="rodape-dados"><span>ⓘ {texto_fonte_dados()}</span>
    <a href="#topo" target="_self">Voltar ao topo ↑</a></div>"""), unsafe_allow_html=True)
