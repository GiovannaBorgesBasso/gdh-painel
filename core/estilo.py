"""Identidade visual: paleta, CSS da página única, componentes HTML e tema dos gráficos.

Regra de cor (vale para todo o painel):
- Verde hospitalar, verde-escuro e cinzas = marca, estrutura e dados "neutros".
- Âmbar / vermelho = SOMENTE status de ocupação (apertado / lotando) e alertas.
  "Tem vaga" fica neutro de propósito: se algo está em âmbar ou vermelho, pede atenção.
"""
from __future__ import annotations

import html

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------- Paleta ----------
CREME = "#F8F2E4"
VERDE_HC = "#3A8B74"          # identidade (cruz, botões, séries principais)
VERDE_ESCURO = "#2C6E5C"      # texto verde pequeno (contraste 5:1 no creme)
VERDE_CLARO = "#A9CDBF"
SALVIA = "#DDEBE4"
TINTA = "#1E2B2F"             # texto principal
CINZA = "#5E6B66"             # texto secundário
CINZA_CLARO = "#AEB8B3"
BORDA = "#DCE5E1"
CARTAO = "#FFFFFF"

# Status (Kanban de leitos do SUS), em tons sóbrios
VERDE_ST, AMARELO, VERMELHO = "#2E7D4F", "#B7791F", "#B3261E"
FUNDO_STATUS = {"verde": "#EEF3F0", "amarelo": "#FBF1E1", "vermelho": "#FBE7E5"}
COR_STATUS = {"verde": VERDE_ST, "amarelo": AMARELO, "vermelho": VERMELHO}
# Barras e destaques: "tem vaga" não chama atenção, usa a cor da marca
COR_BARRA = {"verde": VERDE_HC, "amarelo": AMARELO, "vermelho": VERMELHO}

# Cores das alas na série histórica (categóricas, sem verde/âmbar/vermelho de status)
CORES_ALAS = ["#3A8B74", "#24505C", "#8FB8A8", "#6C7A96", "#A97E9E", "#B9A67A"]

FONTE = "'Plus Jakarta Sans', 'Segoe UI', system-ui, sans-serif"


# ---------- Números no padrão brasileiro ----------
def num(v: float, casas: int = 0) -> str:
    """1234.5 -> '1.234,5'"""
    s = f"{v:,.{casas}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def pct(v: float, casas: int = 0) -> str:
    """0.853 -> '85%'; com casas=1 -> '85,3%'"""
    return f"{num(v * 100, casas)}%"


def esc(texto) -> str:
    return html.escape(str(texto))


