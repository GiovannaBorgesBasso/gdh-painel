"""Previsão de ocupação de uma ala e o porquê dela."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.dados import ALAS, carregar_historico, fatores_previsao, prever
from core.estilo import aplicar_estilo, aviso_dados
from core.regras import LIMITE_ATENCAO, LIMITE_CRITICO, status, ROTULOS

st.set_page_config(page_title="Previsão", page_icon="📈", layout="wide")
aplicar_estilo()

st.title("Previsão de ocupação")
aviso_dados()

ala = st.selectbox("Ala", list(ALAS))
hist = carregar_historico()
h = hist[hist["ala"] == ala].tail(30)
h = h.assign(ocupacao=h["ocupados"] / h["capacidade"])
prev = prever(ala)

pior = prev.loc[prev["previsto"].idxmax()]
st.subheader(f"Em até 72 h: {ROTULOS[status(pior['previsto'])].lower()}, "
             f"pico de {pior['previsto']:.0%} em {int(pior['horizonte_h'])} h")

fig = go.Figure()
fig.add_trace(go.Scatter(x=h["data"], y=h["ocupacao"], name="Ocorrido",
                         line=dict(color="#5B7083", width=2)))
ponte = pd.concat([h[["data", "ocupacao"]].tail(1).rename(columns={"ocupacao": "previsto"}),
                   prev[["data", "previsto"]]])
fig.add_trace(go.Scatter(x=list(prev["data"]) + list(prev["data"])[::-1],
                         y=list(prev["lim_sup"]) + list(prev["lim_inf"])[::-1],
                         fill="toself", fillcolor="rgba(31,95,139,0.18)", line=dict(width=0),
                         name="Faixa provável", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=ponte["data"], y=ponte["previsto"], name="Previsto",
                         line=dict(color="#1F5F8B", width=3, dash="dot")))
fig.add_hline(y=LIMITE_CRITICO, line=dict(color="#B3261E", dash="dash"),
              annotation_text="Crítico", annotation_position="top left")
fig.add_hline(y=LIMITE_ATENCAO, line=dict(color="#B7791F", dash="dash"),
              annotation_text="Atenção", annotation_position="top left")
fig.update_layout(yaxis_tickformat=".0%", yaxis_range=[0.4, 1.05], height=420,
                  margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
st.plotly_chart(fig, width="stretch")

st.subheader("Por que o modelo prevê isso")
st.caption("Exemplo fixo. Quando o modelo XGBoost estiver pronto, estes valores virão do SHAP.")
f = fatores_previsao(ala).sort_values("impacto")
fig2 = go.Figure(go.Bar(x=f["impacto"], y=f["fator"], orientation="h",
                        marker_color=["#B3261E" if v > 0 else "#2E7D4F" for v in f["impacto"]]))
fig2.update_layout(xaxis_tickformat="+.0%", height=260, margin=dict(l=10, r=10, t=10, b=10),
                   xaxis_title="Quanto empurra a ocupação para cima (vermelho) ou para baixo (verde)")
st.plotly_chart(fig2, width="stretch")
