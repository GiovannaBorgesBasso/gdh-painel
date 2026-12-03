"""Simulador 'e se...?': testa uma decisão no gêmeo digital antes de aplicá-la no hospital."""
import plotly.graph_objects as go
import streamlit as st

from core.dados import ALAS, data_referencia
from core.estilo import AMARELO, VERDE, VERMELHO, aplicar_estilo, aviso_dados
from core.simulacao import CENARIOS, parametros, simular, validar

st.set_page_config(page_title="Simulador", page_icon="🧪", layout="wide")
aplicar_estilo()

st.title("E se...?")
st.caption("Teste uma decisão no gêmeo digital antes de aplicá-la. "
           "A simulação parte dos pacientes internados hoje e projeta os próximos 30 dias.")

lista = list(ALAS)
padrao = st.session_state.get("ala_detalhe", lista[0])
ala = st.selectbox("Ala", lista, index=lista.index(padrao) if padrao in lista else 0)
st.session_state["ala_detalhe"] = ala
p = parametros(ala)
st.markdown(f"**Ponto de partida ({data_referencia():%d/%m/%Y}):** {len(p.ja_internados_dias)} "
            f"pacientes internados em {p.capacidade} leitos. Calibrado com {p.fonte}.")

# ---------- Cenário ----------
cenario = st.radio("Cenário", list(CENARIOS), horizontal=False, key="cenario")
base = CENARIOS[cenario]
c1, c2, c3 = st.columns(3)
extras = c1.slider("Leitos extras ou emprestados de outra ala", 0, 30,
                   base.get("extras", 0), key=f"ex_{cenario}")
tempo = c2.slider("Mudança no tempo de internação (%)", -30, 30, base.get("tempo", 0),
                  key=f"tp_{cenario}", help="Negativo = altas mais rápidas (ex.: altas antes do meio-dia).")
demanda = c3.slider("Mudança no número de pacientes (%)", -30, 50, base.get("demanda", 0),
                    key=f"dm_{cenario}", help="Ex.: surto de dengue ou de doença respiratória.")


@st.cache_data(show_spinner=False)
def rodar(ala, extras, tempo, demanda):
    return simular(ala, leitos_extras=extras, fator_tempo=1 + tempo / 100,
                   fator_demanda=1 + demanda / 100)


with st.spinner("Simulando 30 dias, 20 vezes..."):
    atual = rodar(ala, 0, 0, 0)
    novo = rodar(ala, extras, tempo, demanda)
mudou = (extras, tempo, demanda) != (0, 0, 0)


# ---------- Resultado em frases ----------
def kpi(col, rotulo, valor_atual, valor_novo, fmt, menor_melhor=True):
    dif = valor_novo - valor_atual
    melhor = (dif < 0) if menor_melhor else (dif > 0)
    cor = VERDE if melhor else VERMELHO if abs(dif) > 1e-9 else "#9AA3C7"
    seta = "" if not mudou else f'<div style="color:{cor};font-size:0.9rem">antes: {fmt(valor_atual)}</div>'
    col.markdown(f"""<div class="kpi"><div class="rotulo">{rotulo}</div>
                     <div class="numero">{fmt(valor_novo)}</div>{seta}</div>""", unsafe_allow_html=True)


st.markdown('<div class="secao">Nos próximos 30 dias</div>', unsafe_allow_html=True)
k1, k2, k3 = st.columns(3)
kpi(k1, "Pacientes que esperariam por leito", atual["pct_esperou"] * atual["pacientes"],
    novo["pct_esperou"] * novo["pacientes"], lambda v: f"{v:.0f}")
kpi(k2, "Espera média por leito", atual["espera_media_h"], novo["espera_media_h"],
    lambda v: f"{v:.0f} h" if v >= 1 else "nenhuma")
kpi(k3, "Dias com a ala lotada", atual["dias_lotada"], novo["dias_lotada"], lambda v: f"{v:.0f}")

