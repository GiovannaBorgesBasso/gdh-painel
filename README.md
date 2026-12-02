# Painel de leitos HC-UFG (protótipo do front-end)

Front-end do Gêmeo Digital de leitos (PIT/HU Brasil). Foco em **decisões**, não em dados.

## Rodar
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Telas
- **Decisões de hoje** (`app.py`): o que o gestor precisa fazer agora + situação das alas no estilo Kanban (verde/amarelo/vermelho) com previsão de 24/48/72 h.
- **Previsão** (`pages/1_Previsão.py`): curva de ocupação, faixa provável e "por que" (futuro SHAP).
- **Simulador** (`pages/2_Simulador.py`): "e se...?" com SimPy (leitos extras, tempo de internação, demanda).

## Estrutura
```
core/dados.py      contrato de dados (hoje: SINTÉTICO) -> o time troca pelos modelos reais
core/regras.py     transforma números em decisões (limites a validar com o HC-UFG)
core/simulacao.py  simulação de eventos discretos (SimPy)
core/estilo.py     visual compartilhado
```
Quando os modelos do time ficarem prontos, só `core/dados.py` (e talvez `simulacao.py`) muda. As telas continuam iguais.
