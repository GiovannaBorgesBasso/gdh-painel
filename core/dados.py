"""
Camada de dados do painel.

IMPORTANTE: tudo aqui é SINTÉTICO e provisório. Este arquivo é o "contrato"
entre o front-end e o resto do time: enquanto os modelos reais (XGBoost,
Prophet, DATASUS) não ficam prontos, estas funções devolvem dados falsos
NO MESMO FORMATO que os reais deverão ter. Quando o time entregar os modelos,
basta trocar o corpo das funções — as telas não mudam.

Contratos:
  carregar_historico()  -> DataFrame [data, ala, ocupados, capacidade]
  estado_atual()        -> DataFrame [ala, capacidade, ocupados, ocupacao,
                                      acima_permanencia, altas_previstas_hoje,
                                      eletivas_amanha]
  prever(ala)           -> DataFrame [horizonte_h, data, previsto, lim_inf, lim_sup]
  fatores_previsao(ala) -> DataFrame [fator, impacto]   (no futuro: valores SHAP)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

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
SAZONALIDADE_SEMANAL = np.array([1.31, 1.19, 1.17, 1.14, 0.78, 0.61, 0.80])  # real (AIH)


def _lognormal(rng, media, cv, n):
    sigma2 = np.log(1 + cv**2)
    mu = np.log(media) - sigma2 / 2
    return rng.lognormal(mu, np.sqrt(sigma2), n)


def carregar_historico(dias: int = 180, seed: int = 42) -> pd.DataFrame:
    """Ocupação diária por ala nos últimos `dias` dias (sintético)."""
    rng = np.random.default_rng(seed)
    hoje = pd.Timestamp.today().normalize()
    datas = pd.date_range(end=hoje, periods=dias, freq="D")
    linhas = []
    for ala, (cap, lam, perm) in ALAS.items():
        # Começa "aquecido": ~85% dos leitos já ocupados, com altas espalhadas
        # nos próximos dias. Sem isso, o início do histórico seria um hospital vazio.
        saidas = [int(x) for x in rng.integers(1, int(perm * 2) + 2, int(cap * 0.85))]
        for i, d in enumerate(datas):
            fator = SAZONALIDADE_SEMANAL[d.dayofweek]
            n = rng.poisson(lam * fator)
            estadias = np.ceil(_lognormal(rng, perm, 0.8, n)).astype(int)
            saidas = [s for s in saidas if s > i]
            for e in estadias:
                if len(saidas) < cap:  # se lotado, paciente não entra (fica na espera)
                    saidas.append(i + max(int(e), 1))
            linhas.append({"data": d, "ala": ala, "ocupados": len(saidas), "capacidade": cap})
    return pd.DataFrame(linhas)


def estado_atual(seed: int = 42) -> pd.DataFrame:
    """Foto de hoje: uma linha por ala."""
    hist = carregar_historico(seed=seed)
    hoje = hist[hist["data"] == hist["data"].max()].copy()
    rng = np.random.default_rng(seed + 1)
    hoje["ocupacao"] = hoje["ocupados"] / hoje["capacidade"]
    hoje["acima_permanencia"] = [int(rng.binomial(o, 0.12)) for o in hoje["ocupados"]]
    hoje["altas_previstas_hoje"] = [int(rng.poisson(ALAS[a][1] * 0.8)) for a in hoje["ala"]]
    hoje["eletivas_amanha"] = [int(rng.integers(5, 12)) if a == "Clínica Cirúrgica" else 0
                               for a in hoje["ala"]]
    return hoje.drop(columns="data").reset_index(drop=True)


def prever(ala: str, seed: int = 42) -> pd.DataFrame:
    """Previsão de ocupação (fração 0–1) para 24, 48 e 72 h.

    PROVISÓRIO: média dos mesmos dias da semana nas últimas 8 semanas,
    ajustada pelo nível atual. Será trocado pelo modelo do time.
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
            "previsto": float(np.clip(prev, 0, 1.0)),
            "lim_inf": float(np.clip(prev - 1.64 * erro, 0, 1.0)),
            "lim_sup": float(np.clip(prev + 1.64 * erro, 0, 1.0)),
        })
    return pd.DataFrame(linhas)


def fatores_previsao(ala: str, data_alvo=None) -> pd.DataFrame:
    """O que mais pesa na previsão para `data_alvo` (padrão: amanhã).

    EXEMPLO ilustrativo: no futuro virá dos valores SHAP do XGBoost. Os rótulos
    já usam o mês e o dia da semana reais da data prevista.
    impacto > 0: aumenta a ocupação | impacto < 0: libera leitos
    """
    if data_alvo is None:
        data_alvo = pd.Timestamp.today().normalize() + pd.Timedelta(days=1)
    data_alvo = pd.Timestamp(data_alvo)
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
