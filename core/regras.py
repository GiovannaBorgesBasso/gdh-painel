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

# Quem usa o painel. Cada perfil vê só os alertas que são dele.
PERFIS = {
    "Direção": "Visão do hospital inteiro: só o que é urgente.",
    "NIR (regulação de leitos)": "Lotação, remanejamento e pacientes que travam leitos.",
    "Chefia de ala": "Só a sua ala.",
    "Centro cirúrgico": "Leitos para as cirurgias eletivas.",
}


def status(ocupacao: float) -> str:
    if ocupacao >= LIMITE_CRITICO:
        return "vermelho"
    if ocupacao >= LIMITE_ATENCAO:
        return "amarelo"
    return "verde"


def recomendacoes(estado: pd.DataFrame, previsoes: dict[str, pd.DataFrame]) -> list[dict]:
    """Lista de decisões sugeridas, da mais urgente para a menos urgente.

    Cada item:
      prioridade   1 = urgente, 2 = atenção, 3 = informativo
      tipo         "lotacao" | "eletivas" | "permanencia"
      perfis       quem precisa ver (ver PERFIS)
      ala, horizonte_h
      alerta       frase curta, estilo Defesa Civil: onde + o quê + quando
      acao         a ação principal recomendada (uma frase)
      titulo, motivo, acoes   versão detalhada, para a tela de detalhes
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
            h = int(pior["horizonte_h"])
            recs.append({
                "prioridade": 1, "ala": ala, "tipo": "lotacao", "horizonte_h": h,
                "perfis": ["Direção", "NIR (regulação de leitos)", "Chefia de ala"],
                "alerta": (f"{ala}: lotada agora" if lotada_agora else f"{ala}: lota em ~{h} h"),
                "acao": acoes[0],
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
                    "prioridade": 3, "ala": ala, "tipo": "eletivas", "horizonte_h": 24,
                    "perfis": ["Centro cirúrgico", "Chefia de ala"],
                    "alerta": f"{ala}: há leitos para as {n} eletivas de amanhã",
                    "acao": "Manter a agenda cirúrgica",
                    "titulo": f"Manter as {n} cirurgias eletivas de amanhã",
                    "motivo": f"Previsão de ~{leitos_livres} leitos livres em 24 h.",
                    "acoes": ["Nenhuma ação necessária"],
                })
            else:
                recs.append({
                    "prioridade": 2, "ala": ala, "tipo": "eletivas", "horizonte_h": 24,
                    "perfis": ["Direção", "NIR (regulação de leitos)", "Centro cirúrgico", "Chefia de ala"],
                    "alerta": f"{ala}: faltam leitos para {n - leitos_livres} eletivas amanhã",
                    "acao": f"Reagendar {n - leitos_livres} cirurgias de menor prioridade ou antecipar altas",
                    "titulo": f"Leitos para só {leitos_livres} de {n} eletivas amanhã",
                    "motivo": f"Previsão de ocupação de {p24:.0%} em 24 h.",
                    "acoes": [f"Reagendar {n - leitos_livres} cirurgias de menor prioridade",
                              "Ou antecipar altas para abrir vagas"],
                })

        # 3) Permanência prolongada (sem risco imediato)
        if linha["acima_permanencia"] >= 3 and pior["previsto"] < LIMITE_CRITICO:
            recs.append({
                "prioridade": 3, "ala": ala, "tipo": "permanencia", "horizonte_h": 0,
                "perfis": ["NIR (regulação de leitos)", "Chefia de ala"],
                "alerta": f"{ala}: {linha['acima_permanencia']} pacientes acima do tempo esperado",
                "acao": "Levar ao round multiprofissional",
                "titulo": f"{linha['acima_permanencia']} pacientes acima do tempo esperado",
                "motivo": "Revisar o que está impedindo a alta (exames, transporte, vaga externa).",
                "acoes": ["Levar ao round multiprofissional"],
            })

    return sorted(recs, key=lambda r: r["prioridade"])
