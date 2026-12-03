"""
Camada de dados do painel.

Este arquivo é o "contrato" entre as telas e os dados/modelos: as telas só
dependem do FORMATO das tabelas abaixo, não de como elas são produzidas.

Origem dos dados hoje:
  - Se data/aih_hcufg.csv existe (scripts/baixar_aih.py): ocupação REAL do
    HC-UFG para Clínica Médica, Cirúrgica, Pediatria e Obstetrícia, e previsão
    com Prophet. A "data de hoje" do painel é o último dia confiável dos dados.
  - UTI, altas previstas e eletivas de amanhã continuam simuladas.
  - Sem o arquivo, tudo volta a ser sintético (útil para quem clonar o repo).

Contratos:
  carregar_historico()  -> DataFrame [data, ala, ocupados, capacidade]
  estado_atual()        -> DataFrame [ala, capacidade, ocupados, ocupacao,
                                      acima_permanencia, altas_previstas_hoje,
                                      eletivas_amanha]
  prever(ala)           -> DataFrame [horizonte_h, data, previsto, lim_inf, lim_sup]
  fatores_previsao(ala) -> DataFrame [fator, impacto]   (no futuro: valores SHAP)
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from core import datasus

# Calibrado com dados REAIS do HC-UFG: AIH do DATASUS, jan/2023 a jun/2026
# (gerado por scripts/baixar_aih.py). Chegadas/dia e permanência média são reais.
# CAPACIDADE é ESTIMADA (maior número de internados ao mesmo tempo no período):
# confirmar o número oficial de leitos no CNES ou com o NIR do HC-UFG.
# UTI: as AIH não dizem quando o paciente estava na UTI, então ela continua fictícia.
ALAS = {
    #  nome               leitos  chegadas/dia  permanência média (dias)
    "Clínica Médica":    (110,    9.69,         7.5),
    "Clínica Cirúrgica": (105,    11.38,        5.7),
    "UTI Adulto":        (20,     2.6,          6.5),   # FICTÍCIO
    "Pediatria":         (40,     3.08,         6.6),
    "Obstetrícia":       (30,     2.76,         5.0),
}

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"]

# Efeito de cada mês na ocupação (fictício): inverno tem mais doenças
# respiratórias; fim de ano tem menos cirurgias eletivas.
EFEITO_MES = [-0.01, 0.00, 0.01, 0.02, 0.03, 0.04, 0.04, 0.03, 0.01, 0.00, -0.01, -0.02]

# Peso de cada dia da semana nas chegadas (seg=0 ... dom=6), medido nas AIH do HC-UFG
# Capacidade OFICIAL do CNES, quando data/leitos_hcufg.csv existe
# (gerado por scripts/baixar_leitos.py). Substitui as estimativas acima.
for _ala, _cap in datasus.capacidades_oficiais().items():
    if _ala in ALAS:
        ALAS[_ala] = (_cap,) + ALAS[_ala][1:]

# Ocupação pode passar de 100% (pacientes acima da capacidade oficial, em
# leitos de outras alas ou extras). Limitamos os gráficos a 150%.
TETO_OCUPACAO = 1.5

SAZONALIDADE_SEMANAL = np.array([1.31, 1.19, 1.17, 1.14, 0.78, 0.61, 0.80])  # real (AIH)


def _lognormal(rng, media, cv, n):
    sigma2 = np.log(1 + cv**2)
    mu = np.log(media) - sigma2 / 2
    return rng.lognormal(mu, np.sqrt(sigma2), n)


def _simular_ala(ala: str, datas: pd.DatetimeIndex, rng) -> list[dict]:
    cap, lam, perm = ALAS[ala]
    # Começa "aquecido": ~85% dos leitos já ocupados, com altas espalhadas
    # nos próximos dias. Sem isso, o início do histórico seria um hospital vazio.
    saidas = [int(x) for x in rng.integers(1, int(perm * 2) + 2, int(cap * 0.85))]
    linhas = []
    for i, d in enumerate(datas):
        fator = SAZONALIDADE_SEMANAL[d.dayofweek]
        n = rng.poisson(lam * fator)
        estadias = np.ceil(_lognormal(rng, perm, 0.8, n)).astype(int)
        saidas = [s for s in saidas if s > i]
        for e in estadias:
            if len(saidas) < cap:  # se lotado, paciente não entra (fica na espera)
                saidas.append(i + max(int(e), 1))
        linhas.append({"data": d, "ala": ala, "ocupados": len(saidas), "capacidade": cap})
    return linhas


def usa_dados_reais() -> bool:
    return datasus.disponivel()


@lru_cache(maxsize=4)
def _historico(seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    if usa_dados_reais():
        real = datasus.censo_diario()
        real["capacidade"] = real["ala"].map(lambda a: ALAS[a][0])
        datas = pd.date_range(real["data"].min(), real["data"].max(), freq="D")
        simuladas = [a for a in ALAS if a not in datasus.ALAS_REAIS]
        sint = [linha for a in simuladas for linha in _simular_ala(a, datas, rng)]
        return pd.concat([real, pd.DataFrame(sint)], ignore_index=True)
    datas = pd.date_range(end=pd.Timestamp.today().normalize(), periods=180, freq="D")
    return pd.DataFrame([linha for a in ALAS for linha in _simular_ala(a, datas, rng)])


def carregar_historico(seed: int = 42) -> pd.DataFrame:
    """Ocupação diária por ala -> [data, ala, ocupados, capacidade]."""
    return _historico(seed).copy()


def data_referencia() -> pd.Timestamp:
    """O "hoje" do painel: último dia com dados."""
    return carregar_historico()["data"].max()


def estado_atual(seed: int = 42) -> pd.DataFrame:
    """Foto de hoje: uma linha por ala."""
    hist = carregar_historico(seed=seed)
    hoje = hist[hist["data"] == hist["data"].max()].copy()
    rng = np.random.default_rng(seed + 1)
    hoje["ocupacao"] = hoje["ocupados"] / hoje["capacidade"]
    hoje["acima_permanencia"] = [int(rng.binomial(o, 0.12)) for o in hoje["ocupados"]]
    if usa_dados_reais():
        # Real: internados no dia de referência há mais tempo que 90% dos
        # pacientes da mesma especialidade costumam ficar.
        aih = datasus.carregar_aih()
        ref = hoje["data"].iloc[0]
        for i, ala in hoje["ala"].items():
            g = aih[aih["especialidade"] == ala]
            if g.empty:
                continue
            limite = g["dias_permanencia"].quantile(0.9)
            dentro = g[(g["data_internacao"] <= ref) & (g["data_saida"] > ref)]
            hoje.loc[i, "acima_permanencia"] = int(((ref - dentro["data_internacao"]).dt.days > limite).sum())
    hoje["altas_previstas_hoje"] = [int(rng.poisson(ALAS[a][1] * 0.8)) for a in hoje["ala"]]
    hoje["eletivas_amanha"] = [int(rng.integers(5, 12)) if a == "Clínica Cirúrgica" else 0
                               for a in hoje["ala"]]
    return hoje.drop(columns="data").reset_index(drop=True)


def _prever_simples(ala: str, seed: int = 42) -> pd.DataFrame:
    """Previsão de ocupação (fração 0–1) para 24, 48 e 72 h.

    Método simples (usado na UTI simulada ou se o Prophet não estiver
    instalado): média dos mesmos dias da semana nas últimas 8 semanas,
    ajustada pelo nível atual.
    """
    hist = carregar_historico(seed=seed)
    h = hist[hist["ala"] == ala].set_index("data")
    cap = h["capacidade"].iloc[-1]
    occ = h["ocupados"] / cap
    ultimo = h.index.max()
    recentes = occ.iloc[-56:]
    nivel = occ.iloc[-1] - recentes.mean()
    linhas = []
    for passo, horas in enumerate([24, 48, 72], start=1):
        alvo = ultimo + pd.Timedelta(days=passo)
        mesmo_dia = recentes[recentes.index.dayofweek == alvo.dayofweek]
        prev = mesmo_dia.mean() + nivel * (0.7 ** passo)
        erro = recentes.std() * (0.6 + 0.25 * passo)
        linhas.append({
            "horizonte_h": horas, "data": alvo,
            "previsto": float(np.clip(prev, 0, TETO_OCUPACAO)),
            "lim_inf": float(np.clip(prev - 1.64 * erro, 0, TETO_OCUPACAO)),
            "lim_sup": float(np.clip(prev + 1.64 * erro, 0, TETO_OCUPACAO)),
        })
    return pd.DataFrame(linhas)


@lru_cache(maxsize=16)
def _prever_prophet(ala: str) -> pd.DataFrame:
    from core.modelos import prophet

    hist = carregar_historico()
    h = hist[hist["ala"] == ala].set_index("data")
    cap = h["capacidade"].iloc[-1]
    p = prophet(h["ocupados"].astype(float), dias=3)
    for c in ("previsto", "lim_inf", "lim_sup"):
        p[c] = np.clip(p[c] / cap, 0, TETO_OCUPACAO)
    p.insert(0, "horizonte_h", [24, 48, 72])
    return p


def _tem(pacote: str) -> bool:
    try:
        __import__(pacote)
        return True
    except ImportError:
        return False


def modelo_usado(ala: str) -> str:
    """XGBoost nas alas com dados reais: foi o melhor na média do teste e é o
    único que explica a previsão (SHAP). Sem ele instalado, cai no Prophet."""
    if usa_dados_reais() and ala in datasus.ALAS_REAIS:
        if _tem("xgboost"):
            return "XGBoost"
        if _tem("prophet"):
            return "Prophet"
    return "Média dos mesmos dias da semana"


@lru_cache(maxsize=16)
def _xgboost_treinado(ala: str) -> dict:
    from core.modelos import treinar_xgboost

    hist = carregar_historico()
    return treinar_xgboost(hist[hist["ala"] == ala].set_index("data")["ocupados"])


@lru_cache(maxsize=16)
def _prever_xgboost(ala: str) -> pd.DataFrame:
    from core.modelos import xgboost

    p = xgboost(None, dias=3, treinado=_xgboost_treinado(ala))
    cap = ALAS[ala][0]
    for c in ("previsto", "lim_inf", "lim_sup"):
        p[c] = np.clip(p[c] / cap, 0, TETO_OCUPACAO)
    p.insert(0, "horizonte_h", [24, 48, 72])
    return p


def prever(ala: str, seed: int = 42) -> pd.DataFrame:
    """Previsão de ocupação (fração 0–1) para 24, 48 e 72 h."""
    modelo = modelo_usado(ala)
    if modelo == "XGBoost":
        return _prever_xgboost(ala).copy()
    if modelo == "Prophet":
        return _prever_prophet(ala).copy()
    return _prever_simples(ala, seed)


def fatores_previsao(ala: str, data_alvo=None) -> pd.DataFrame:
    """O que mais pesa na previsão para `data_alvo` (padrão: amanhã).

    Com XGBoost: valores SHAP reais (coluna extra "leitos"). Sem ele: um
    exemplo ilustrativo com o mês e o dia da semana reais da data prevista.
    impacto > 0: aumenta a ocupação | impacto < 0: libera leitos
    """
    if data_alvo is None:
        data_alvo = data_referencia() + pd.Timedelta(days=1)
    data_alvo = pd.Timestamp(data_alvo)
    if modelo_usado(ala) == "XGBoost":
        # REAL: valores SHAP do XGBoost, em leitos, convertidos em fração da ala
        from core.modelos import explicar_xgboost

        h = max(1, (data_alvo - data_referencia()).days)
        f = explicar_xgboost(_xgboost_treinado(ala), h=min(h, 3))
        f["impacto"] = f["leitos"] / ALAS[ala][0]
        return f
    efeito_dia = round(float(SAZONALIDADE_SEMANAL[data_alvo.dayofweek] - 1) * 0.4, 3)
    return pd.DataFrame({
        "fator": [
            "Ocupação atual da ala",
            f"Dia da semana: {DIAS_SEMANA[data_alvo.dayofweek]}",
            "Cirurgias agendadas",
            "Altas de pacientes previstas (liberam leitos)",
            f"Mês: {MESES[data_alvo.month - 1]}",
        ],
        "impacto": [0.09, efeito_dia, 0.03, -0.04, EFEITO_MES[data_alvo.month - 1]],
    })
