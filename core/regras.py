"""
Transforma números em DECISÕES. É aqui que o painel deixa de ser
"um monte de gráficos" e passa a dizer ao gestor o que fazer.

Os limites abaixo são um ponto de partida (cores do Kanban de leitos usado
em hospitais do SUS). Devem ser validados com a gestão do HC-UFG.
"""
from __future__ import annotations

import pandas as pd

LIMITE_ATENCAO = 0.85   # acima disso: amarelo
LIMITE_CRITICO = 0.95   # acima disso: vermelho

CORES = {"verde": "#2E7D4F", "amarelo": "#B7791F", "vermelho": "#B3261E"}
ROTULOS = {"verde": "Com folga", "amarelo": "Atenção", "vermelho": "Crítico"}


def status(ocupacao: float) -> str:
    if ocupacao >= LIMITE_CRITICO:
        return "vermelho"
    if ocupacao >= LIMITE_ATENCAO:
        return "amarelo"
    return "verde"


def recomendacoes(estado: pd.DataFrame, previsoes: dict[str, pd.DataFrame]) -> list[dict]:
    """Lista de decisões sugeridas, da mais urgente para a menos urgente.

    Cada item: {prioridade (1=urgente), ala, titulo, motivo, acoes: [str]}
    """
    recs = []
    folgadas = estado[estado["ocupacao"] < 0.75]["ala"].tolist()

    for _, linha in estado.iterrows():
        ala = linha["ala"]
        prev = previsoes[ala]
        pior = prev.loc[prev["previsto"].idxmax()]

        # 1) Risco de lotação nas próximas 72 h
        lotada_agora = linha["ocupacao"] >= LIMITE_CRITICO
        if lotada_agora or pior["previsto"] >= LIMITE_CRITICO:
            acoes = [f"Priorizar as {linha['altas_previstas_hoje']} altas previstas para hoje até o meio-dia"]
            if linha["acima_permanencia"]:
                acoes.append(f"Revisar os {linha['acima_permanencia']} pacientes acima do tempo esperado")
            outras = [a for a in folgadas if a != ala]
            if outras:
                acoes.append(f"Avaliar remanejamento para {outras[0]}")
            recs.append({
                "prioridade": 1, "ala": ala,
                "titulo": (f"{ala} está lotada agora" if lotada_agora
                           else f"{ala} deve lotar em ~{int(pior['horizonte_h'])} h"),
                "motivo": (f"{linha['ocupados']} de {linha['capacidade']} leitos ocupados. "
                           if lotada_agora else "") +
                          f"Ocupação prevista de {pior['previsto']:.0%} em {int(pior['horizonte_h'])} h "
                          f"(faixa provável {pior['lim_inf']:.0%} a {pior['lim_sup']:.0%}).",
                "acoes": acoes,
            })

        # 2) Cirurgias eletivas de amanhã
        if linha["eletivas_amanha"]:
            p24 = prev.iloc[0]["previsto"]
            cap = linha["capacidade"]
            leitos_livres = max(int(round(cap * (1 - p24))), 0)
            n = int(linha["eletivas_amanha"])
            if leitos_livres >= n:
                recs.append({
                    "prioridade": 3, "ala": ala,
                    "titulo": f"Manter as {n} cirurgias eletivas de amanhã",
                    "motivo": f"Previsão de ~{leitos_livres} leitos livres em 24 h.",
                    "acoes": ["Nenhuma ação necessária"],
                })
            else:
                recs.append({
                    "prioridade": 2, "ala": ala,
                    "titulo": f"Leitos para só {leitos_livres} de {n} eletivas amanhã",
                    "motivo": f"Previsão de ocupação de {p24:.0%} em 24 h.",
                    "acoes": [f"Reagendar {n - leitos_livres} cirurgias de menor prioridade",
                              "Ou antecipar altas para abrir vagas"],
                })

        # 3) Permanência prolongada (sem risco imediato)
        if linha["acima_permanencia"] >= 3 and pior["previsto"] < LIMITE_CRITICO:
            recs.append({
                "prioridade": 3, "ala": ala,
                "titulo": f"{linha['acima_permanencia']} pacientes acima do tempo esperado",
                "motivo": "Revisar o que está impedindo a alta (exames, transporte, vaga externa).",
                "acoes": ["Levar ao round multiprofissional"],
            })

    return sorted(recs, key=lambda r: r["prioridade"])
