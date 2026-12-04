"""Capa em tela cheia (100vh): colagem do HC-UFG, título, subtítulo e botão âncora.

A colagem é um SVG desenhado aqui (escala sem perder nitidez). As fotos ficam em
static/ e são servidas pelo Streamlit em app/static/ (server.enableStaticServing).
"""
import streamlit as st

from core.dados import data_referencia
from core.estilo import VERDE_HC, html_bloco

V = VERDE_HC
FOTO = "app/static/"

COLAGEM = f"""
<svg class="colagem" viewBox="0 0 1200 520" role="img"
     aria-label="Colagem com a torre e a fachada do Hospital das Clínicas da UFG e dois leitos de UTI, sobre uma cruz verde">
  <defs>
    <filter id="pb" color-interpolation-filters="sRGB">
      <feColorMatrix type="saturate" values="0"/>
      <feComponentTransfer><feFuncR type="linear" slope="1.12" intercept="-0.04"/>
        <feFuncG type="linear" slope="1.12" intercept="-0.04"/><feFuncB type="linear" slope="1.12" intercept="-0.04"/>
      </feComponentTransfer>
    </filter>
  </defs>

  <!-- linhas de conexão (atrás de tudo) -->
  <g stroke="{V}" stroke-width="1.6" fill="none">
    <polyline points="300,150 470,205"/>
    <polyline points="120,486 290,506 448,440"/>
    <polyline points="742,28 1040,52"/>
    <polyline points="700,470 870,490"/>
    <polyline points="1168,300 1110,272"/>
  </g>
  <g fill="{V}">
    <circle cx="300" cy="150" r="7"/><circle cx="290" cy="506" r="7"/><circle cx="448" cy="440" r="6"/>
    <circle cx="1040" cy="52" r="7"/><circle cx="700" cy="470" r="6"/><circle cx="1168" cy="300" r="7"/>
  </g>

  <!-- cruz hospitalar -->
  <rect x="520" y="8" width="160" height="504" fill="{V}"/>
  <rect x="330" y="170" width="540" height="160" fill="{V}"/>
  <!-- cruz pequena -->
  <rect x="375" y="36" width="22" height="70" fill="{V}"/><rect x="351" y="60" width="70" height="22" fill="{V}"/>

  <!-- placa "Leitos livres" -->
  <rect x="64" y="34" width="10" height="112" fill="{V}"/><rect x="306" y="34" width="10" height="112" fill="{V}"/>
  <rect x="52" y="40" width="276" height="54" rx="4" fill="{V}"/>
  <text x="80" y="75" font-size="22" font-weight="700" fill="#FFFFFF">Leitos livres</text>
  <path d="M262 67 h30 m-11 -11 l11 11 l-11 11" stroke="#FFFFFF" stroke-width="3.5" fill="none"
        stroke-linecap="round" stroke-linejoin="round"/>

  <!-- fotos em preto e branco -->
  <image href="{FOTO}hc_fachada.jpg" x="40" y="132" width="300" height="226" preserveAspectRatio="xMidYMid slice" filter="url(#pb)"/>
  <image href="{FOTO}hc_torre.jpg" x="455" y="96" width="290" height="290" preserveAspectRatio="xMidYMid slice" filter="url(#pb)"/>
  <image href="{FOTO}uti_adulto.jpg" x="812" y="52" width="300" height="214" preserveAspectRatio="xMidYMid slice" filter="url(#pb)"/>
  <image href="{FOTO}uti_pediatrica.jpg" x="900" y="292" width="256" height="166" preserveAspectRatio="xMidYMid slice" filter="url(#pb)"/>

  <!-- rótulos -->
  <text x="54" y="440" font-size="50" font-weight="800" fill="{V}" letter-spacing="-1">Previsão 72 h</text>
  <text x="742" y="22" font-size="26" font-weight="700" fill="{V}" text-anchor="start" dy="0">Gêmeo digital</text>
  <text x="884" y="508" font-size="46" font-weight="800" fill="{V}" letter-spacing="-1">Simulação</text>

  <!-- seta rabiscada -->
  <path d="M968 118 C 1010 60, 1040 150, 1060 96 S 1110 40, 1168 70" stroke="{V}" stroke-width="7"
        fill="none" stroke-linecap="round"/>
  <path d="M1140 52 L1172 72 L1140 92" stroke="{V}" stroke-width="7" fill="none" stroke-linecap="round"
        stroke-linejoin="round"/>
</svg>
"""


def capa():
    st.markdown(html_bloco(
        f"""<div class="hero" id="topo">
              <div class="olho">Hospital das Clínicas · Universidade Federal de Goiás</div>
              {COLAGEM}
              <div class="titulo" role="heading" aria-level="1">Gêmeo digital dos <span>leitos</span> do HC-UFG</div>
              <div class="sub">Ocupação de hoje, previsão para as próximas 72 horas e simulação de decisões,
                   calibradas com as internações reais do hospital (DATASUS).</div>
              <div class="acoes"><a class="btn-ancora" href="#secao-1" target="_self">Explorar dados
                   <span class="seta">↓</span></a></div>
              <div class="rodape-capa">Projeto PIT/HU Brasil · situação em {data_referencia():%d/%m/%Y}</div>
            </div>"""),
        unsafe_allow_html=True,
    )