# ---------- CSS ----------
CSS = f"""
<style>
/* ===== Base: tira o "chrome" do Streamlit para a capa encostar no topo ===== */
header[data-testid="stHeader"] {{ background: transparent; height: 0; min-height: 0; }}
[data-testid="stDecoration"], footer {{ display: none !important; }}
[data-testid="stMain"], section.main, [data-testid="stAppViewContainer"] {{ scroll-behavior: smooth; }}
[data-testid="stMain"] {{ overflow-x: hidden; }}
.block-container, [data-testid="stMainBlockContainer"] {{
    padding-top: 0 !important; padding-bottom: 4rem; max-width: 1240px; }}
.stMarkdown a {{ color: {VERDE_ESCURO}; }}

/* ===== Capa (100vh, sangrando até as bordas) ===== */
.hero {{ position: relative; box-sizing: border-box; min-height: 100vh; width: 100vw;
         margin-left: calc(50% - 50vw); display: flex; flex-direction: column; align-items: center;
         justify-content: center; text-align: center; padding: 4vh 5vw 9vh; background: {CREME}; }}
.hero > * {{ animation: surgir 0.9s cubic-bezier(.2,.7,.2,1) both; }}
.hero .olho {{ font-size: 0.8rem; font-weight: 700; letter-spacing: 0.16em; text-transform: uppercase;
               color: {VERDE_ESCURO}; }}
.hero .colagem {{ width: min(1180px, 100%); height: auto; max-height: 54vh; margin: 1.6vh 0 1vh;
                  animation-delay: .1s; }}
.hero .titulo {{ font-size: clamp(2rem, 4.4vw, 3.7rem); font-weight: 800; line-height: 1.05;
                 letter-spacing: -0.035em; color: {TINTA}; animation-delay: .25s; }}
.hero .titulo span {{ color: {VERDE_HC}; }}
.hero .sub {{ max-width: 720px; font-size: clamp(1rem, 1.25vw, 1.15rem); color: {CINZA}; line-height: 1.55;
              margin: 1.4vh 0 2.6vh; animation-delay: .35s; }}
.hero .acoes {{ animation-delay: .45s; }}
.btn-ancora, .btn-ancora:visited {{ display: inline-flex; align-items: center; gap: 10px; background: {VERDE_HC};
    color: #fff !important; text-decoration: none !important; font-weight: 700; font-size: 1.02rem;
    padding: 14px 28px; border-radius: 999px; box-shadow: 0 8px 24px rgba(58,139,116,.28);
    transition: transform .2s ease, background .2s ease; }}
.btn-ancora:hover {{ background: #2F7663; transform: translateY(-2px); }}
.btn-ancora .seta {{ display: inline-block; animation: quicar 1.8s ease-in-out infinite; }}
.hero .rodape-capa {{ position: absolute; bottom: 2.6vh; left: 0; right: 0; font-size: 0.78rem; color: {CINZA};
                      animation-delay: .6s; }}
@keyframes quicar {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(4px); }} }}

/* ===== Seções ===== */
.sec-cab {{ padding-top: 7.5rem; margin-bottom: 1.8rem; scroll-margin-top: 0.5rem; }}
.sec-num {{ display: flex; align-items: center; gap: 14px; font-size: 0.8rem; font-weight: 700;
            letter-spacing: 0.14em; text-transform: uppercase; color: {VERDE_ESCURO}; }}
.sec-num::after {{ content: ""; flex: 1; height: 1px; background: {BORDA}; }}
.sec-titulo {{ font-size: clamp(1.7rem, 2.7vw, 2.5rem); font-weight: 800; letter-spacing: -0.03em;
               color: {TINTA}; margin-top: 0.7rem; line-height: 1.1; }}
.sec-desc {{ color: {CINZA}; max-width: 780px; margin-top: 0.5rem; line-height: 1.55; }}
.sub-titulo {{ font-size: 1.15rem; font-weight: 700; color: {TINTA}; margin: 2.6rem 0 0.2rem; }}
.sub-desc {{ color: {CINZA}; font-size: 0.92rem; margin-bottom: 0.8rem; }}
.rotulo-bloco {{ font-size: 0.72rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase;
                 color: {CINZA}; margin: 1.6rem 0 0.6rem; }}

/* Cartões brancos: st.container(border=True, key="card-...") */
[class*="st-key-card-"] {{ background: {CARTAO}; border: 1px solid {BORDA} !important; border-radius: 16px;
                           padding: 6px 8px; box-shadow: 0 2px 10px rgba(30,43,47,0.04); }}
.card-titulo {{ font-weight: 700; color: {TINTA}; font-size: 1rem; }}
.card-desc {{ color: {CINZA}; font-size: 0.85rem; margin-top: 2px; }}

/* Barra de filtros */
[class*="st-key-card-filtros"] {{ padding: 4px 10px; }}
[class*="st-key-card-filtros"] label p {{ font-weight: 600; font-size: 0.8rem; color: {CINZA}; }}

/* ===== Animações de entrada ===== */
@keyframes surgir {{ from {{ opacity: 0; transform: translateY(26px); }} to {{ opacity: 1; transform: none; }} }}
.sec-cab, .kpi, [class*="st-key-card-"], .alerta, .tudo-ok {{ animation: surgir 0.7s ease both; }}
/* Navegadores com animação por rolagem (Chrome/Edge): cada bloco surge ao entrar na tela */
@supports (animation-timeline: view()) {{
  .sec-cab, .kpi, [class*="st-key-card-"], .alerta, .tudo-ok {{
      animation: surgir linear both; animation-timeline: view(); animation-range: entry 0% entry 55%; }}
}}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; scroll-behavior: auto !important; }}
}}

/* ===== Pílula de status: sempre cor + palavra ===== */
.pilula {{ display: inline-flex; align-items: center; gap: 6px; font-size: 0.75rem; font-weight: 600;
           border-radius: 999px; padding: 2px 9px; white-space: nowrap; }}
.pilula::before {{ content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }}
.pilula.verde {{ color: {CINZA}; background: #EEF1EF; }}
.pilula.amarelo {{ color: #8A5A12; background: {FUNDO_STATUS['amarelo']}; }}
.pilula.vermelho {{ color: {VERMELHO}; background: {FUNDO_STATUS['vermelho']}; }}

/* ===== KPIs ===== */
.kpi {{ background: {CARTAO}; border: 1px solid {BORDA}; border-radius: 16px; padding: 18px 20px 16px;
        box-shadow: 0 2px 10px rgba(30,43,47,0.04); min-height: 168px; box-sizing: border-box; }}
.kpi.amarelo, .kpi.vermelho {{ box-shadow: inset 0 4px 0 var(--cor), 0 2px 10px rgba(30,43,47,0.04); }}
.kpi.amarelo {{ --cor: {AMARELO}; }} .kpi.vermelho {{ --cor: {VERMELHO}; }}
.kpi .rotulo {{ display: block; font-size: 0.84rem; color: {CINZA}; font-weight: 600; white-space: nowrap;
                overflow: hidden; text-overflow: ellipsis; }}
.kpi .valor {{ font-size: 2.2rem; font-weight: 800; color: {TINTA}; line-height: 1.1; margin-top: 8px;
               letter-spacing: -0.03em; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.kpi .valor small {{ font-size: 0.92rem; font-weight: 500; color: {CINZA}; letter-spacing: 0; }}
.kpi .rodape {{ font-size: 0.8rem; color: {CINZA}; margin-top: 8px; line-height: 1.6; }}
.kpi .rodape b {{ color: {TINTA}; font-weight: 600; }}
.kpi .rodape .pilula {{ margin-right: 6px; }}
.barra {{ height: 6px; background: #EDF1EF; border-radius: 99px; margin-top: 10px; overflow: hidden; }}
.barra span {{ display: block; height: 100%; border-radius: 99px; }}
.delta.melhor {{ color: {VERDE_ST}; font-weight: 600; }} .delta.pior {{ color: {VERMELHO}; font-weight: 600; }}
.delta.igual {{ color: {CINZA}; }}

/* ===== Alertas "o que fazer agora" ===== */
.alerta {{ display: flex; gap: 14px; align-items: center; background: {CARTAO}; border: 1px solid {BORDA};
           border-left: 4px solid var(--cor); border-radius: 12px; padding: 12px 16px; }}
.alerta.p1 {{ --cor: {VERMELHO}; }} .alerta.p2 {{ --cor: {AMARELO}; }} .alerta.p3 {{ --cor: {VERDE_HC}; }}
.alerta .icone {{ flex: 0 0 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
                  font-weight: 700; color: #fff; background: var(--cor); }}
.alerta .texto {{ flex: 1; min-width: 0; }}
.alerta .onde {{ font-size: 1rem; font-weight: 700; color: {TINTA}; }}
.alerta .acao {{ font-size: 0.9rem; color: {CINZA}; margin-top: 2px; }}
.alerta .acao b {{ color: {VERDE_ESCURO}; font-weight: 600; }}
.conf {{ text-align: right; font-size: 0.78rem; color: {CINZA}; line-height: 1.35; white-space: nowrap; }}
.conf .dots {{ letter-spacing: 2px; color: {VERDE_ESCURO}; }}
.tudo-ok {{ display: flex; align-items: center; gap: 10px; background: {SALVIA}; border: 1px solid #C9DED4;
            border-radius: 12px; padding: 13px 16px; color: {VERDE_ESCURO}; font-weight: 700; }}

/* ===== Previsão: manchete e decisões ===== */
.manchete .frase {{ font-size: 1.25rem; font-weight: 700; color: {TINTA}; margin-top: 8px; }}
.manchete .detalhe {{ font-size: 0.9rem; color: {CINZA}; margin-top: 4px; line-height: 1.5; }}
.decisao {{ background: #FBFAF6; border: 1px solid {BORDA}; border-left: 4px solid var(--cor);
            border-radius: 12px; padding: 11px 16px; margin: 0.6rem 0; }}
.decisao.urgente {{ --cor: {VERMELHO}; }} .decisao.atencao {{ --cor: {AMARELO}; }} .decisao.info {{ --cor: {VERDE_HC}; }}
.decisao-titulo {{ font-weight: 700; color: {TINTA}; }}
.decisao-motivo {{ font-size: 0.88rem; color: {CINZA}; margin-top: 2px; }}
.decisao ul {{ margin: 0.35rem 0 0 1.1rem; padding: 0; font-size: 0.88rem; }}

/* ===== Miudezas ===== */
.legenda {{ display: flex; gap: 14px; flex-wrap: wrap; align-items: center; font-size: 0.78rem; color: {CINZA};
            margin-top: 0.4rem; }}
.rodape-dados {{ font-size: 0.78rem; color: {CINZA}; border-top: 1px solid {BORDA}; margin-top: 6rem;
                 padding-top: 1rem; display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }}
[data-baseweb="tab-list"] {{ gap: 6px; }}
button[data-baseweb="tab"] {{ font-weight: 600; }}
.indice a {{ display: block; padding: 6px 0; text-decoration: none; color: {TINTA}; font-weight: 500; }}
.indice a span {{ color: {VERDE_ESCURO}; font-weight: 700; margin-right: 8px; }}
</style>
"""


