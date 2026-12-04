"""Seção 1 · Situação agora: filtros na página, KPIs e o que fazer agora."""
import pandas as pd
import streamlit as st

from core.confianca import confianca
from core.dados import ALAS, modelo_usado
from core.estilo import (COR_BARRA, barra, cabecalho_secao, esc, html_bloco, kpi, num, pct, rotulo)
from core.regras import LIMITE_ATENCAO, LIMITE_CRITICO, PERFIS, recomendacoes, status

HORIZONTES = [24, 48, 72]


def _filtros() -> dict:
    with st.container(border=True, key="card-filtros"):
        c1, c2, c3 = st.columns([1.1, 2.6, 1.1], gap="large")
        perfil = c1.selectbox("Perfil de acesso", list(PERFIS), key="perfil",
                              help="Define quais alertas aparecem em “O que fazer agora”.")
        alas = c2.pills("Alas", list(ALAS), selection_mode="multi", default=list(ALAS), key="alas")
        horizonte = c3.segmented_control("Horizonte da previsão", HORIZONTES, default=72, key="horizonte",
                                         format_func=lambda h: f"{h} h")
        c1.caption(PERFIS[perfil])
    if not alas:
        st.info("Nenhuma ala selecionada: mostrando todas.", icon=":material/info:")
        alas = list(ALAS)
    return {"perfil": perfil, "alas": alas, "horizonte": horizonte or 72}


def _prev_h(prev: pd.DataFrame, h: int) -> pd.Series:
    return prev[prev["horizonte_h"] == h].iloc[0]


def _ir_para_detalhes(ala: str):
    st.session_state["ala_detalhe"] = ala
    st.toast(f"{ala} selecionada na seção 3 · role até “Análise detalhada”.", icon=":material/south:")


def secao(estado: pd.DataFrame, previsoes: dict, hist: pd.DataFrame) -> dict:
    cabecalho_secao("01 · Situação agora", "Como o hospital está hoje",
                    "Escolha o perfil, as alas e o horizonte da previsão. Os filtros valem para as seções 1 e 2.",
                    ancora="secao-1")
    f = _filtros()
    alas, h = f["alas"], f["horizonte"]
    e = estado[estado["ala"].isin(alas)]

    # ---------- KPIs ----------
    cap_total = int(e["capacidade"].sum())
    ocupados = int(e["ocupados"].sum())
    ocup = ocupados / cap_total
    livres = int((e["capacidade"] - e["ocupados"]).clip(lower=0).sum())

    hh = hist[hist["ala"].isin(alas)]
    ontem = hh[hh["data"] == hh["data"].max() - pd.Timedelta(days=1)]
    var = ""
    if not ontem.empty:
        d_pp = (ocup - ontem["ocupados"].sum() / ontem["capacidade"].sum()) * 100
        classe = "pior" if d_pp > 0.5 else "melhor" if d_pp < -0.5 else "igual"
        seta = "▲" if d_pp > 0.5 else "▼" if d_pp < -0.5 else "="
        var = f' · <span class="delta {classe}">{seta} {num(abs(d_pp))} p.p.</span> vs. ontem'

    livres_h = sum(max(int(round(c * (1 - _prev_h(previsoes[a], h)["previsto"]))), 0)
                   for a, c in zip(e["ala"], e["capacidade"]))
    criticas = [a for a in alas if _prev_h(previsoes[a], h)["previsto"] >= LIMITE_CRITICO
                or float(e.loc[e["ala"] == a, "ocupacao"].iloc[0]) >= LIMITE_CRITICO]
    apertadas = [a for a in alas if a not in criticas
                 and max(float(_prev_h(previsoes[a], h)["previsto"]),
                         float(e.loc[e["ala"] == a, "ocupacao"].iloc[0])) >= LIMITE_ATENCAO]
    acima = int(e["acima_permanencia"].sum())
    eletivas = int(e["eletivas_amanha"].sum())
    recs = recomendacoes(estado, previsoes)
    falta = [r["ala"] for r in recs if r["tipo"] == "eletivas" and r["prioridade"] == 2 and r["ala"] in alas]

    st.write("")
    k = st.columns(5)
    kpi(k[0], "Taxa de ocupação", pct(ocup), rodape=f"<b>{num(ocupados)}</b> de {num(cap_total)} leitos{var}",
        status=status(ocup), extra_html=barra(ocup, COR_BARRA[status(ocup)]))
    kpi(k[1], "Leitos livres agora", num(livres), f"de {num(cap_total)}",
        rodape=f"em {h} h: <b>~{num(livres_h)}</b> livres")
    kpi(k[2], f"Alas críticas em {h} h", num(len(criticas)), f"de {len(alas)}",
        rodape=(esc(", ".join(criticas)) if criticas else
                f"{len(apertadas)} {'apertada' if len(apertadas) == 1 else 'apertadas'} (≥ 85%)"),
        status="vermelho" if criticas else "amarelo" if apertadas else None)
    kpi(k[3], "Acima do tempo esperado", num(acima), "pacientes", rodape="levar ao round multiprofissional",
        status="amarelo" if acima >= 10 else None)
    kpi(k[4], "Eletivas amanhã", num(eletivas), "cirurgias",
        rodape=(f"faltam leitos em <b>{esc(', '.join(falta))}</b>" if falta else "há leito previsto para todas"),
        status="amarelo" if falta else None)

    # ---------- O que fazer agora ----------
    rotulo("O que fazer agora")
    meus = [r for r in recs if f["perfil"] in r["perfis"] and r["ala"] in alas]
    if f["perfil"] == "Direção":
        meus = [r for r in meus if r["prioridade"] <= 2]
    if not meus:
        st.markdown('<div class="tudo-ok">✓ Nenhuma ação necessária nas próximas 72 h para este perfil</div>',
                    unsafe_allow_html=True)
    cap = dict(zip(estado["ala"], estado["capacidade"]))
    for i, r in enumerate(meus):
        p = previsoes[r["ala"]]
        linha_h = p[p["horizonte_h"] == max(r["horizonte_h"], 24)].iloc[0]
        c = confianca(r["ala"], modelo_usado(r["ala"]), int(linha_h["horizonte_h"]), cap[r["ala"]],
                      linha_h["lim_inf"], linha_h["lim_sup"])
        erro = f"<br>erro típico ±{c['erro_leitos']} leitos" if c["erro_leitos"] else ""
        if r["tipo"] == "permanencia":  # contagem de hoje, não é previsão
            c = {"bolinhas": "", "rotulo": "Dado de hoje"}
            erro = "<br>não é previsão"
        icone = {1: "!", 2: "!", 3: "i"}[r["prioridade"]]
        col_a, col_b = st.columns([5, 1], vertical_alignment="center")
        col_a.markdown(html_bloco(f"""<div class="alerta p{r['prioridade']}"><div class="icone">{icone}</div>
              <div class="texto"><div class="onde">{esc(r['alerta'])}</div>
              <div class="acao">→ <b>{esc(r['acao'])}</b></div></div>
              <div class="conf"><span class="dots">{c['bolinhas']}</span> {c['rotulo']}{erro}</div></div>"""),
                       unsafe_allow_html=True)
        col_b.button("Analisar", key=f"alerta_{i}", icon=":material/south:", icon_position="right",
                     width="stretch", on_click=_ir_para_detalhes, args=(r["ala"],))
    return f
