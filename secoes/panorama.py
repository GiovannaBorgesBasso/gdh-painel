"""Seção 2 · Panorama por ala: comparativo agora × previsão, distribuição dos leitos e tabela 72 h."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.estilo import (CINZA, CINZA_CLARO, COR_BARRA, COR_STATUS, CONFIG_GRAFICO,
                         FUNDO_STATUS, SALVIA, TINTA, VERDE_HC, VERMELHO, cabecalho_secao, legenda_status,
                         num, pct, titulo_card)
from core.regras import LIMITE_ATENCAO, LIMITE_CRITICO, status


def _grafico_comparativo(e: pd.DataFrame, previsoes: dict, h: int):
    linhas = []
    for _, r in e.iterrows():
        p = previsoes[r["ala"]]
        ph = p[p["horizonte_h"] == h].iloc[0]
        linhas.append({"ala": r["ala"], "agora": float(r["ocupacao"]), "prev": float(ph["previsto"]),
                       "inf": float(ph["lim_inf"]), "sup": float(ph["lim_sup"]), "cap": int(r["capacidade"])})
    d = pd.DataFrame(linhas).sort_values("prev")
    x_min = min(0.3, d[["agora", "inf"]].min().min() - 0.05)
    x_max = max(1.08, d[["agora", "sup"]].max().max() + 0.05)

    fig = go.Figure()
    # faixas de atenção (só contorno de fundo; o texto diz o que significam)
    fig.add_vrect(x0=LIMITE_ATENCAO, x1=LIMITE_CRITICO, fillcolor=FUNDO_STATUS["amarelo"], line_width=0,
                  layer="below")
    fig.add_vrect(x0=LIMITE_CRITICO, x1=x_max, fillcolor=FUNDO_STATUS["vermelho"], line_width=0, layer="below")
    for x, texto, cor in [((LIMITE_ATENCAO + LIMITE_CRITICO) / 2, "Apertado", "#8A5A12"),
                          ((LIMITE_CRITICO + x_max) / 2, "Lotando", VERMELHO)]:
        fig.add_annotation(x=x, y=1, yref="paper", yanchor="bottom", text=texto, showarrow=False,
                           font=dict(size=11, color=cor))
    for _, r in d.iterrows():  # haste entre agora e previsto
        fig.add_shape(type="line", x0=r["agora"], x1=r["prev"], y0=r["ala"], y1=r["ala"],
                      line=dict(color=CINZA_CLARO, width=3), layer="below")
    fig.add_trace(go.Scatter(
        x=d["agora"], y=d["ala"], mode="markers", name="Agora",
        marker=dict(size=13, color="#FFFFFF", line=dict(color=CINZA, width=2.5)),
        customdata=(d["agora"] * d["cap"]).round(), hovertemplate="<b>%{y}</b><br>Agora: %{x:.0%} · %{customdata:,.0f} leitos ocupados<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=d["prev"], y=d["ala"], mode="markers", name=f"Previsto em {h} h",
        marker=dict(size=15, color=[COR_BARRA[status(v)] for v in d["prev"]], line=dict(color="#FFFFFF", width=1.5)),
        error_x=dict(type="data", symmetric=False, array=d["sup"] - d["prev"], arrayminus=d["prev"] - d["inf"],
                     color=CINZA_CLARO, thickness=1.5, width=6),
        customdata=list(zip(d["inf"], d["sup"])),
        hovertemplate=(f"<b>%{{y}}</b><br>Previsto em {h} h: %{{x:.0%}}"
                       "<br>Faixa provável: %{customdata[0]:.0%} a %{customdata[1]:.0%}<extra></extra>")))
    fig.update_layout(height=90 + 62 * len(d), margin=dict(l=8, r=16, t=40, b=8), hovermode="closest",
                      xaxis=dict(tickformat=".0%", range=[x_min, x_max], showgrid=True, gridcolor="#EDF1EF"),
                      yaxis=dict(showgrid=False, tickfont=dict(size=13, color=TINTA)),
                      legend=dict(y=1.12))
    st.plotly_chart(fig, width="stretch", theme=None, config={**CONFIG_GRAFICO, "displayModeBar": False})


def _grafico_distribuicao(e: pd.DataFrame):
    d = e.sort_values("capacidade").copy()
    ocup_dentro = d[["ocupados", "capacidade"]].min(axis=1)
    livres = (d["capacidade"] - d["ocupados"]).clip(lower=0)
    excesso = (d["ocupados"] - d["capacidade"]).clip(lower=0)
    fig = go.Figure()
    fig.add_trace(go.Bar(y=d["ala"], x=ocup_dentro, name="Ocupados", orientation="h", marker_color=VERDE_HC,
                         text=[num(v) for v in ocup_dentro], textposition="inside", insidetextanchor="start",
                         textfont=dict(color="#FFFFFF"), customdata=d["ocupacao"],
                         hovertemplate="<b>%{y}</b><br>%{x:,.0f} ocupados (%{customdata:.0%})<extra></extra>"))
    fig.add_trace(go.Bar(y=d["ala"], x=livres, name="Livres", orientation="h", marker_color=SALVIA,
                         marker_line=dict(color="#C9DED4", width=1),
                         text=[num(v) if v else "" for v in livres], textposition="inside",
                         insidetextanchor="start", textfont=dict(color=TINTA),
                         hovertemplate="<b>%{y}</b><br>%{x:,.0f} leitos livres<extra></extra>"))
    if excesso.sum() > 0:
        fig.add_trace(go.Bar(y=d["ala"], x=excesso, name="Acima da capacidade", orientation="h",
                             marker=dict(color=VERMELHO, pattern=dict(shape="/", fgcolor="#FFFFFF")),
                             hovertemplate="<b>%{y}</b><br>+%{x:,.0f} pacientes acima da capacidade<extra></extra>"))
    fig.update_layout(barmode="stack", height=90 + 62 * len(d), margin=dict(l=8, r=16, t=40, b=8),
                      bargap=0.38, legend=dict(y=1.12, traceorder="normal"),
                      xaxis=dict(title=None, tickformat=",.0f", showgrid=True, gridcolor="#EDF1EF"),
                      yaxis=dict(showgrid=False, tickfont=dict(size=13, color=TINTA)))
    st.plotly_chart(fig, width="stretch", theme=None, config={**CONFIG_GRAFICO, "displayModeBar": False})


def _tabela_72h(e: pd.DataFrame, previsoes: dict):
    linhas, cores = [], []
    for _, linha in e.iterrows():
        capac = int(linha["capacidade"])
        p = previsoes[linha["ala"]]
        ocups = [float(linha["ocupacao"])] + [float(o) for o in p["previsto"]]
        rotulos = ["Agora"] + [f"{int(hh)} h" for hh in p["horizonte_h"]]
        registro = {"Ala": linha["ala"], "Leitos": num(capac)}
        cor = {"Ala": "", "Leitos": ""}
        for rot, o in zip(rotulos, ocups):
            n = int(round(capac * (1 - o)))
            registro[rot] = f"{num(n)} livres · {pct(o)}" if n >= 0 else f"+{num(-n)} acima · {pct(o)}"
            s = status(o)
            cor[rot] = (f"background-color: {FUNDO_STATUS[s]}; color: {COR_STATUS[s]}; font-weight: 600"
                        if s != "verde" else "")
        linhas.append(registro)
        cores.append(cor)
    estilos = pd.DataFrame(cores)
    st.dataframe(pd.DataFrame(linhas).style.apply(lambda _: estilos, axis=None), hide_index=True,
                 width="stretch")


def secao(estado: pd.DataFrame, previsoes: dict, filtros: dict):
    cabecalho_secao("02 · Panorama por ala", "Onde a pressão está e para onde vai",
                    "Compare a ocupação de hoje com a prevista e veja como os leitos se distribuem entre as alas.",
                    ancora="secao-2")
    e = estado[estado["ala"].isin(filtros["alas"])]
    h = filtros["horizonte"]

    c1, c2 = st.columns(2, gap="medium")
    with c1, st.container(border=True, key="card-comparativo"):
        titulo_card(f"Ocupação agora × prevista em {h} h",
                    "Círculo vazado = hoje; círculo cheio = previsão, com a faixa provável.")
        _grafico_comparativo(e, previsoes, h)
    with c2, st.container(border=True, key="card-distribuicao"):
        titulo_card("Distribuição dos leitos por ala", "Leitos ocupados e livres hoje, em números absolutos.")
        _grafico_distribuicao(e)
    legenda_status()

    st.write("")
    with st.container(border=True, key="card-tabela72"):
        titulo_card("Próximas 72 horas, ala por ala",
                    "Leitos livres previstos · ocupação. Fundo âmbar = apertado (≥ 85%); vermelho = lotando (≥ 95%).")
        _tabela_72h(e, previsoes)