def aplicar_estilo():
    st.markdown(CSS, unsafe_allow_html=True)


# ---------- Componentes ----------
def cabecalho_secao(numero: str, titulo: str, descricao: str = "", ancora: str = ""):
    st.markdown(f"""<div class="sec-cab" id="{ancora}"><div class="sec-num">{esc(numero)}</div>
                    <div class="sec-titulo">{esc(titulo)}</div>
                    <div class="sec-desc">{descricao}</div></div>""", unsafe_allow_html=True)


def subtitulo(titulo: str, descricao: str = ""):
    desc = f'<div class="sub-desc">{descricao}</div>' if descricao else ""
    st.markdown(f'<div class="sub-titulo">{esc(titulo)}</div>{desc}', unsafe_allow_html=True)


def rotulo(texto: str, alvo=st):
    alvo.markdown(f'<div class="rotulo-bloco">{esc(texto)}</div>', unsafe_allow_html=True)


def titulo_card(titulo: str, descricao: str = ""):
    desc = f'<div class="card-desc">{descricao}</div>' if descricao else ""
    st.markdown(f'<div class="card-titulo">{esc(titulo)}</div>{desc}', unsafe_allow_html=True)


def pilula(cor: str, texto: str | None = None) -> str:
    from core.regras import ROTULOS
    return f'<span class="pilula {cor}">{esc(texto or ROTULOS[cor])}</span>'


