"""Simulador 'e se...?': testa uma ação antes de aplicá-la no hospital."""
import streamlit as st

from core.dados import ALAS
from core.estilo import aplicar_estilo, aviso_dados
from core.simulacao import simular

st.set_page_config(page_title="Simulador", page_icon="🧪", layout="wide")
aplicar_estilo()

st.title("E se...?")
st.caption("Teste uma mudança e compare com o cenário atual. Simulação de 30 dias.")
aviso_dados()

lista = list(ALAS)
padrao = st.session_state.get("ala_detalhe", lista[0])
ala = st.selectbox("Ala", lista, index=lista.index(padrao) if padrao in lista else 0)
cap, chegadas, perm = ALAS[ala]

c1, c2, c3 = st.columns(3)
extras = c1.slider("Abrir leitos extras", 0, 10, 0)
reducao = c2.slider("Reduzir tempo de internação (%)", 0, 30, 0,
                    help="Ex.: altas antes do meio-dia, agilizar exames.")
demanda = c3.slider("Aumento de demanda (%)", 0, 40, 0,
                    help="Ex.: surto de dengue, período de inverno.")


@st.cache_data(show_spinner=False)
def rodar(cap, chegadas, perm):
    return simular(cap, chegadas, perm)


if st.button("Simular", type="primary"):
    with st.spinner("Simulando..."):
        base = rodar(cap, chegadas, perm)
        cen = rodar(cap + extras, chegadas * (1 + demanda / 100), perm * (1 - reducao / 100))

    st.subheader("Resultado")
    m1, m2, m3 = st.columns(3)
    m1.metric("Pacientes que esperaram leito", f"{cen['pct_esperou']:.0%}",
              f"{(cen['pct_esperou'] - base['pct_esperou']) * 100:+.0f} p.p.", delta_color="inverse")
    m2.metric("Espera média", f"{cen['espera_media_h']:.1f} h",
              f"{cen['espera_media_h'] - base['espera_media_h']:+.1f} h", delta_color="inverse")
    m3.metric("Horas com a ala lotada (30 dias)", f"{cen['horas_lotado']:.0f} h",
              f"{cen['horas_lotado'] - base['horas_lotado']:+.0f} h", delta_color="inverse")

    dif = base["espera_media_h"] - cen["espera_media_h"]
    if dif > 0.5:
        st.success(f"Essa mudança reduziria a espera média em {dif:.1f} h por paciente.")
    elif dif < -0.5:
        st.error(f"Nesse cenário a espera média aumentaria {-dif:.1f} h por paciente.")
    else:
        st.info("Pouca diferença em relação ao cenário atual.")
    st.caption(f"Cenário atual: {cap} leitos, {chegadas:.1f} chegadas/dia, "
               f"{perm:.1f} dias de internação em média.")
else:
    st.caption("Ajuste os controles e clique em Simular.")
