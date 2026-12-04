"""Seção 3 · Análise detalhada: previsão de uma ala, porquê (SHAP), série histórica,
desempenho dos modelos e o simulador "e se?"."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.confianca import confianca
from core.dados import ALAS, data_referencia, fatores_previsao, modelo_usado
from core.datasus import arquivo
from core.estilo import (AMARELO, BORDA, CINZA, CONFIG_GRAFICO, COR_BARRA, CORES_ALAS, TINTA, VERDE_ESCURO,
                         VERDE_HC, VERDE_CLARO, VERMELHO, barra, cabecalho_secao, esc, html_bloco, kpi,
                         linha_limite, num, pct, pilula, rotulo, subtitulo, titulo_card)
from core.regras import LIMITE_ATENCAO, LIMITE_CRITICO, recomendacoes, status
from core.simulacao import CENARIOS, parametros, simular, validar


# ======================= 3.1 Previsão e série histórica =======================
def _manchete_e_kpis(ala, h, prev, estado, previsoes):
    cap = int(h["capacidade"].iloc[-1])
    hoje_ocup = int(h["ocupados"].iloc[-1])
    pior = prev.loc[prev["previsto"].idxmax()]
    pico, teto = float(pior["previsto"]), float(prev["lim_sup"].max())
    hh = int(pior["horizonte_h"])
    livres_pico = round(cap * (1 - pico))
    modelo = modelo_usado(ala)
    c = confianca(ala, modelo, hh, cap, pior["lim_inf"], pior["lim_sup"])

    livres_txt = (f"~{num(livres_pico)} leitos livres" if livres_pico > 0
                  else f"~{num(-livres_pico)} pacientes acima dos {num(cap)} leitos")
    if pico >= LIMITE_CRITICO:
        frase = f"Deve lotar em ~{hh} h ({livres_txt})"
    elif pico >= LIMITE_ATENCAO:
        frase = f"Vai ficar apertado: só {livres_txt} em {hh} h"
    elif teto >= LIMITE_CRITICO:
        frase = f"Deve ter {livres_txt} em {hh} h, mas pode chegar a lotar"
    else:
        frase = f"Sem risco de lotar nos próximos 3 dias (pelo menos {livres_txt})"
    ocup_min = round(cap * float(prev["lim_inf"].min()))
    ocup_max = round(cap * teto)

    with st.container(border=True, key="card-manchete"):
        st.markdown(html_bloco(f"""<div class="manchete">{pilula(status(max(pico, hoje_ocup / cap)))}
              <span class="pilula verde" style="margin-left:6px">{c['bolinhas']} {c['rotulo']}</span>
              <div class="frase">{esc(frase)}</div>
              <div class="detalhe">Nos próximos 3 dias, o mais provável é ter entre {num(ocup_min)} e
              {num(min(ocup_max, cap))}{' ou mais' if ocup_max >= cap else ''} dos {num(cap)} leitos ocupados.
              Modelo: {esc(modelo)}. Compare com o que você vê na ala: se não fizer sentido, confie na sua
              experiência.</div></div>"""), unsafe_allow_html=True)
        recs = [r for r in recomendacoes(estado, previsoes) if r["ala"] == ala]
        classe = {1: "urgente", 2: "atencao", 3: "info"}
        for r in recs:
            acoes = "".join(f"<li>{esc(a)}</li>" for a in r["acoes"])
            st.markdown(html_bloco(f"""<div class="decisao {classe[r['prioridade']]}">
                  <div class="decisao-titulo">{esc(r['titulo'])}</div>
                  <div class="decisao-motivo">{esc(r['motivo'])}</div><ul>{acoes}</ul></div>"""),
                        unsafe_allow_html=True)

    st.write("")
    k = st.columns(4)
    ocup_hoje = hoje_ocup / cap
    kpi(k[0], "Ocupação hoje", pct(ocup_hoje), rodape=f"{num(hoje_ocup)} de {num(cap)} leitos ocupados",
        status=status(ocup_hoje), extra_html=barra(ocup_hoje, COR_BARRA[status(ocup_hoje)]))
    kpi(k[1], "Pico previsto", pct(pico), f"em {hh} h",
        rodape=f"faixa provável {pct(float(pior['lim_inf']))} a {pct(float(pior['lim_sup']))}", status=status(pico))
    kpi(k[2], "Leitos livres no pico", num(livres_pico) if livres_pico >= 0 else f"+{num(-livres_pico)}",
        "livres" if livres_pico >= 0 else "acima", rodape=f"hoje: {num(cap - hoje_ocup)} livres")
    erro = f"erro típico ±{c['erro_leitos']} leitos" if c["erro_leitos"] else "sem teste com dados reais"
    kpi(k[3], "Confiança da previsão", c["rotulo"].replace("Confiança ", "").capitalize(),
        rodape=f"{c['bolinhas']} · {erro}")
    return cap, hoje_ocup


def _curva(h, prev, cap):
    ponte = pd.concat([h[["data", "ocupacao"]].tail(1).rename(columns={"ocupacao": "previsto"}),
                       prev[["data", "previsto"]]])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(prev["data"]) + list(prev["data"])[::-1],
                             y=list(prev["lim_sup"]) + list(prev["lim_inf"])[::-1], fill="toself", mode="lines",
                             fillcolor="rgba(58,139,116,0.16)", line=dict(width=0), name="Faixa provável",
                             hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=h["data"], y=h["ocupacao"], name="Ocorrido", mode="lines",
                             line=dict(color=CINZA, width=2), customdata=h["ocupados"],
                             hovertemplate="<b>%{x|%d/%m/%Y}</b><br>Ocupação: %{y:.0%}<br>"
                                           "%{customdata:,.0f} leitos ocupados<extra>Ocorrido</extra>"))
    custom = [[cap * o, li, ls] for o, li, ls in zip(prev["previsto"], prev["lim_inf"], prev["lim_sup"])]
    fig.add_trace(go.Scatter(x=prev["data"], y=prev["previsto"], name="Previsto", mode="lines+markers",
                             line=dict(color=VERDE_HC, width=2.5, dash="dot"), marker=dict(size=8, color=VERDE_HC),
                             customdata=custom,
                             hovertemplate=("<b>%{x|%d/%m/%Y}</b><br>Ocupação prevista: %{y:.0%}"
                                            "<br>~%{customdata[0]:,.0f} leitos ocupados<br>Faixa provável: "
                                            "%{customdata[1]:.0%} a %{customdata[2]:.0%}<extra>Previsto</extra>")))
    fig.add_trace(go.Scatter(x=ponte["data"].iloc[:2], y=ponte["previsto"].iloc[:2], mode="lines",
                             line=dict(color=VERDE_HC, width=2.5, dash="dot"), showlegend=False, hoverinfo="skip"))
    ultimo = h["data"].iloc[-1]
    fig.add_vline(x=ultimo, line=dict(color=BORDA, width=1))
    fig.add_annotation(x=ultimo, y=1, yref="paper", text="hoje", showarrow=False, xanchor="right", xshift=-4,
                       font=dict(size=11, color=CINZA))
    linha_limite(fig, LIMITE_CRITICO, "Lotando 95%", VERMELHO)
    linha_limite(fig, LIMITE_ATENCAO, "Apertado 85%", AMARELO)
    y_min = min(LIMITE_ATENCAO - 0.05, float(h["ocupacao"].min()) - 0.05, float(prev["lim_inf"].min()) - 0.05)
    y_max = max(1.05, float(h["ocupacao"].max()) + 0.05, float(prev["lim_sup"].max()) + 0.05)
    fig.update_layout(height=400, margin=dict(r=100, t=30), yaxis=dict(tickformat=".0%", range=[y_min, y_max]),
                      xaxis=dict(tickformat="%d/%m", hoverformat="%d/%m/%Y"))
    st.plotly_chart(fig, width="stretch", theme=None, config=CONFIG_GRAFICO)
    if (prev["lim_sup"] >= 1.0).any():
        st.caption("Ocupação acima de 100% = pacientes acima da capacidade oficial (em leitos de outras alas ou extras).")


def _porque(ala, prev, cap, hoje_ocup):
    alvo = prev["data"].iloc[0]
    f = fatores_previsao(ala, alvo)
    real = "leitos" in f.columns
    if real:
        st.markdown(f"Hoje: **{num(hoje_ocup)} leitos ocupados**. Previsão para amanhã ({alvo:%d/%m}): "
                    f"**~{num(prev['previsto'].iloc[0] * cap)}**. Cada barra mostra quantos leitos aquele fator "
                    "acrescenta ou libera em relação a hoje (valores SHAP do modelo XGBoost).")
        f = f[f["leitos"].abs() >= 0.5]
        x, fmt_txt = f["leitos"], (lambda v: f"{'+' if v > 0 else '−'}{num(abs(v))} leitos")
    else:
        st.caption(f"Previsão para amanhã ({alvo:%d/%m}). Exemplo ilustrativo: instale o XGBoost para ver os "
                   "valores reais (SHAP).")
        f = f[f["impacto"] != 0]
        x, fmt_txt = f["impacto"], (lambda v: f"{'+' if v > 0 else '−'}{pct(abs(v), 1)}")
    f = f.assign(valor=x).sort_values("valor")
    cores = [VERDE_ESCURO if v > 0 else VERDE_CLARO for v in f["valor"]]  # não é status: sem vermelho/verde
    fig = go.Figure(go.Bar(
        x=f["valor"], y=f["fator"], orientation="h", marker=dict(color=cores, cornerradius=4),
        text=[fmt_txt(v) for v in f["valor"]], textposition="outside", cliponaxis=False,
        customdata=[("aumenta a ocupação" if v > 0 else "libera leitos") for v in f["valor"]],
        hovertemplate="<b>%{y}</b><br>%{text}: %{customdata}<extra></extra>"))
    folga = (f["valor"].max() - min(f["valor"].min(), 0)) * 0.25 + (1 if real else 0.01)
    fig.update_layout(height=max(220, 52 * len(f) + 40), margin=dict(l=8, r=40, t=8, b=8), showlegend=False,
                      bargap=0.35,
                      xaxis=dict(range=[min(f["valor"].min(), 0) - folga, max(f["valor"].max(), 0) + folga],
                                 showgrid=False, showline=False, ticks="", showticklabels=False, zeroline=True,
                                 zerolinecolor=CINZA, zerolinewidth=1),
                      yaxis=dict(showgrid=False, tickfont=dict(size=13, color=TINTA)))
    st.plotly_chart(fig, width="stretch", theme=None, config={**CONFIG_GRAFICO, "displayModeBar": False})
    st.markdown(f"""<div class="legenda"><span><b style="color:{VERDE_ESCURO}">■</b> aumenta a ocupação</span>
                    <span><b style="color:{VERDE_CLARO}">■</b> libera leitos</span></div>""", unsafe_allow_html=True)


def _serie_historica(hist, alas, janela):
    d = hist[hist["ala"].isin(alas)].copy()
    d = d[d["data"] > d["data"].max() - pd.Timedelta(days=janela)]
    d["ocupacao"] = d["ocupados"] / d["capacidade"]
    fig = go.Figure()
    for i, ala in enumerate(alas):
        s = d[d["ala"] == ala].sort_values("data")
        media = s["ocupacao"].rolling(7, min_periods=1).mean()
        fig.add_trace(go.Scatter(x=s["data"], y=media, name=ala, mode="lines",
                                 line=dict(color=CORES_ALAS[i % len(CORES_ALAS)], width=2.2),
                                 customdata=s["ocupacao"],
                                 hovertemplate=(f"<b>{esc(ala)}</b><br>média de 7 dias: %{{y:.0%}}"
                                                "<br>no dia: %{customdata:.0%}<extra></extra>")))
    linha_limite(fig, LIMITE_CRITICO, "Lotando 95%", VERMELHO)
    linha_limite(fig, LIMITE_ATENCAO, "Apertado 85%", AMARELO)
    fig.update_layout(height=420, margin=dict(r=100, t=40), hovermode="x unified",
                      yaxis=dict(tickformat=".0%"),
                      xaxis=dict(tickformat="%d/%m/%y" if janela > 120 else "%d/%m", hoverformat="%d/%m/%Y"))
    st.plotly_chart(fig, width="stretch", theme=None, config=CONFIG_GRAFICO)
    st.caption("Média móvel de 7 dias da ocupação. Clique no nome de uma ala na legenda para escondê-la; "
               "clique duplo para ver só ela.")


def _desempenho(ala, modelo):
    metricas = arquivo("metricas_modelos.csv")
    if not metricas.exists():
        st.info("As métricas aparecem depois de rodar scripts/avaliar_modelos.py.")
        return
    m = pd.read_csv(metricas)
    m = m[m["ala"] == ala]
    if m.empty:
        st.info("Esta ala ainda não tem teste com dados reais (ex.: UTI simulada).")
        return
    st.caption("Erro médio (MAE, em leitos) no teste com os últimos 6 meses de dados reais. Quanto menor, melhor.")
    tab = m.pivot_table(index="modelo", columns="horizonte_h", values="MAE").sort_values(24)
    tab.columns = [f"Erro em {int(c)} h" for c in tab.columns]
    tab = tab.map(lambda v: f"{num(v, 1)} leitos").reset_index().rename(columns={"modelo": "Modelo"})
    tab.insert(1, "Em uso", ["✓ em uso" if x == modelo else "" for x in tab["Modelo"]])
    st.dataframe(tab, hide_index=True, width="stretch")


# ============================ 3.2 Simulador ============================
@st.cache_data(show_spinner=False)
def rodar(ala, extras, tempo, demanda):
    return simular(ala, leitos_extras=extras, fator_tempo=1 + tempo / 100, fator_demanda=1 + demanda / 100)


def _simulador(ala):
    p = parametros(ala)

    col_cfg, col_res = st.columns([1, 2.2], gap="large")
    with col_cfg, st.container(border=True, key="card-sim-config"):
        titulo_card("Configurar cenário", f"{esc(ala)} · {len(p.ja_internados_dias)} internados em {p.capacidade} leitos")
        cenario = st.selectbox("Cenário pronto", list(CENARIOS), key="cenario")
        base = CENARIOS[cenario]
        extras = st.slider("Leitos extras ou emprestados", 0, 30, base.get("extras", 0), key=f"ex_{cenario}")
        tempo = st.slider("Tempo de internação (%)", -30, 30, base.get("tempo", 0), key=f"tp_{cenario}",
                          help="Negativo = altas mais rápidas (ex.: altas antes do meio-dia).")
        demanda = st.slider("Número de pacientes (%)", -30, 50, base.get("demanda", 0), key=f"dm_{cenario}",
                            help="Ex.: surto de dengue ou de doença respiratória.")
        st.caption(f"Ponto de partida em {data_referencia():%d/%m/%Y}. Calibrado com {p.fonte}.")

    with st.spinner("Simulando 30 dias, 20 vezes..."):
        atual = rodar(ala, 0, 0, 0)
        novo = rodar(ala, extras, tempo, demanda)
    mudou = (extras, tempo, demanda) != (0, 0, 0)

    def _delta(antes, depois, fmt):
        if not mudou:
            return "sem mudanças"
        d = depois - antes
        if abs(d) < 0.5:
            return f'<span class="delta igual">= igual</span> · antes {fmt(antes)}'
        classe, palavra = ("melhor", "melhora") if d < 0 else ("pior", "piora")
        return f'<span class="delta {classe}">{"▼" if d < 0 else "▲"} {palavra}</span> · antes {fmt(antes)}'

    with col_res:
        k1, k2, k3 = st.columns(3)
        f_n, f_h, f_d = (lambda v: num(v)), (lambda v: f"{num(v)} h" if v >= 1 else "nenhuma"), (lambda v: f"{num(v)} dias")
        esp_a, esp_n = atual["pct_esperou"] * atual["pacientes"], novo["pct_esperou"] * novo["pacientes"]
        kpi(k1, "Pacientes à espera de leito", f_n(esp_n), rodape=_delta(esp_a, esp_n, f_n))
        kpi(k2, "Espera média por leito", f_h(novo["espera_media_h"]),
            rodape=_delta(atual["espera_media_h"], novo["espera_media_h"], f_h))
        kpi(k3, "Dias com a ala lotada", num(novo["dias_lotada"]), "de 30",
            rodape=_delta(atual["dias_lotada"], novo["dias_lotada"], f_d),
            status="vermelho" if novo["dias_lotada"] >= 10 else "amarelo" if novo["dias_lotada"] >= 1 else None)
        st.write("")
        if mudou:
            ganho_h = atual["espera_media_h"] - novo["espera_media_h"]
            ganho_dias = atual["dias_lotada"] - novo["dias_lotada"]
            if ganho_h > 0.5 or ganho_dias >= 1:
                st.success(f"Essa decisão reduziria a espera média em {num(ganho_h)} h por paciente e teria "
                           f"{num(ganho_dias)} dias a menos com a ala lotada.", icon=":material/check_circle:")
            elif ganho_h < -0.5 or ganho_dias <= -1:
                st.error(f"Nesse cenário a espera média aumentaria {num(-ganho_h)} h por paciente e haveria "
                         f"{num(-ganho_dias)} dias a mais com a ala lotada.", icon=":material/error:")
            else:
                st.info("Pouca diferença em relação ao que deve acontecer sem mudanças.", icon=":material/info:")
        elif atual["dias_lotada"] < 0.5:
            st.success("Sem mudanças, a ala não deve lotar nos próximos 30 dias.", icon=":material/check_circle:")
        else:
            st.warning(f"Sem mudanças, a ala deve ficar lotada em cerca de {num(atual['dias_lotada'])} dos próximos "
                       "30 dias. Ajuste o cenário ao lado para ver o que ajuda.", icon=":material/warning:")

        with st.container(border=True, key="card-sim-grafico"):
            aba_graf, aba_conf = st.tabs(["Projeção dia a dia", "O simulador é confiável?"])
            with aba_graf:
                fig = go.Figure()
                series = [("Sem mudanças", atual, CINZA, "rgba(94,107,102,0.14)")]
                if mudou:
                    series.append(("Com a decisão", novo, VERDE_HC, "rgba(58,139,116,0.16)"))
                for nome, r, cor, faixa in series:
                    s = r["serie"]
                    fig.add_trace(go.Scatter(x=list(s["data"]) + list(s["data"])[::-1],
                                             y=list(s["p90"]) + list(s["p10"])[::-1], fill="toself", mode="lines",
                                             line=dict(width=0), fillcolor=faixa, showlegend=False,
                                             hoverinfo="skip"))
                    fig.add_trace(go.Scatter(x=s["data"], y=s["ocupados"], name=nome, mode="lines",
                                             line=dict(color=cor, width=2.5),
                                             customdata=list(zip(s["p10"], s["p90"])),
                                             hovertemplate=("%{y:,.0f} pacientes (simulações: "
                                                            "%{customdata[0]:,.0f} a %{customdata[1]:,.0f})")))
                linha_limite(fig, atual["capacidade"], f"Leitos hoje ({num(atual['capacidade'])})", VERMELHO)
                if mudou and novo["capacidade"] != atual["capacidade"]:
                    linha_limite(fig, novo["capacidade"], f"Com extras ({num(novo['capacidade'])})", AMARELO)
                fig.update_layout(height=340, margin=dict(r=120, t=30), hovermode="x unified",
                                  yaxis=dict(title="pacientes", tickformat=",.0f"),
                                  xaxis=dict(tickformat="%d/%m", hoverformat="%d/%m/%Y"))
                st.plotly_chart(fig, width="stretch", theme=None, config=CONFIG_GRAFICO)
                st.caption("Acima da linha vermelha = pacientes esperando leito (ou em leito de outra ala). "
                           "A faixa clara mostra a variação entre as 20 simulações (percentis 10 a 90).")
            with aba_conf:
                v = validar(ala)
                if v is None:
                    st.write("Esta ala ainda não tem dados reais separados (as AIH não dizem quando o paciente "
                             "estava na UTI), então o simulador usa parâmetros aproximados. Trate como ilustração.")
                else:
                    ok = v["p_valor"] > 0.05
                    c1, c2, c3 = st.columns(3)
                    kpi(c1, "Ocupação média real", num(v["media_real"]), "pacientes", rodape=f"período {v['periodo']}")
                    kpi(c2, "Ocupação média simulada", num(v["media_simulada"]), "pacientes",
                        rodape=f"diferença de {num(v['erro_pct'], 1)}%")
                    kpi(c3, "Teste de Mann-Whitney", f"p = {num(v['p_valor'], 2)}",
                        rodape="sem diferença estatística (p > 0,05)" if ok
                        else "há diferença estatística: use com cautela", status=None if ok else "amarelo")


# ================================ Seção ================================
def secao(estado, previsoes, hist, filtros):
    cabecalho_secao("03 · Análise detalhada", "Uma ala de perto: previsão, histórico e decisões",
                    "Escolha a ala para ver a curva prevista, o que puxa a previsão, o histórico e testar "
                    "decisões no simulador.", ancora="secao-3")

    lista = list(ALAS)
    if st.session_state.get("ala_detalhe") not in lista:
        st.session_state["ala_detalhe"] = filtros["alas"][0]
    with st.container(border=True, key="card-controles-detalhe"):
        c1, c2 = st.columns([1.3, 2], gap="large")
        ala = c1.selectbox("Ala analisada", lista, key="ala_detalhe")
        janela = c2.segmented_control("Período do histórico", [30, 90, 180, 365], default=30, key="janela",
                                      format_func=lambda d: f"{d} dias") or 30

    prev = previsoes[ala]
    h = hist[hist["ala"] == ala].tail(int(janela))
    h = h.assign(ocupacao=h["ocupados"] / h["capacidade"])

    subtitulo("3.1 Previsão para as próximas 72 horas")
    cap, hoje_ocup = _manchete_e_kpis(ala, h, prev, estado, previsoes)

    st.write("")
    with st.container(border=True, key="card-graficos-detalhe"):
        abas = st.tabs(["Curva de ocupação", "Por que o modelo prevê isso", "Série histórica · alas filtradas",
                        "Desempenho dos modelos"])
        with abas[0]:
            _curva(h, prev, cap)
        with abas[1]:
            _porque(ala, prev, cap, hoje_ocup)
        with abas[2]:
            _serie_historica(hist, filtros["alas"], int(janela))
        with abas[3]:
            _desempenho(ala, modelo_usado(ala))

    subtitulo("3.2 Simulador “e se?”",
              f"Teste uma decisão na {esc(ala)} antes de aplicá-la. A simulação parte dos pacientes internados "
              "hoje e projeta os próximos 30 dias.")
    _simulador(ala)
