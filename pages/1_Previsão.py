"""Detalhes de uma ala: a decisão recomendada, a previsão e o porquê dela.

Aqui sim entram gráficos: é a tela para quem quer conferir antes de decidir.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pathlib import Path

from core.confianca import confianca
from core.dados import ALAS, carregar_historico, estado_atual, fatores_previsao, modelo_usado, prever
from core.estilo import aplicar_estilo, aviso_dados
from core.regras import LIMITE_ATENCAO, LIMITE_CRITICO, ROTULOS, recomendacoes, status

st.set_page_config(page_title="Previsão", page_icon="📈", layout="wide")
aplicar_estilo()

st.title("Detalhes da decisão")
lista = list(ALAS)
padrao = st.session_state.get("ala_detalhe", lista[0])
ala = st.selectbox("Ala", lista, index=lista.index(padrao) if padrao in lista else 0)
st.session_state["ala_detalhe"] = ala

# ---------- A decisão (repete o alerta da tela inicial, com o raciocínio) ----------
estado = estado_atual()
recs = [r for r in recomendacoes(estado, {a: prever(a) for a in ALAS}) if r["ala"] == ala]
classe = {1: "urgente", 2: "atencao", 3: "info"}
if not recs:
    st.success("Nenhuma ação necessária para esta ala nas próximas 72 h.")
for r in recs:
    acoes = "".join(f"<li>{a}</li>" for a in r["acoes"])
    st.markdown(f"""<div class="decisao {classe[r['prioridade']]}">
                      <div class="decisao-titulo">{r['titulo']}</div>
                      <div class="decisao-motivo">{r['motivo']}</div>
                      <ul>{acoes}</ul></div>""", unsafe_allow_html=True)
hist = carregar_historico()
h = hist[hist["ala"] == ala].tail(30)
h = h.assign(ocupacao=h["ocupados"] / h["capacidade"])
prev = prever(ala)

pior = prev.loc[prev["previsto"].idxmax()]
cap = int(h["capacidade"].iloc[-1])
c = confianca(ala, modelo_usado(ala), int(pior["horizonte_h"]), cap, pior["lim_inf"], pior["lim_sup"])
# Título em linguagem direta, levando em conta a faixa provável (incerteza)
pico, teto = float(pior["previsto"]), float(prev["lim_sup"].max())
hh = int(pior["horizonte_h"])
livres = round(cap * (1 - pico))
livres_txt = f"~{livres} leitos livres" if livres > 0 else f"~{-livres} pacientes acima dos {cap} leitos"
if pico >= LIMITE_CRITICO:
    titulo = f"Deve lotar em ~{hh} h ({livres_txt})"
elif pico >= LIMITE_ATENCAO:
    titulo = f"Vai ficar apertado: só {livres_txt} em {hh} h"
elif teto >= LIMITE_CRITICO:
    titulo = f"Deve ter {livres_txt} em {hh} h, mas pode chegar a lotar"
else:
    titulo = f"Sem risco de lotar nos próximos 3 dias (pelo menos {livres_txt})"
st.subheader(titulo)
ocup_min = round(cap * float(prev["lim_inf"].min()))
ocup_max = round(cap * teto)
st.caption(f"Nos próximos 3 dias, o mais provável é ter entre {ocup_min} e {min(ocup_max, cap)} "
           f"{'ou mais ' if ocup_max >= cap else ''}dos {cap} leitos ocupados. "
           f"Linhas do gráfico: \"Apertado\" = poucos leitos livres (85% ocupado); "
           f"\"Lotando\" = praticamente sem vaga (95% ocupado).")
erro_txt = f", erro típico de ±{c['erro_leitos']} leitos" if c["erro_leitos"] else ""
st.markdown(f"**{c['bolinhas']} {c['rotulo']}**{erro_txt}. "
            "Compare com o que você vê na ala: se não fizer sentido, confie na sua experiência.")

fig = go.Figure()
fig.add_trace(go.Scatter(x=h["data"], y=h["ocupacao"], name="Ocorrido",
                         line=dict(color="#9AA3C7", width=2)))
ponte = pd.concat([h[["data", "ocupacao"]].tail(1).rename(columns={"ocupacao": "previsto"}),
                   prev[["data", "previsto"]]])
fig.add_trace(go.Scatter(x=list(prev["data"]) + list(prev["data"])[::-1],
                         y=list(prev["lim_sup"]) + list(prev["lim_inf"])[::-1],
                         fill="toself", mode="lines", fillcolor="rgba(127,227,255,0.18)", line=dict(width=0),
                         name="Faixa provável", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=ponte["data"], y=ponte["previsto"], name="Previsto",
                         line=dict(color="#7FE3FF", width=3, dash="dot")))
fig.add_hline(y=LIMITE_CRITICO, line=dict(color="#FF5C6C", dash="dash"),
              annotation_text="Lotando (95%)", annotation_position="top left")
fig.add_hline(y=LIMITE_ATENCAO, line=dict(color="#F5B83D", dash="dash"),
              annotation_text="Apertado (85%)", annotation_position="top left")
fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", yaxis_tickformat=".0%", yaxis_range=[min(0.4, float(h["ocupacao"].min()) - 0.05, float(prev["lim_inf"].min()) - 0.05), max(1.05, float(h["ocupacao"].max()) + 0.05, float(prev["lim_sup"].max()) + 0.05)], height=420,
                  margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"))
st.plotly_chart(fig, width="stretch")
modelo = modelo_usado(ala)
texto = f"Modelo: {modelo}."
metricas = Path(__file__).resolve().parent.parent / "data" / "metricas_modelos.csv"
if metricas.exists():
    m = pd.read_csv(metricas)
    m = m[(m["ala"] == ala) & (m["modelo"] == modelo)]
    if not m.empty:
        e = m.set_index("horizonte_h")
        texto += (f" No teste com os últimos 6 meses, errou em média "
                  f"{e.loc[24, 'MAE']:.0f} leitos em 24 h e {e.loc[72, 'MAE']:.0f} leitos em 72 h "
                  f"({e.loc[24, 'MAPE']:.0f}% e {e.loc[72, 'MAPE']:.0f}%).")
st.caption(texto)
if (prev["lim_sup"] >= 1.0).any():
    st.caption("A faixa provável foi limitada a 100%: acima disso a ala já estaria lotada, "
               "com pacientes esperando leito.")

st.subheader("Por que o modelo prevê isso")
alvo = prev["data"].iloc[0]
f = fatores_previsao(ala, alvo)
real = "leitos" in f.columns
if real:
    hoje_ocup = int(h["ocupados"].iloc[-1])
    amanha = prev["previsto"].iloc[0] * cap
    st.caption(f"Hoje: {hoje_ocup} leitos ocupados. Previsão para amanhã ({alvo:%d/%m}): "
               f"~{amanha:.0f}. Cada barra mostra quantos leitos aquele fator acrescenta "
               "ou libera em relação a hoje (valores SHAP do modelo XGBoost).")
    f = f[f["leitos"].abs() >= 0.5]
    x, texto, fmt = f["leitos"], [f"{v:+.0f}" for v in f["leitos"]], "+.0f"
else:
    st.caption(f"Previsão para amanhã ({alvo:%d/%m}). Exemplo ilustrativo: instale o "
               "XGBoost para ver os valores reais (SHAP).")
    f = f[f["impacto"] != 0]
    x, texto, fmt = f["impacto"], [f"{v:+.0%}" for v in f["impacto"]], "+.0%"
st.markdown(
    '<span style="color:#FF5C6C;font-weight:600">■ Aumenta a ocupação</span>'
    '&nbsp;&nbsp;&nbsp;'
    '<span style="color:#2BD47D;font-weight:600">■ Libera leitos</span>',
    unsafe_allow_html=True,
)
ordem = x.sort_values().index
fig2 = go.Figure(go.Bar(
    x=x[ordem], y=f.loc[ordem, "fator"], orientation="h",
    marker_color=["#FF5C6C" if v > 0 else "#2BD47D" for v in x[ordem]],
    text=[texto[list(f.index).index(i)] for i in ordem], textposition="outside",
    hovertemplate="%{y}<extra></extra>", cliponaxis=False,
))
folga = (x.max() - min(x.min(), 0)) * 0.15 + (1 if real else 0.01)
fig2.update_xaxes(range=[min(x.min(), 0) - folga, max(x.max(), 0) + folga],
                  title_text="leitos em relação a hoje" if real else None)
fig2.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                   xaxis_tickformat=fmt, height=280, showlegend=False,
                   margin=dict(l=10, r=60, t=10, b=10))
st.plotly_chart(fig2, width="stretch")

aviso_dados()
