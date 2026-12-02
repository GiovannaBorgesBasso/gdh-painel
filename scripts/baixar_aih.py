"""
Fase 1: baixa as internações (AIH) do HC-UFG direto do DATASUS.

Fonte: SIH/SUS, arquivos "RD" (AIH reduzida) de Goiás, um por mês.
Filtra só o HC-UFG (CNES 2338424) e salva uma tabela limpa em data/.

Uso (com o .venv ativo, dentro da pasta gdh-painel):
    python scripts/baixar_aih.py                 # 2023 até hoje
    python scripts/baixar_aih.py --inicio 2024   # só de 2024 em diante

Os dados do DATASUS são públicos e anonimizados (sem nome nem CPF).
A pasta data/ está no .gitignore: nada disso vai pro GitHub.
"""
from __future__ import annotations

import argparse
import ftplib
import sys
from pathlib import Path

import pandas as pd

CNES_HC_UFG = "2338424"
FTP_HOST = "ftp.datasus.gov.br"
FTP_DIR = "/dissemin/publicos/SIHSUS/200801_/Dados"

RAIZ = Path(__file__).resolve().parent.parent
PASTA_BRUTA = RAIZ / "data" / "bruto"
SAIDA = RAIZ / "data" / "aih_hcufg.csv"

# Colunas que importam para ocupação de leitos
COLUNAS = {
    "N_AIH": "aih",
    "IDENT": "tipo_aih",        # 1 = normal, 5 = continuação (longa permanência)
    "DT_INTER": "data_internacao",
    "DT_SAIDA": "data_saida",
    "DIAS_PERM": "dias_permanencia",
    "ESPEC": "especialidade",   # tipo de leito
    "CAR_INT": "carater",       # 01 = eletivo, 02 = urgência ...
    "DIAG_PRINC": "cid_principal",
    "IDADE": "idade",
    "SEXO": "sexo",
    "MORTE": "obito",
    "MARCA_UTI": "marca_uti",
    "UTI_MES_TO": "dias_uti",
}

ESPECIALIDADES = {
    "01": "Clínica Cirúrgica", "02": "Obstetrícia", "03": "Clínica Médica",
    "04": "Crônicos", "05": "Psiquiatria", "06": "Pneumologia sanitária",
    "07": "Pediatria", "08": "Reabilitação", "09": "Hospital-dia cirúrgico",
}
CARATER = {"01": "Eletivo", "02": "Urgência"}


def listar_arquivos(ftp: ftplib.FTP, ano_inicio: int) -> list[str]:
    nomes = ftp.nlst(f"{FTP_DIR}/RDGO*.dbc")
    nomes = [n.split("/")[-1] for n in nomes]
    # RDGOaamm.dbc -> ano 20aa
    return sorted(n for n in nomes if 2000 + int(n[4:6]) >= ano_inicio)


def baixar(ftp: ftplib.FTP, nome: str) -> Path:
    destino = PASTA_BRUTA / nome
    if destino.exists() and destino.stat().st_size > 0:
        return destino  # já baixado antes
    with open(destino, "wb") as f:
        ftp.retrbinary(f"RETR {FTP_DIR}/{nome}", f.write)
    return destino


def ler_dbc(caminho_dbc: Path) -> pd.DataFrame:
    """.dbc é um .dbf comprimido. Descomprime e lê só as colunas úteis."""
    import datasus_dbc
    from dbfread import DBF

    caminho_dbf = caminho_dbc.with_suffix(".dbf")
    if not caminho_dbf.exists():
        datasus_dbc.decompress(str(caminho_dbc), str(caminho_dbf))
    linhas = [
        {c: r.get(c) for c in COLUNAS}
        for r in DBF(str(caminho_dbf), encoding="latin-1", char_decode_errors="ignore")
        if str(r.get("CNES", "")).strip() == CNES_HC_UFG
    ]
    return pd.DataFrame(linhas, columns=list(COLUNAS))


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=COLUNAS)
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].astype(str).str.strip()
    # Só a AIH principal: a de continuação repete o mesmo paciente
    df = df[df["tipo_aih"] == "1"].drop_duplicates("aih")
    for c in ("data_internacao", "data_saida"):
        df[c] = pd.to_datetime(df[c], format="%Y%m%d", errors="coerce")
    for c in ("dias_permanencia", "idade", "dias_uti"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["obito"] = df["obito"].isin(["1", "True"])
    df["usou_uti"] = ~df["marca_uti"].isin(["00", "0", "", "None", "nan"])
    df["especialidade"] = df["especialidade"].map(ESPECIALIDADES).fillna("Outros")
    df["carater"] = df["carater"].map(CARATER).fillna("Outros")
    df = df.dropna(subset=["data_internacao", "data_saida"])
    return df.drop(columns=["tipo_aih", "marca_uti"]).sort_values("data_internacao")


def resumo(df: pd.DataFrame) -> str:
    dias = (df["data_saida"].max() - df["data_internacao"].min()).days or 1
    t = df.groupby("especialidade").agg(
        internacoes=("aih", "size"),
        permanencia_media=("dias_permanencia", "mean"),
    )
    t["chegadas_por_dia"] = t["internacoes"] / dias
    t = t.sort_values("internacoes", ascending=False).round(1)
    return (
        f"{len(df):,} internações de {df['data_internacao'].min():%d/%m/%Y} "
        f"a {df['data_saida'].max():%d/%m/%Y}\n"
        f"Urgência: {(df['carater'] == 'Urgência').mean():.0%} | "
        f"Usaram UTI: {df['usou_uti'].mean():.0%}\n\n{t.to_string()}"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    p.add_argument("--inicio", type=int, default=2023, help="ano inicial (padrão 2023)")
    args = p.parse_args()

    PASTA_BRUTA.mkdir(parents=True, exist_ok=True)
    print(f"Conectando ao {FTP_HOST}...")
    ftp = ftplib.FTP(FTP_HOST, timeout=60)
    ftp.login()
    arquivos = listar_arquivos(ftp, args.inicio)
    if not arquivos:
        sys.exit("Nenhum arquivo encontrado. O DATASUS pode estar fora do ar; tente mais tarde.")
    print(f"{len(arquivos)} meses para processar ({arquivos[0]} a {arquivos[-1]})")

    partes = []
    for i, nome in enumerate(arquivos, 1):
        print(f"  [{i}/{len(arquivos)}] {nome}", end=" ", flush=True)
        partes.append(ler_dbc(baixar(ftp, nome)))
        print(f"-> {len(partes[-1])} AIHs do HC-UFG")
    ftp.quit()

    df = limpar(pd.concat(partes, ignore_index=True))
    df.to_csv(SAIDA, index=False)
    print(f"\nSalvo em {SAIDA.relative_to(RAIZ)}\n")
    print(resumo(df))


if __name__ == "__main__":
    main()
