# Gêmeo Digital de Leitos do HC-UFG

Painel do projeto PIT/HU Brasil: ocupação de hoje, previsão para as próximas 72 horas, explicação de cada
previsão e simulação de decisões, calibrados com as internações reais do HC-UFG (DATASUS). Foco em
**decisões**, não em dados.

Online: https://leitos-hcufg.streamlit.app

## Rodar
```bash
pip install -r requirements.txt
streamlit run app.py
```
Sem a pasta `data/`, o painel usa o extrato público em `dados_publicos/`.

## A página
Uma página única, com rolagem:
- **Capa** (`secoes/capa.py`)
- **01 Situação agora** (`secoes/situacao.py`): filtros (perfil, alas, horizonte), indicadores e "o que fazer agora"
- **02 Panorama por ala** (`secoes/panorama.py`): ocupação agora × prevista, distribuição dos leitos, tabela de 72 h
- **03 Análise detalhada** (`secoes/detalhes.py`): previsão, "por que" (SHAP), histórico, desempenho dos modelos e simulador "e se...?"

## Estrutura
```
core/datasus.py    internações (AIH) e leitos (CNES) -> ocupação diária por ala
core/dados.py      contrato de dados usado pelas telas (estado de hoje, previsões, fatores)
core/modelos.py    Prophet, SARIMA, XGBoost + explicação SHAP
core/confianca.py  nível de confiança de cada previsão (erro no teste com dados reais)
core/regras.py     transforma números em alertas e ações (limites a validar com o HC-UFG)
core/simulacao.py  simulação de eventos discretos (SimPy), calibrada e validada
core/estilo.py     identidade visual, componentes e tema dos gráficos
scripts/           baixar_aih.py, baixar_leitos.py, avaliar_modelos.py, exportar_dados_publicos.py
```

## Atualizar os dados
```bash
python scripts/baixar_aih.py
python scripts/baixar_leitos.py
python scripts/avaliar_modelos.py
python scripts/exportar_dados_publicos.py
```

Ainda simulados: UTI Adulto, altas previstas e cirurgias eletivas (não existem nos dados públicos).
