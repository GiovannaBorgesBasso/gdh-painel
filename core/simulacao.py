"""
Simulação de Eventos Discretos (DES) com SimPy: o motor do "e se...?".

Como funciona (uma "rodada"):
  1. Começa com os pacientes que estão internados HOJE na ala.
  2. Novos pacientes chegam ao longo dos dias (sorteio de Poisson, com a
     média REAL de chegadas de cada dia da semana e de cada mês no HC-UFG).
  3. Cada um pede um leito. Se não houver, espera na fila.
  4. Fica internado um tempo sorteado dos tempos REAIS de internação do
     HC-UFG (não de uma curva inventada).
  5. Recebe alta e libera o leito.
Como cada rodada sai um pouco diferente (é sorteio), rodamos várias vezes
e mostramos a média e a faixa provável.

Com os dados reais (data/aih_hcufg.csv) os parâmetros vêm das AIH.
Sem eles (ou na UTI, que as AIH não separam), usa parâmetros aproximados.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd
import simpy

from core import datasus

HORAS_DIA = 24


@dataclass
class Parametros:
    ala: str
    capacidade: int
    chegadas_por_dia_semana: np.ndarray          # 7 valores, seg..dom
    tempos_internacao_dias: np.ndarray           # amostra de tempos reais
    ja_internados_dias: np.ndarray               # há quantos dias cada internado de hoje está lá
    data_inicio: pd.Timestamp
    fator_mes: np.ndarray = field(default_factory=lambda: np.ones(12))  # jan..dez
    real: bool = True
    fonte: str = ""
    extras: dict = field(default_factory=dict)


JANELA_CALIBRACAO_DIAS = 730  # últimos 2 anos: testado contra 1 ano e o histórico todo


def _parametros_reais(ala: str, ref: pd.Timestamp, capacidade: int) -> Parametros:
    """Parâmetros medidos nas AIH usando SÓ o que se sabia até `ref` (sem espiar o futuro)."""
    aih = datasus.carregar_aih()
    g = aih[aih["especialidade"] == ala]
    inicio = max(datasus.INICIO, ref - pd.Timedelta(days=JANELA_CALIBRACAO_DIAS))
    janela = g[(g["data_internacao"] >= inicio) & (g["data_internacao"] <= ref)]
    por_dia = janela.groupby("data_internacao").size().reindex(
        pd.date_range(inicio, ref), fill_value=0)
    por_semana = por_dia.groupby(por_dia.index.dayofweek).mean().reindex(range(7)).values
    tempos = janela["dias_permanencia"].dropna().clip(lower=0).values.astype(float)
    dentro = g[(g["data_internacao"] <= ref) & (g["data_saida"] > ref)]
    ja = (ref - dentro["data_internacao"]).dt.days.values.astype(float)
    fonte = f"{len(janela):,} internações reais do HC-UFG ({inicio:%m/%Y} a {ref:%m/%Y})".replace(",", ".")
    return Parametros(ala, capacidade, por_semana, tempos, ja, ref, np.ones(12), True, fonte)


@lru_cache(maxsize=16)
def parametros(ala: str) -> Parametros:
    from core.dados import ALAS, SAZONALIDADE_SEMANAL, carregar_historico, data_referencia

    cap, chegadas, perm = ALAS[ala]
    ref = data_referencia()
    if datasus.disponivel() and ala in datasus.ALAS_REAIS:
        return _parametros_reais(ala, ref, cap)
    # Sem dados reais: Poisson + Log-normal com os parâmetros aproximados de ALAS
    rng = np.random.default_rng(0)
    sigma2 = np.log(1 + 0.8 ** 2)
    tempos = rng.lognormal(np.log(perm) - sigma2 / 2, np.sqrt(sigma2), 5000)
    hist = carregar_historico()
    ocup = int(hist[(hist["ala"] == ala) & (hist["data"] == ref)]["ocupados"].iloc[0])
    ja = rng.uniform(0, perm, ocup)
    return Parametros(ala, cap, chegadas * SAZONALIDADE_SEMANAL, tempos, ja, ref, np.ones(12), False,
                      "parâmetros aproximados (sem dados reais desta ala)")


def _sortear_restante(rng, tempos, ja_dias):
    """Tempo que falta para quem já está internado há `ja_dias`:
    sorteia um tempo total real maior que isso e desconta o que já passou."""
    candidatos = tempos[tempos > ja_dias]
    total = rng.choice(candidatos) if len(candidatos) else ja_dias + 1
    return max(total - ja_dias, 0.25)


def _uma_rodada(p: Parametros, leitos_extras: int, fator_demanda: float,
                fator_tempo: float, dias: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    capacidade = max(p.capacidade + leitos_extras, 1)
    leitos = simpy.Resource(env, capacity=capacidade)
    esperas = []
    ocupacao_diaria = np.zeros(dias)
    fila_diaria = np.zeros(dias)

    def paciente(estadia_h, conta_espera=True):
        chegada = env.now
        with leitos.request() as pedido:
            yield pedido
            if conta_espera:
                esperas.append(env.now - chegada)
            yield env.timeout(estadia_h)

    def estadia_nova():
        dias_int = rng.choice(p.tempos_internacao_dias)
        # AIH conta dias inteiros: espalha dentro do dia (0 dia = algumas horas)
        horas = (dias_int + rng.uniform(0.1, 1.0)) * HORAS_DIA
        return horas * fator_tempo

    def chegadas():
        for d in range(dias):
            dia = p.data_inicio + pd.Timedelta(days=d + 1)
            taxa = p.chegadas_por_dia_semana[dia.dayofweek] * p.fator_mes[dia.month - 1]
            n = rng.poisson(taxa * fator_demanda)
            horarios = np.sort(rng.uniform(0, HORAS_DIA, n))
            ultimo = 0.0
            for h in horarios:
                yield env.timeout(h - ultimo)
                ultimo = h
                env.process(paciente(estadia_nova()))
            yield env.timeout(HORAS_DIA - ultimo)

    def monitor():
        for d in range(dias):
            yield env.timeout(HORAS_DIA)
            ocupacao_diaria[d] = leitos.count
            fila_diaria[d] = len(leitos.queue)

    # Ponto de partida: os internados de hoje (com o tempo que ainda falta)
    for ja in p.ja_internados_dias:
        restante = _sortear_restante(rng, p.tempos_internacao_dias, ja) * HORAS_DIA * fator_tempo
        env.process(paciente(restante, conta_espera=False))
    env.process(chegadas())
    env.process(monitor())
    env.run(until=dias * HORAS_DIA + 1)

    esperas = np.array(esperas) if esperas else np.array([0.0])
    return {
        "ocupados": ocupacao_diaria,
        "fila": fila_diaria,
        "pct_esperou": float(np.mean(esperas > 1)),          # esperou mais de 1 h
        "espera_media_h": float(np.mean(esperas)),
        "dias_lotada": float(np.sum(fila_diaria > 0)),
        "pacientes": int(len(esperas)),
        "capacidade": capacidade,
    }


def simular(ala: str, leitos_extras: int = 0, fator_demanda: float = 1.0,
            fator_tempo: float = 1.0, dias: int = 30, replicacoes: int = 20,
            seed: int = 0) -> dict:
    """Roda várias vezes e resume. Mesmas sementes em todos os cenários,
    para que a comparação mostre o efeito da mudança e não do sorteio."""
    p = parametros(ala)
    rodadas = [_uma_rodada(p, leitos_extras, fator_demanda, fator_tempo, dias, seed + i)
               for i in range(replicacoes)]
    ocup = np.array([r["ocupados"] for r in rodadas])
    fila = np.array([r["fila"] for r in rodadas])
    datas = pd.date_range(p.data_inicio + pd.Timedelta(days=1), periods=dias)
    return {
        "capacidade": rodadas[0]["capacidade"],
        "pct_esperou": float(np.mean([r["pct_esperou"] for r in rodadas])),
        "espera_media_h": float(np.mean([r["espera_media_h"] for r in rodadas])),
        "dias_lotada": float(np.mean([r["dias_lotada"] for r in rodadas])),
        "pacientes": float(np.mean([r["pacientes"] for r in rodadas])),
        "ocupacao_media": float(ocup.mean() / rodadas[0]["capacidade"]),
        "fila_media": float(fila.mean()),
        "serie": pd.DataFrame({
            "data": datas,
            "ocupados": ocup.mean(axis=0) + fila.mean(axis=0),   # inclui quem espera
            "p10": np.percentile(ocup + fila, 10, axis=0),
            "p90": np.percentile(ocup + fila, 90, axis=0),
        }),
    }


@lru_cache(maxsize=16)
def validar(ala: str, dias: int = 120, replicacoes: int = 10) -> dict | None:
    """O simulador reproduz a realidade? (Validação do VVUQ)

    Roda SEM limite de leitos (na vida real a ala "transborda" para outras) a
    partir de um dia do passado e compara a ocupação simulada com a que
    realmente aconteceu nos `dias` seguintes. Teste de Mann-Whitney: p > 0,05
    indica que não há diferença estatística entre as duas distribuições.
    """
    from scipy.stats import mannwhitneyu

    from core.dados import carregar_historico

    p = parametros(ala)
    if not p.real:
        return None
    hist = carregar_historico()
    h = hist[hist["ala"] == ala].set_index("data")["ocupados"]
    inicio = p.data_inicio - pd.Timedelta(days=dias)
    # Calibra com o que se sabia ATÉ o início do teste e sem limite de leitos
    p_passado = _parametros_reais(ala, inicio, 10_000)
    sim = np.concatenate([_uma_rodada(p_passado, 0, 1.0, 1.0, dias, 100 + i)["ocupados"]
                          for i in range(replicacoes)])
    real = h.loc[inicio + pd.Timedelta(days=1): p.data_inicio].values
    teste = mannwhitneyu(sim, real)
    return {
        "periodo": f"{inicio + pd.Timedelta(days=1):%d/%m/%Y} a {p.data_inicio:%d/%m/%Y}",
        "media_real": float(real.mean()),
        "media_simulada": float(sim.mean()),
        "erro_pct": float(abs(sim.mean() - real.mean()) / real.mean() * 100),
        "p_valor": float(teste.pvalue),
    }


CENARIOS = {
    "Ajuste manual": {},
    "Surto de doença respiratória (+20% de pacientes)": {"demanda": 20},
    "Altas antes do meio-dia (internação ~0,5 dia mais curta)": {"tempo": -8},
    "Mutirão para destravar altas (−15% no tempo de internação)": {"tempo": -15},
    "Abrir 5 leitos extras": {"extras": 5},
    "Feriado prolongado (−15% de pacientes)": {"demanda": -15},
}
