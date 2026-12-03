"""
Tela inicial: o que precisa ser feito agora, para quem está acessando.

Regra de design: nada aqui exige interpretar gráfico. Cada alerta diz
ONDE + O QUÊ + QUANDO + O QUE FAZER, com o nível de confiança da previsão.
Gráficos e explicações ficam na tela de detalhes de cada decisão.
"""
import streamlit as st

from core.confianca import confianca
from core.dados import ALAS, data_referencia, estado_atual, modelo_usado, prever
from core.estilo import aplicar_estilo, aviso_dados, cor_status
from core.regras import LIMITE_CRITICO, PERFIS, recomendacoes, status

st.set_page_config(page_title="Leitos HC-UFG", page_icon="🏥", layout="wide")
aplicar_estilo()


@st.cache_data(show_spinner="Calculando previsões...")
def carregar():
    estado = estado_atual()
    previsoes = {ala: prever(ala) for ala in ALAS}
    return estado, previsoes


estado, previsoes = carregar()
recs = recomendacoes(estado, previsoes)
cap = dict(zip(estado["ala"], estado["capacidade"]))

# ---------- Quem está acessando ----------
with st.sidebar:
    perfil = st.selectbox("Quem está acessando?", list(PERFIS), key="perfil")
    st.caption(PERFIS[perfil])
    ala_chefia = None
    if perfil == "Chefia de ala":
        ala_chefia = st.selectbox("Sua ala", list(ALAS), key="ala_chefia")

meus = [r for r in recs if perfil in r["perfis"]]
if ala_chefia:
    meus = [r for r in meus if r["ala"] == ala_chefia]
if perfil == "Direção":
    meus = [r for r in meus if r["prioridade"] <= 2]

st.title("Leitos HC-UFG")
st.caption(f"Situação em {data_referencia():%d/%m/%Y} · visão: {perfil}"
           + (f" · {ala_chefia}" if ala_chefia else ""))


def abrir_detalhes(ala: str):
    st.session_state["ala_detalhe"] = ala
    st.switch_page("pages/1_Previsão.py")


# ---------- 1. Alertas: o que fazer agora ----------
st.markdown('<div class="secao">O que fazer agora</div>', unsafe_allow_html=True)
if not meus:
    st.markdown('<div class="tudo-ok">✓ Nenhuma ação necessária nas próximas 72 h</div>',
                unsafe_allow_html=True)

for i, r in enumerate(meus):
    p = previsoes[r["ala"]]
    linha_h = p[p["horizonte_h"] == max(r["horizonte_h"], 24)].iloc[0]
    c = confianca(r["ala"], modelo_usado(r["ala"]), int(linha_h["horizonte_h"]), cap[r["ala"]],
                  linha_h["lim_inf"], linha_h["lim_sup"])
    erro = f"<br>erro típico ±{c['erro_leitos']} leitos" if c["erro_leitos"] else ""
    if r["tipo"] == "permanencia":  # contagem de hoje, não é previsão
        c = {"nivel": "alta", "bolinhas": "", "rotulo": "Dado de hoje"}
        erro = "<br>não é previsão"
    icone = {1: "!", 2: "!", 3: "i"}[r["prioridade"]]
    col_alerta, col_botao = st.columns([6, 1], vertical_alignment="center")
    col_alerta.markdown(
        f"""<div class="alerta p{r['prioridade']}">
              <div class="icone">{icone}</div>
              <div class="texto">
                <div class="onde">{r['alerta']}</div>
                <div class="acao">→ <b>{r['acao']}</b></div>
              </div>
              <div class="conf {c['nivel']}"><span class="dots">{c['bolinhas']}</span><br>
                   {c['rotulo']}{erro}</div>
            </div>""",
        unsafe_allow_html=True,
    )
    if col_botao.button("Ver detalhes ›", key=f"det{i}", width="stretch"):
        abrir_detalhes(r["ala"])

# ---------- 2. Números do hospital ----------
alas_vis = [ala_chefia] if ala_chefia else list(estado["ala"])
e = estado[estado["ala"].isin(alas_vis)]
livres = int((e["capacidade"] - e["ocupados"]).clip(lower=0).sum())
em_risco = sum(1 for a in alas_vis if previsoes[a]["previsto"].max() >= LIMITE_CRITICO
               or float(e.loc[e["ala"] == a, "ocupacao"].iloc[0]) >= LIMITE_CRITICO)
