"""Tela inicial: o que o gestor precisa decidir hoje."""
import streamlit as st

from core.dados import ALAS, estado_atual, prever
from core.regras import CORES, ROTULOS, recomendacoes, status
from core.estilo import aplicar_estilo, aviso_dados

st.set_page_config(page_title="Leitos HC-UFG", page_icon="🏥", layout="wide")
aplicar_estilo()


@st.cache_data
def carregar():
    estado = estado_atual()
    previsoes = {ala: prever(ala) for ala in ALAS}
    return estado, previsoes


estado, previsoes = carregar()
recs = recomendacoes(estado, previsoes)

st.title("Decisões de hoje")
aviso_dados()

# ---------- 1. Decisões (o coração do painel) ----------
urgentes = [r for r in recs if r["prioridade"] == 1]
if urgentes:
    st.caption(f"{len(urgentes)} situação(ões) pedem ação agora")
else:
    st.caption("Nenhuma ala em risco nas próximas 72 h")

for r in recs:
    classe = {1: "urgente", 2: "atencao", 3: "info"}[r["prioridade"]]
    acoes = "".join(f"<li>{a}</li>" for a in r["acoes"])
    st.markdown(
        f"""<div class="decisao {classe}">
              <div class="decisao-ala">{r['ala']}</div>
              <div class="decisao-titulo">{r['titulo']}</div>
              <div class="decisao-motivo">{r['motivo']}</div>
              <ul>{acoes}</ul>
            </div>""",
        unsafe_allow_html=True,
    )

# ---------- 2. Situação das alas (estilo Kanban) ----------
st.subheader("Alas agora e nas próximas 72 h")
colunas = st.columns(len(estado))
for col, (_, linha) in zip(colunas, estado.iterrows()):
    prev = previsoes[linha["ala"]]
    s = status(linha["ocupacao"])
    s72 = status(prev["previsto"].max())
    passos = "".join(
        f'<span class="passo" style="background:{CORES[status(p)]}" '
        f'title="{h} h: {p:.0%}">{h}h</span>'
        for h, p in zip(prev["horizonte_h"], prev["previsto"])
    )
    col.markdown(
        f"""<div class="ala" style="border-top-color:{CORES[s]}">
              <div class="ala-nome">{linha['ala']}</div>
              <div class="ala-num">{linha['ocupados']}<span>/{linha['capacidade']}</span></div>
              <div class="ala-status" style="color:{CORES[s]}">{ROTULOS[s]} ({linha['ocupacao']:.0%})</div>
              <div class="passos">{passos}</div>
              <div class="ala-rodape">{linha['altas_previstas_hoje']} altas previstas hoje</div>
            </div>""",
        unsafe_allow_html=True,
    )

st.caption("Verde: abaixo de 85%. Amarelo: de 85% a 95%. Vermelho: acima de 95%. "
           "Veja detalhes em **Previsão** e teste ações em **Simulador**, no menu lateral.")
