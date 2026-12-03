"""Estilo visual compartilhado (tema escuro de "central de comando")."""
import streamlit as st

# Cores de status, iguais ao Kanban de leitos do SUS
VERDE, AMARELO, VERMELHO = "#2BD47D", "#F5B83D", "#FF5C6C"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, h1, h2, h3, button { font-family: 'IBM Plex Sans', system-ui, sans-serif; }
h1 { font-weight: 600; letter-spacing: -0.01em; }
.block-container { padding-top: 2rem; }

/* ---------- Alertas (estilo Defesa Civil) ---------- */
.alerta { display: flex; gap: 14px; align-items: center; border-radius: 10px;
          padding: 14px 16px; background: #23284F; border-left: 8px solid; margin-bottom: 4px; }
.alerta.p1 { border-color: #FF5C6C; background: #3A2440; }
.alerta.p2 { border-color: #F5B83D; background: #352F3A; }
.alerta.p3 { border-color: #5E8BFF; }
.alerta .icone { flex: 0 0 38px; height: 38px; border-radius: 50%; display: grid;
                 place-items: center; font-weight: 700; font-size: 1.3rem; color: #fff; }
.alerta.p1 .icone { background: #FF5C6C; }
.alerta.p2 .icone { background: #F5B83D; color: #1B1F3B; }
.alerta.p3 .icone { background: #5E8BFF; }
.alerta .texto { flex: 1; min-width: 0; }
.alerta .onde { font-size: 1.25rem; font-weight: 700; line-height: 1.25; }
.alerta .acao { font-size: 1rem; margin-top: 2px; opacity: 0.92; }
.alerta .acao b { color: #7FE3FF; }
.conf { flex: 0 0 auto; text-align: right; font-size: 0.85rem; opacity: 0.9; line-height: 1.3; }
.conf .dots { font-size: 1.05rem; letter-spacing: 2px; }
.conf.alta .dots { color: #2BD47D; } .conf.media .dots { color: #F5B83D; } .conf.baixa .dots { color: #FF5C6C; }
.tudo-ok { border-radius: 10px; padding: 16px; background: #1E3B36; border-left: 8px solid #2BD47D;
           font-size: 1.15rem; font-weight: 600; }

/* ---------- Blocos de KPI ---------- */
.kpi { position: relative; border-radius: 10px; padding: 14px 16px; background: #23284F; min-height: 104px; margin-bottom: 12px;
       height: 100%; border: 2px solid transparent; }
.kpi.bom { border-color: #2BD47D; } .kpi.ruim { border-color: #FF5C6C; } .kpi.medio { border-color: #F5B83D; }
.kpi .rotulo { font-size: 0.92rem; opacity: 0.85; padding-right: 32px; }
.kpi .numero { font-size: 2.6rem; font-weight: 700; line-height: 1.05; margin-top: 2px; }
.kpi .numero small { font-size: 1rem; font-weight: 400; opacity: 0.6; }
.kpi .selo { position: absolute; right: 12px; top: 12px; width: 26px; height: 26px; border-radius: 50%;
             display: grid; place-items: center; font-weight: 700; color: #fff; font-size: 1rem; }
.kpi.bom .selo { background: #2BD47D; } .kpi.ruim .selo { background: #FF5C6C; } .kpi.medio .selo { background: #F5B83D; color:#1B1F3B; }
.horas { display: flex; gap: 6px; margin-top: 10px; }
.horas span { flex: 1; text-align: center; border-radius: 6px; padding: 3px 0; font-size: 0.8rem;
              font-weight: 600; color: #1B1F3B; }
.horas span i { display: block; font-style: normal; font-weight: 400; font-size: 0.7rem; }
.tendencia { margin-top: 10px; font-size: 0.85rem; opacity: 0.9; }
.tendencia .seta { font-size: 1.05rem; margin-right: 2px; }
.secao { font-size: 0.8rem; letter-spacing: 0.08em; text-transform: uppercase; opacity: 0.7;
         margin: 1.4rem 0 0.5rem; }

/* ---------- Detalhes ---------- */
.decisao { border-left: 6px solid; border-radius: 6px; padding: 0.9rem 1.1rem;
           margin-bottom: 0.7rem; background: #23284F; }
.decisao.urgente { border-color: #FF5C6C; } .decisao.atencao { border-color: #F5B83D; } .decisao.info { border-color: #5E8BFF; }
.decisao-titulo { font-size: 1.15rem; font-weight: 600; margin-bottom: 0.25rem; }
.decisao-motivo { font-size: 0.92rem; opacity: 0.85; }
.decisao ul { margin: 0.4rem 0 0 1.1rem; padding: 0; font-size: 0.92rem; }
</style>
"""


def aplicar_estilo():
    st.markdown(CSS, unsafe_allow_html=True)


def aviso_dados():
    from core.dados import data_referencia, usa_dados_reais

    if usa_dados_reais():
        st.caption(f"ℹ️ Dados reais do HC-UFG (internações do DATASUS) até "
                   f"{data_referencia():%d/%m/%Y}, tratado aqui como \"hoje\". "
                   "UTI, altas previstas e cirurgias eletivas ainda são simuladas.")
    else:
        st.caption("ℹ️ Protótipo com dados sintéticos. Os números não representam o HC-UFG.")


def cor_status(ocupacao: float) -> str:
    from core.regras import status
    return {"verde": VERDE, "amarelo": AMARELO, "vermelho": VERMELHO}[status(ocupacao)]