def barra(fracao: float, cor: str = VERDE_HC) -> str:
    largura = max(0.0, min(fracao, 1.0)) * 100
    return f'<div class="barra"><span style="width:{largura:.0f}%;background:{cor}"></span></div>'


def kpi(alvo, rotulo_: str, valor: str, unidade: str = "", rodape: str = "",
        status: str | None = None, extra_html: str = ""):
    """Card de KPI. `status` ("verde"/"amarelo"/"vermelho") só quando o número indica criticidade."""
    pil = pilula(status) if status else ""
    classe = status if status in ("amarelo", "vermelho") else ""
    unidade_html = f"<small> {esc(unidade)}</small>" if unidade else ""
    alvo.markdown(f"""<div class="kpi {classe}"><span class="rotulo" title="{esc(rotulo_)}">{esc(rotulo_)}</span>
                      <div class="valor">{valor}{unidade_html}</div>{extra_html}
                      <div class="rodape">{pil}{rodape}</div></div>""", unsafe_allow_html=True)


def legenda_status():
    from core.regras import LIMITE_ATENCAO, LIMITE_CRITICO
    st.markdown(f"""<div class="legenda">{pilula('verde')} abaixo de {pct(LIMITE_ATENCAO)} ocupado
                    {pilula('amarelo')} de {pct(LIMITE_ATENCAO)} a {pct(LIMITE_CRITICO)}
                    {pilula('vermelho')} {pct(LIMITE_CRITICO)} ou mais</div>""",
                unsafe_allow_html=True)


