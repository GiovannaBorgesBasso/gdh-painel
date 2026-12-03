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


# ---------------------------------------------------------------------------
# XGBoost + SHAP (IA explicável)
# ---------------------------------------------------------------------------
# Ideia: em vez de prever a ocupação "do zero", o XGBoost prevê QUANTO ELA VAI
# MUDAR em relação a hoje. Assim ele aproveita o que a persistência tem de bom
# (o nível de hoje) e o que o Prophet tem de bom (calendário), ao mesmo tempo.

HORIZONTES = (1, 2, 3)  # dias à frente

COLUNAS_X = ["ocupados_hoje", "variacao_1d", "variacao_7d", "media_7d_menos_hoje",
             "dia_semana_alvo", "mes_alvo", "feriado_alvo", "horizonte"]

DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


def _feriados(anos) -> set:
    import holidays
    return set(holidays.Brazil(years=list(anos)).keys())


def _features(serie: pd.Series, origens: pd.DatetimeIndex, h: int, feriados: set) -> pd.DataFrame:
    """Uma linha por dia de origem: o que se sabe naquele dia + como é o dia-alvo."""
    s = serie
    alvo = origens + pd.Timedelta(days=h)
    hoje = s.reindex(origens).values
    return pd.DataFrame({
        "ocupados_hoje": hoje,
        "variacao_1d": hoje - s.reindex(origens - pd.Timedelta(days=1)).values,
        "variacao_7d": hoje - s.reindex(origens - pd.Timedelta(days=7)).values,
        "media_7d_menos_hoje": s.rolling(7).mean().reindex(origens).values - hoje,
        "dia_semana_alvo": alvo.dayofweek,
        "mes_alvo": alvo.month,
        "feriado_alvo": [int(d.date() in feriados) for d in alvo],
        "horizonte": h,
    }, index=origens)


def _treino(serie: pd.Series, feriados: set) -> tuple[pd.DataFrame, pd.Series]:
    xs, ys = [], []
    for h in HORIZONTES:
        origens = serie.index[7:-h]
        x = _features(serie, origens, h, feriados)
        y = serie.reindex(origens + pd.Timedelta(days=h)).values - x["ocupados_hoje"].values
        xs.append(x)
        ys.append(pd.Series(y, index=origens))
    x, y = pd.concat(xs), pd.concat(ys)
    ok = x.notna().all(axis=1) & y.notna()
    return x[ok], y[ok]


def _novo_modelo():
    from xgboost import XGBRegressor
    return XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.05,
                        subsample=0.8, colsample_bytree=0.9, random_state=0, n_jobs=1)


def treinar_xgboost(serie: pd.Series) -> dict:
    """Treina o modelo de uma ala. Devolve o modelo e a faixa de erro por horizonte.

    A faixa provável vem de um teste interno: treina sem os últimos 90 dias,
    mede o erro neles e só então treina de novo com tudo.
    """
    serie = serie.astype(float).asfreq("D")
    feriados = _feriados(range(serie.index.min().year, serie.index.max().year + 2))
    x, y = _treino(serie, feriados)
    corte = serie.index.max() - pd.Timedelta(days=90)
    m = _novo_modelo().fit(x[x.index <= corte], y[x.index <= corte])
    teste = x.index > corte
    residuos = y[teste].values - m.predict(x[teste])
    faixa = {h: np.quantile(residuos[x[teste]["horizonte"].values == h], [0.05, 0.95])
             for h in HORIZONTES}
    modelo = _novo_modelo().fit(x, y)
    return {"modelo": modelo, "faixa": faixa, "serie": serie, "feriados": feriados}


def xgboost(serie: pd.Series, dias: int = 3, treinado: dict | None = None) -> pd.DataFrame:
    t = treinado or treinar_xgboost(serie)
    s, origem = t["serie"], t["serie"].index.max()
    linhas = []
    for h in range(1, dias + 1):
        x = _features(s, pd.DatetimeIndex([origem]), h, t["feriados"])
        delta = float(t["modelo"].predict(x)[0])
        hoje = float(s.iloc[-1])
        lo, hi = t["faixa"][h]
        linhas.append({"data": origem + pd.Timedelta(days=h), "previsto": hoje + delta,
                       "lim_inf": hoje + delta + lo, "lim_sup": hoje + delta + hi})
    return pd.DataFrame(linhas)


def explicar_xgboost(treinado: dict, h: int = 1) -> pd.DataFrame:
    """Valores SHAP da previsão de `h` dias à frente, agrupados em linguagem de gestor.

    -> DataFrame [fator, leitos]: quantos leitos cada fator acrescenta (+) ou
       libera (−) em relação à ocupação de hoje.
    """
    from xgboost import DMatrix

    s, origem = treinado["serie"], treinado["serie"].index.max()
    x = _features(s, pd.DatetimeIndex([origem]), h, treinado["feriados"])
    # O próprio XGBoost calcula os valores SHAP (pred_contribs=True). A última
    # coluna é o valor de base, que descartamos. Não depende da biblioteca shap,
    # que às vezes fica incompatível com versões novas do XGBoost.
    contrib = treinado["modelo"].get_booster().predict(DMatrix(x), pred_contribs=True)
    valores = contrib[0][:-1]
    v = dict(zip(COLUNAS_X, valores))
    alvo = origem + pd.Timedelta(days=h)
    grupos = {
        "Ocupação atual da ala": v["ocupados_hoje"],
        "Ritmo dos últimos dias (entradas e saídas)": v["variacao_1d"] + v["variacao_7d"]
                                                       + v["media_7d_menos_hoje"] + v["horizonte"],
        f"Dia da semana: {DIAS_SEMANA[alvo.dayofweek]}": v["dia_semana_alvo"],
        f"Mês: {MESES[alvo.month - 1]}": v["mes_alvo"],
        "Feriado": v["feriado_alvo"],  # renomeado abaixo
    }
    if x["feriado_alvo"].iloc[0]:
        grupos[f"Feriado em {alvo:%d/%m}"] = grupos.pop("Feriado")
    else:
        grupos["Sem feriado"] = grupos.pop("Feriado")
    return pd.DataFrame({"fator": list(grupos), "leitos": [float(g) for g in grupos.values()]})


# ---------------------------------------------------------------------------
# SARIMA (ARIMA com sazonalidade semanal) — o modelo estatístico clássico
# ---------------------------------------------------------------------------
# ARIMA prevê o próximo valor a partir dos valores anteriores (AR), das
# variações (I) e dos erros recentes (MA). O "S" acrescenta o ciclo de 7 dias.
# Usamos só os últimos 365 dias: é suficiente e deixa o ajuste rápido.

def sarima(serie: pd.Series, dias: int = 3) -> pd.DataFrame:
    import warnings

    from statsmodels.tsa.statespace.sarimax import SARIMAX

    s = serie.astype(float).asfreq("D").iloc[-365:]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = SARIMAX(s, order=(1, 1, 1), seasonal_order=(1, 0, 1, 7)).fit(disp=False)
    f = m.get_forecast(dias)
    faixa = f.conf_int(alpha=0.10)
    return pd.DataFrame({"data": f.predicted_mean.index, "previsto": f.predicted_mean.values,
                         "lim_inf": faixa.iloc[:, 0].values, "lim_sup": faixa.iloc[:, 1].values})


MODELOS["SARIMA"] = sarima
MODELOS["XGBoost"] = xgboost
