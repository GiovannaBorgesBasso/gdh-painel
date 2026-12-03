"""
Baixa o número OFICIAL de leitos do HC-UFG no CNES (DATASUS).

Fonte: CNES, arquivos "LT" (leitos) de Goiás, um por mês. Usa o mês mais
recente disponível e filtra o HC-UFG (CNES 2338424).

Uso (com o .venv ativo, dentro da pasta gdh-painel):
    python scripts/baixar_leitos.py

Saída: data/leitos_hcufg.csv  (uma linha por tipo de leito)
O painel passa a usar esses números como capacidade de cada ala.
"""
from __future__ import annotations

import ftplib
import sys
from pathlib import Path

import pandas as pd

CNES_HC_UFG = "2338424"
FTP_HOST = "ftp.datasus.gov.br"
FTP_DIR = "/dissemin/publicos/CNES/200508_/Dados/LT"

RAIZ = Path(__file__).resolve().parent.parent
PASTA_BRUTA = RAIZ / "data" / "bruto"
SAIDA = RAIZ / "data" / "leitos_hcufg.csv"

# Tipo de leito no CNES -> ala do painel
TIPO_PARA_ALA = {"1": "Clínica Cirúrgica", "2": "Clínica Médica",
                 "4": "Obstetrícia", "5": "Pediatria"}
# Códigos de leito de UTI adulto (tipos I, II e III, e coronariana)
CODIGOS_UTI_ADULTO = {"74", "75", "76", "85", "86"}


def main():
    PASTA_BRUTA.mkdir(parents=True, exist_ok=True)
    print(f"Conectando ao {FTP_HOST}...")
    ftp = ftplib.FTP(FTP_HOST, timeout=60)
    ftp.login()
    nomes = sorted(n.split("/")[-1] for n in ftp.nlst(f"{FTP_DIR}/LTGO*.dbc"))
    if not nomes:
        sys.exit("Nenhum arquivo encontrado. O DATASUS pode estar fora do ar; tente mais tarde.")
    nome = nomes[-1]
    print(f"Mês mais recente: {nome}")
    destino = PASTA_BRUTA / nome
    if not destino.exists():
        with open(destino, "wb") as f:
            ftp.retrbinary(f"RETR {FTP_DIR}/{nome}", f.write)
    ftp.quit()

    import datasus_dbc
    from dbfread import DBF

    dbf = destino.with_suffix(".dbf")
    if not dbf.exists():
        datasus_dbc.decompress(str(destino), str(dbf))
    tabela = DBF(str(dbf), encoding="latin-1", char_decode_errors="ignore")
    linhas = [dict(r) for r in tabela if str(r.get("CNES", "")).strip() == CNES_HC_UFG]
    if not linhas:
        sys.exit(f"HC-UFG não encontrado em {nome}. Colunas do arquivo: {tabela.field_names}")

    df = pd.DataFrame(linhas)
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].astype(str).str.strip()
    for c in ("QT_EXIST", "QT_SUS"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)

    def ala(linha) -> str:
        if linha.get("CODLEITO") in CODIGOS_UTI_ADULTO:
            return "UTI Adulto"
        return TIPO_PARA_ALA.get(linha.get("TP_LEITO"), "Outros")

    df["ala"] = df.apply(ala, axis=1)
    df.to_csv(SAIDA, index=False)

    resumo = df.groupby("ala")["QT_EXIST"].sum().sort_values(ascending=False)
    print(f"\nSalvo em {SAIDA.relative_to(RAIZ)}\n")
    print(f"Leitos do HC-UFG no CNES, competência {nome[6:8]}/20{nome[4:6]}:\n")
    print(resumo.to_string())
    print(f"\nTotal: {resumo.sum()} leitos")


if __name__ == "__main__":
    main()
