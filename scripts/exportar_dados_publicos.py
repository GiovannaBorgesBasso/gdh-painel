"""
Prepara os dados que o painel ONLINE usa (pasta dados_publicos/, vai para o GitHub).

Por que existe: a pasta data/ fica fora do GitHub (pode ter arquivos grandes e,
no futuro, dados internos do HC-UFG). Mas o painel publicado no Streamlit Cloud
precisa de dados. Este script gera um extrato MÍNIMO, só com o que o painel usa:

  - aih_hcufg.csv.gz : datas de entrada e saída, dias de internação, especialidade
                       e caráter (eletivo/urgência). SEM número da AIH, CID,
                       idade, sexo ou óbito. Fonte: SIH/SUS, dados públicos.
  - leitos_hcufg.csv : número de leitos por tipo (CNES, dados públicos).
  - metricas_modelos.csv : resultado do teste dos modelos.

Uso: rode depois de baixar_aih.py, baixar_leitos.py e avaliar_modelos.py:
    python scripts/exportar_dados_publicos.py
"""
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
ORIGEM, DESTINO = RAIZ / "data", RAIZ / "dados_publicos"
COLUNAS_AIH = ["data_internacao", "data_saida", "dias_permanencia", "especialidade", "carater"]
COLUNAS_LEITOS = ["ala", "TP_LEITO", "CODLEITO", "QT_EXIST", "COMPETEN"]


def main():
    DESTINO.mkdir(exist_ok=True)
    aih = pd.read_csv(ORIGEM / "aih_hcufg.csv", usecols=COLUNAS_AIH)
    aih.to_csv(DESTINO / "aih_hcufg.csv.gz", index=False, compression="gzip")
    leitos = pd.read_csv(ORIGEM / "leitos_hcufg.csv", dtype=str)
    leitos[[c for c in COLUNAS_LEITOS if c in leitos.columns]].to_csv(
        DESTINO / "leitos_hcufg.csv", index=False)
    (DESTINO / "metricas_modelos.csv").write_bytes((ORIGEM / "metricas_modelos.csv").read_bytes())
    for f in sorted(DESTINO.iterdir()):
        print(f"{f.relative_to(RAIZ)}  ({f.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