if mudou:
    ganho_h = atual["espera_media_h"] - novo["espera_media_h"]
    ganho_dias = atual["dias_lotada"] - novo["dias_lotada"]
    if ganho_h > 0.5 or ganho_dias >= 1:
        st.success(f"Essa decisão reduziria a espera média em {ganho_h:.0f} h por paciente "
                   f"e teria {ganho_dias:.0f} dias a menos com a ala lotada.")
    elif ganho_h < -0.5 or ganho_dias <= -1:
        st.error(f"Nesse cenário a espera média aumentaria {-ganho_h:.0f} h por paciente "
                 f"e haveria {-ganho_dias:.0f} dias a mais com a ala lotada.")
    else:
        st.info("Pouca diferença em relação ao que deve acontecer sem mudanças.")
elif atual["dias_lotada"] < 0.5:
    st.success("Sem mudanças, a ala não deve lotar nos próximos 30 dias.")
else:
    st.warning(f"Sem mudanças, a ala deve ficar lotada em cerca de {atual['dias_lotada']:.0f} dos "
               "próximos 30 dias. Teste um cenário acima para ver o que ajuda.")

# ---------- Gráfico ----------
st.markdown('<div class="secao">Pacientes precisando de leito, dia a dia</div>', unsafe_allow_html=True)
def _rgba(hexcor: str, alfa: float) -> str:
    r, g, b = (int(hexcor[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alfa})"


fig = go.Figure()
for nome, r, cor in [("Sem mudanças", atual, "#9AA3C7"), ("Com a decisão", novo, "#7FE3FF")]:
    if nome == "Com a decisão" and not mudou:
        continue
    s = r["serie"]
    fig.add_trace(go.Scatter(x=list(s["data"]) + list(s["data"])[::-1],
                             y=list(s["p90"]) + list(s["p10"])[::-1], fill="toself", mode="lines",
                             line=dict(width=0), fillcolor=_rgba(cor, 0.18),
                             showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=s["data"], y=s["ocupados"], name=nome, line=dict(color=cor, width=3)))
fig.add_hline(y=atual["capacidade"], line=dict(color=VERMELHO, dash="dash"),
              annotation_text=f"Leitos hoje ({atual['capacidade']})", annotation_position="bottom right")
if mudou and novo["capacidade"] != atual["capacidade"]:
    fig.add_hline(y=novo["capacidade"], line=dict(color=AMARELO, dash="dot"),
                  annotation_text=f"Com extras ({novo['capacidade']})", annotation_position="top right")
fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                  height=380, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"),
                  yaxis_title="pacientes")
st.plotly_chart(fig, width="stretch")
st.caption("Acima da linha vermelha = pacientes esperando leito (ou em leito de outra ala). "
           "A faixa clara mostra a variação entre as 20 simulações.")

# ---------- Confiabilidade ----------
with st.expander("O simulador é confiável?"):
    v = validar(ala)
    if v is None:
        st.write("Esta ala ainda não tem dados reais separados (as AIH não dizem quando o paciente "
                 "estava na UTI), então o simulador usa parâmetros aproximados. Trate como ilustração.")
    else:
        ok = v["p_valor"] > 0.05
        st.write(
            f"Teste com o passado: o simulador foi calibrado só com dados anteriores a "
            f"{v['periodo'].split(' a ')[0]} e simulou o período {v['periodo']}. "
            f"Ocupação média real: **{v['media_real']:.0f}** pacientes; simulada: "
            f"**{v['media_simulada']:.0f}** (diferença de {v['erro_pct']:.1f}%).")
        st.write(
            f"Teste estatístico de Mann-Whitney: p = {v['p_valor']:.2f}. "
            + ("Não há diferença estatística entre o simulado e o real (p > 0,05)."
               if ok else "Há diferença estatística (p ≤ 0,05): use os números com cautela."))

aviso_dados()
