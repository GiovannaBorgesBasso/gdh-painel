"""
Fase 3: compara os modelos de previsão com dados REAIS do HC-UFG.

Como funciona a avaliação ("backtest"):
  Fingimos estar no passado. Para cada semana dos últimos 6 meses de dados,
  escondemos tudo o que vem depois, pedimos a cada modelo a previsão para
  1, 2 e 3 dias à frente e comparamos com o que realmente aconteceu.
  Isso evita "vazamento de dados" (o modelo nunca vê o futuro que vai prever).

Métricas (sempre em número de leitos):
  MAE  = erro médio, em leitos            ("erra 3 leitos, em média")
  RMSE = parecido, mas pune mais os erros grandes
  MAPE = erro médio em porcentagem        ("erra 4%, em média")

Uso:  python scripts/avaliar_modelos.py
Saída: data/metricas_modelos.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from core.datasus import ALAS_REAIS, censo_diario  # noqa: E402
from core.modelos import MODELOS  # noqa: E402

SEMANAS_TESTE = 26
SAIDA = RAIZ / "data" / "metricas_modelos.csv"


def main():
    censo = censo_diario()
    fim = censo["data"].max()
    origens = pd.date_range(end=fim - pd.Timedelta(days=3), periods=SEMANAS_TESTE, freq="7D")
    print(f"Testando {len(MODELOS)} modelos x {len(ALAS_REAIS)} alas x {len(origens)} semanas "
          f"({origens[0]:%d/%m/%Y} a {fim:%d/%m/%Y})...")

    resultados = []
    for ala in ALAS_REAIS:
        serie = censo[censo["ala"] == ala].set_index("data")["ocupados"].astype(float)
        for nome, modelo in MODELOS.items():
            print(f"  {ala:18s} {nome}", flush=True)
            for origem in origens:
                prev = modelo(serie.loc[:origem], dias=3)
                real = serie.reindex(prev["data"]).values
                for h, (p, r) in enumerate(zip(prev["previsto"], real), start=1):
                    resultados.append({"ala": ala, "modelo": nome, "horizonte_h": 24 * h,
                                       "previsto": p, "real": r})

    r = pd.DataFrame(resultados)
    r["erro"] = r["previsto"] - r["real"]
    met = r.groupby(["ala", "modelo", "horizonte_h"]).apply(
        lambda g: pd.Series({
            "MAE": g["erro"].abs().mean(),
            "RMSE": np.sqrt((g["erro"] ** 2).mean()),
            "MAPE": (g["erro"].abs() / g["real"]).mean() * 100,
        }), include_groups=False,
    ).round(2).reset_index()
    met.to_csv(SAIDA, index=False)

    geral = met.groupby(["modelo", "horizonte_h"])[["MAE", "RMSE", "MAPE"]].mean().round(1)
    print(f"\nSalvo em {SAIDA.relative_to(RAIZ)}\n\nMÉDIA DAS 4 ALAS (leitos / %):\n")
    print(geral.unstack("horizonte_h").to_string())
    melhor = met.loc[met.groupby(["ala", "horizonte_h"])["MAE"].idxmin()]
    print("\nMELHOR MODELO POR ALA (menor MAE):\n")
    print(melhor.pivot(index="ala", columns="horizonte_h", values="modelo").to_string())


if __name__ == "__main__":
    main()