def texto_fonte_dados() -> str:
    from core.dados import data_referencia, usa_dados_reais

    if usa_dados_reais():
        return (f"Dados reais do HC-UFG (internações do DATASUS) até {data_referencia():%d/%m/%Y}, "
                "tratado aqui como “hoje”. UTI, altas previstas e cirurgias eletivas ainda são simuladas.")
    return "Protótipo com dados sintéticos. Os números não representam o HC-UFG."


def cor_status(ocupacao: float) -> str:
    from core.regras import status
    return COR_STATUS[status(ocupacao)]


# ---------- Tema dos gráficos (Plotly) ----------
pio.templates["hcufg"] = go.layout.Template(layout=dict(
    font=dict(family=FONTE, size=13, color=TINTA),
    separators=",.",                      # vírgula decimal, ponto de milhar
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    colorway=CORES_ALAS,
    margin=dict(l=8, r=8, t=8, b=8),
    modebar=dict(bgcolor="rgba(0,0,0,0)", color=CINZA_CLARO, activecolor=VERDE_HC),
    hoverlabel=dict(bgcolor=CARTAO, bordercolor=BORDA, font=dict(family=FONTE, size=13, color=TINTA)),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                bgcolor="rgba(0,0,0,0)", font=dict(size=12, color=CINZA)),
    xaxis=dict(automargin=True, showgrid=False, showline=True, linecolor=BORDA, ticks="outside", tickcolor=BORDA,
               tickfont=dict(color=CINZA, size=12), zeroline=False),
    yaxis=dict(automargin=True, showgrid=True, gridcolor="#EDF1EF", gridwidth=1, zeroline=False, showline=False,
               tickfont=dict(color=CINZA, size=12), title=dict(font=dict(color=CINZA, size=12))),
))
pio.templates.default = "hcufg"

CONFIG_GRAFICO = {"displaylogo": False, "locale": "pt-BR",
                  "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "toggleSpikelines"]}


def linha_limite(fig, y: float, texto: str, cor: str):
    """Linha de referência discreta, com rótulo à direita (fora da área dos dados)."""
    fig.add_hline(y=y, line=dict(color=cor, width=1, dash="dot"), layer="below",
                  annotation=dict(text=texto, font=dict(size=11, color=cor), xanchor="left"),
                  annotation_position="right")


def html_bloco(texto: str) -> str:
    """Remove indentação e linhas em branco de um trecho HTML/SVG.

    O st.markdown interpreta linhas recuadas em 4 espaços como bloco de código e
    encerra o bloco HTML numa linha em branco; compactar evita os dois problemas."""
    return "\n".join(linha.strip() for linha in texto.splitlines() if linha.strip())
