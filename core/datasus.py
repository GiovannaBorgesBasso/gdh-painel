"""
Dados REAIS do HC-UFG (AIH do DATASUS) transformados em ocupação diária.

A AIH diz quando cada paciente entrou e saiu. Para saber quantos leitos
estavam ocupados num dia, contamos quem já tinha entrado e ainda não tinha
saído ("censo diário"). É a mesma conta que a enfermagem faz à meia-noite.

O arquivo data/aih_hcufg.csv é gerado por scripts/baixar_aih.py.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

_RAIZ = Path(__file__).resolve().parent.parent


def arquivo(nome: str, publico: str | None = None) -> Path:
    """Usa data/<nome> se existir (computador local); senão o extrato em
    dados_publicos/ (painel online). Ver scripts/exportar_dados_publicos.py."""
    local = _RAIZ / "data" / nome
    return local if local.exists() else _RAIZ / "dados_publicos" / (publico or nome)


ARQUIVO_AIH = arquivo("aih_hcufg.csv", "aih_hcufg.csv.gz")

# Alas que as AIH conseguem separar (a UTI não: a AIH só diz quantos dias de UTI)
ALAS_REAIS = ["Clínica Médica", "Clínica Cirúrgica", "Pediatria", "Obstetrícia"]

# O DATASUS publica com atraso, e a AIH só é registrada depois da alta.
# Por isso os meses finais ficam "vazios": quem ainda estava internado não
# aparece. Checando a série, a ocupação caía artificialmente nos últimos
# meses, então descartamos os MESES_INCOMPLETOS finais.
MESES_INCOMPLETOS = 5
INICIO = pd.Timestamp("2023-01-01")  # antes disso o arquivo só tem casos soltos


ARQUIVO_LEITOS = arquivo("leitos_hcufg.csv")


def capacidades_oficiais() -> dict[str, int]:
    """Leitos oficiais por ala no CNES (scripts/baixar_leitos.py). Vazio se não houver."""
    if not ARQUIVO_LEITOS.exists():
        return {}
    leitos = pd.read_csv(ARQUIVO_LEITOS, dtype={"CODLEITO": str, "TP_LEITO": str})
    return {a: int(q) for a, q in leitos.groupby("ala")["QT_EXIST"].sum().items() if a != "Outros"}


def disponivel() -> bool:
    return ARQUIVO_AIH.exists()


def carregar_aih() -> pd.DataFrame:
    return pd.read_csv(ARQUIVO_AIH, parse_dates=["data_internacao", "data_saida"])


def ultimo_dia_confiavel(aih: pd.DataFrame) -> pd.Timestamp:
    ultimo_mes = aih["data_internacao"].max().to_period("M")
    return (ultimo_mes - MESES_INCOMPLETOS).to_timestamp(how="end").normalize()


def censo_diario(aih: pd.DataFrame | None = None) -> pd.DataFrame:
    """Leitos ocupados por dia e por ala -> DataFrame [data, ala, ocupados]."""
    if aih is None:
        aih = carregar_aih()
    fim = ultimo_dia_confiavel(aih)
    dias = pd.date_range(INICIO, fim, freq="D")
    linhas = []
    for ala in ALAS_REAIS:
        g = aih[aih["especialidade"] == ala]
        entradas = g["data_internacao"].values
        saidas = g["data_saida"].values
        # Ocupado no dia d: entrou até d e sai depois de d.
        # searchsorted conta isso para todos os dias de uma vez (rápido).
        entraram = np.searchsorted(np.sort(entradas), dias.values, side="right")
        sairam = np.searchsorted(np.sort(saidas), dias.values, side="right")
        ocupados = entraram - sairam
        linhas.append(pd.DataFrame({"data": dias, "ala": ala, "ocupados": ocupados}))
    return pd.concat(linhas, ignore_index=True)
