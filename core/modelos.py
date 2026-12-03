"""
Modelos de previsão de leitos ocupados.

Todos recebem a série diária de uma ala (pd.Series indexada por data, com o
número de leitos ocupados) e devolvem a previsão para os próximos `dias`.

- persistencia:   "amanhã vai ser igual a hoje". Parece bobo, mas é difícil de
                  bater em 1 dia, porque a maioria dos pacientes de hoje ainda
                  estará internada amanhã. É a régua mínima.
- sazonal_ingenuo: "vai ser igual ao mesmo dia da semana passada".
- prophet:        modelo de séries temporais do Facebook/Meta. Aprende a
                  tendência, o padrão da semana, o padrão do ano e os feriados.

Cada um devolve DataFrame [data, previsto, lim_inf, lim_sup] em LEITOS.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)


def _datas_futuras(serie: pd.Series, dias: int) -> pd.DatetimeIndex:
    return pd.date_range(serie.index.max() + pd.Timedelta(days=1), periods=dias, freq="D")


def _faixa_por_erro(serie: pd.Series, prev: np.ndarray, lags: np.ndarray) -> tuple:
    """Faixa provável (~90%) usando o erro histórico do próprio método ingênuo."""
    variacao = [serie.diff(int(l)).dropna().iloc[-180:] for l in lags]
    erro = np.array([1.64 * v.std() for v in variacao])
    return prev - erro, prev + erro


def persistencia(serie: pd.Series, dias: int = 3) -> pd.DataFrame:
    datas = _datas_futuras(serie, dias)
    prev = np.repeat(float(serie.iloc[-1]), dias)
    lo, hi = _faixa_por_erro(serie, prev, np.arange(1, dias + 1))
    return pd.DataFrame({"data": datas, "previsto": prev, "lim_inf": lo, "lim_sup": hi})


def sazonal_ingenuo(serie: pd.Series, dias: int = 3) -> pd.DataFrame:
    datas = _datas_futuras(serie, dias)
    prev = np.array([float(serie.get(d - pd.Timedelta(days=7), serie.iloc[-1])) for d in datas])
    lo, hi = _faixa_por_erro(serie, prev, np.repeat(7, dias))
    return pd.DataFrame({"data": datas, "previsto": prev, "lim_inf": lo, "lim_sup": hi})


def prophet(serie: pd.Series, dias: int = 3) -> pd.DataFrame:
    from prophet import Prophet

    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
    logging.getLogger("prophet").setLevel(logging.WARNING)
    df = pd.DataFrame({"ds": serie.index, "y": serie.values})
    m = Prophet(weekly_seasonality=True, yearly_seasonality=True,
                daily_seasonality=False, interval_width=0.9)
    m.add_country_holidays(country_name="BR")
    m.fit(df)
    fut = m.make_future_dataframe(periods=dias, include_history=False)
    p = m.predict(fut)
    return pd.DataFrame({"data": p["ds"], "previsto": p["yhat"].values,
                         "lim_inf": p["yhat_lower"].values, "lim_sup": p["yhat_upper"].values})


MODELOS = {
    "Persistência (igual a hoje)": persistencia,
    "Sazonal ingênuo (semana passada)": sazonal_ingenuo,
    "Prophet": prophet,
}
