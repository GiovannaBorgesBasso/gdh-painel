"""Estilo visual compartilhado. Streamlit limita o CSS, então mantemos simples."""
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap');
html, body, [class*="css"], .stMarkdown, h1, h2, h3 { font-family: 'IBM Plex Sans', system-ui, sans-serif; }
h1 { font-weight: 600; letter-spacing: -0.01em; }

.decisao { border-left: 6px solid; border-radius: 4px; padding: 0.9rem 1.1rem;
           margin-bottom: 0.7rem; background: var(--secondary-background-color); }
.decisao.urgente { border-color: #B3261E; }
.decisao.atencao { border-color: #B7791F; }
.decisao.info    { border-color: #5B7083; }
.decisao-ala    { font-size: 0.82rem; opacity: 0.7; }
.decisao-titulo { font-size: 1.15rem; font-weight: 600; margin: 0.1rem 0 0.25rem; }
.decisao-motivo { font-size: 0.92rem; opacity: 0.85; }
.decisao ul { margin: 0.4rem 0 0 1.1rem; padding: 0; font-size: 0.92rem; }

.ala { border-top: 6px solid; border-radius: 4px; padding: 0.8rem;
       background: var(--secondary-background-color); height: 100%; }
.ala-nome { font-weight: 500; font-size: 0.95rem; }
.ala-num  { font-size: 2rem; font-weight: 600; line-height: 1.1; margin-top: 0.3rem; }
.ala-num span { font-size: 1rem; opacity: 0.55; font-weight: 400; }
.ala-status { font-size: 0.88rem; font-weight: 500; }
.passos { display: flex; gap: 4px; margin: 0.6rem 0 0.4rem; }
.passo { flex: 1; text-align: center; color: #fff; font-size: 0.75rem;
         border-radius: 3px; padding: 2px 0; }
.ala-rodape { font-size: 0.8rem; opacity: 0.7; }
</style>
"""


def aplicar_estilo():
    st.markdown(CSS, unsafe_allow_html=True)


def aviso_dados():
    st.info("Protótipo com dados sintéticos. Os números não representam o HC-UFG.", icon="ℹ️")
