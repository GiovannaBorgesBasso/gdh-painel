"""
Simulação de Eventos Discretos (DES) com SimPy — motor do "e se...?".

Ideia: pacientes chegam (Poisson), pedem um leito, esperam se não houver,
ficam internados um tempo (Log-normal) e saem. Rodamos várias vezes
(replicações) porque cada rodada sai um pouco diferente.

Versão simples para o protótipo; o time de modelagem pode refinar
(triagem, transferência entre alas etc.) mantendo a mesma função `simular`.
"""
from __future__ import annotations

import numpy as np
import simpy


def _uma_rodada(capacidade, chegadas_dia, permanencia_dias, dias, seed):
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    leitos = simpy.Resource(env, capacity=capacidade)
    esperas, amostras_ocupacao = [], []

    cv = 0.8
    sigma2 = np.log(1 + cv**2)
    mu = np.log(permanencia_dias * 24) - sigma2 / 2

    def paciente():
        chegada = env.now
        with leitos.request() as pedido:
            yield pedido
            esperas.append(env.now - chegada)
            yield env.timeout(rng.lognormal(mu, np.sqrt(sigma2)))

    def chegadas():
        taxa_h = chegadas_dia / 24
        while True:
            yield env.timeout(rng.exponential(1 / taxa_h))
            env.process(paciente())

    def monitor():
        while True:
            amostras_ocupacao.append(leitos.count / capacidade)
            yield env.timeout(1)

    # Começa com o hospital "aquecido" (~85% ocupado) para não distorcer
    for _ in range(int(capacidade * 0.85)):
        env.process(paciente())
    env.process(chegadas())
    env.process(monitor())
    env.run(until=dias * 24)

    esperas = np.array(esperas) if esperas else np.array([0.0])
    return {
        "ocupacao_media": float(np.mean(amostras_ocupacao)),
        "horas_lotado": float(np.mean(np.array(amostras_ocupacao) >= 0.999) * dias * 24),
        "pct_esperou": float(np.mean(esperas > 0.5)),
        "espera_media_h": float(np.mean(esperas)),
    }


def simular(capacidade: int, chegadas_dia: float, permanencia_dias: float,
            dias: int = 30, replicacoes: int = 15, seed: int = 0) -> dict:
    """Média das métricas em várias replicações."""
    rodadas = [_uma_rodada(capacidade, chegadas_dia, permanencia_dias, dias, seed + i)
               for i in range(replicacoes)]
    return {k: float(np.mean([r[k] for r in rodadas])) for k in rodadas[0]}
