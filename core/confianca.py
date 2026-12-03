"""
Nível de confiança de uma previsão, em linguagem de gestor.

Usa o erro que o modelo teve no teste com dados reais (scripts/avaliar_modelos.py):
se ele costuma errar pouco para aquela ala e horizonte, a confiança é alta.
Sem esse teste (ex.: UTI simulada), usa a largura da faixa provável.

O gestor vê, por exemplo: "Confiança alta · erro típico ±3 leitos". Assim ele
pondera a previsão com a própria experiência.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from core.datasus import arquivo  # noqa: E402

METRICAS = arquivo("metricas_modelos.csv")

# Erro típico em % dos leitos da ala
LIMITE_ALTA = 0.05
LIMITE_MEDIA = 0.10

NIVEIS = {
    "alta": ("Confiança alta", "●●●"),
    "media": ("Confiança média", "●●○"),
    "baixa": ("Confiança baixa", "●○○"),
}


@lru_cache(maxsize=1)
def _metricas() -> pd.DataFrame | None:
    return pd.read_csv(METRICAS) if METRICAS.exists() else None


def confianca(ala: str, modelo: str, horizonte_h: int, capacidade: int,
              lim_inf: float | None = None, lim_sup: float | None = None) -> dict:
    """-> {nivel, rotulo, bolinhas, erro_leitos}"""
    erro = None
    m = _metricas()
    if m is not None:
        linha = m[(m["ala"] == ala) & (m["modelo"] == modelo) & (m["horizonte_h"] == horizonte_h)]
        if not linha.empty:
            erro = float(linha["MAE"].iloc[0])
    if erro is None and lim_inf is not None and lim_sup is not None:
        # faixa de ~90% tem cerca de 3,3 erros típicos de largura
        erro = (lim_sup - lim_inf) * capacidade / 3.3
    if erro is None:
        nivel = "baixa"
    else:
        rel = erro / capacidade
        nivel = "alta" if rel < LIMITE_ALTA else "media" if rel < LIMITE_MEDIA else "baixa"
    rotulo, bolinhas = NIVEIS[nivel]
    return {"nivel": nivel, "rotulo": rotulo, "bolinhas": bolinhas,
            "erro_leitos": None if erro is None else max(1, round(erro))}