acima = int(e["acima_permanencia"].sum())
eletivas = int(e["eletivas_amanha"].sum())


def kpi(col, rotulo, numero, sub="", classe="", selo=""):
    selo_html = f'<div class="selo">{selo}</div>' if selo else ""
    col.markdown(f"""<div class="kpi {classe}"><div class="rotulo">{rotulo}</div>
                     <div class="numero">{numero}<small>{sub}</small></div>{selo_html}</div>""",
                 unsafe_allow_html=True)


st.markdown('<div class="secao">Agora</div>', unsafe_allow_html=True)
k1, k2, k3, k4 = st.columns(4)
kpi(k1, "Leitos livres", livres, f" de {int(e['capacidade'].sum())}")
kpi(k2, "Alas em risco (72 h)", em_risco, "", "ruim" if em_risco else "bom", "!" if em_risco else "✓")
kpi(k3, "Acima do tempo esperado", acima, "", "medio" if acima >= 10 else "", "!" if acima >= 10 else "")
falta = any(r["tipo"] == "eletivas" and r["prioridade"] == 2 for r in recs)
kpi(k4, "Cirurgias eletivas amanhã", eletivas, "", "ruim" if falta else "bom", "!" if falta else "✓")

# ---------- 3. Cada ala: leitos livres agora e nos próximos dias ----------
def _livres_txt(n: int) -> str:
    return str(n) if n >= 0 else f"+{-n}"


st.markdown('<div class="secao">Leitos livres por ala</div>', unsafe_allow_html=True)
cols = st.columns(len(alas_vis))
for col, ala in zip(cols, alas_vis):
    linha = e[e["ala"] == ala].iloc[0]
    p = previsoes[ala]
    livres_ala = int(linha["capacidade"] - linha["ocupados"])
    numero_ala = (f"{livres_ala}<small> livres de {int(linha['capacidade'])}</small>" if livres_ala >= 0
                  else f"+{-livres_ala}<small> acima dos {int(linha['capacidade'])} leitos</small>")
    pior = max(linha["ocupacao"], p["previsto"].max())
    classe = {"verde": "bom", "amarelo": "medio", "vermelho": "ruim"}[status(pior)]
    selo = "✓" if classe == "bom" else "!"
    # Uma linha só: para onde vai e o pior momento dos próximos 3 dias.
    # Os valores dia a dia ficam na tela de detalhes.
    livres_prev = [int(round(linha["capacidade"] * (1 - o))) for o in p["previsto"]]
    i_pior = min(range(len(livres_prev)), key=lambda i: livres_prev[i])
    pior_n, pior_h = livres_prev[i_pior], int(p["horizonte_h"].iloc[i_pior])
    seta = "↘" if livres_prev[-1] < livres_ala - 1 else "↗" if livres_prev[-1] > livres_ala + 1 else "→"
    pior_txt = f"{pior_n} livres" if pior_n >= 0 else f"+{-pior_n} acima"
    horas = (f'<span class="seta">{seta}</span> mínimo de '
             f'<b style="color:{cor_status(float(p["previsto"].max()))}">{pior_txt}</b> em {pior_h} h')
    col.markdown(f"""<div class="kpi {classe}"><div class="rotulo">{ala}</div>
                     <div class="numero">{numero_ala}</div>
                     <div class="tendencia">{horas}</div><div class="selo">{selo}</div></div>""",
                 unsafe_allow_html=True)
    if col.button("Detalhes ›", key=f"ala_{ala}", width="stretch"):
        abrir_detalhes(ala)

st.caption("Cores: verde = tem vaga · amarelo = apertado, poucos leitos livres (mais de 85% ocupado) · "
           "vermelho = lotando, praticamente sem vaga (mais de 95% ocupado). "
           "A linha de baixo de cada ala mostra a tendência e o menor número de leitos livres previsto para os próximos 3 dias; \"+N\" = pacientes acima da capacidade oficial.")
aviso_dados()
