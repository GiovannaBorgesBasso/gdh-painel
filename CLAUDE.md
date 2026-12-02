# CLAUDE.md

Streamlit front-end of a **digital twin for hospital bed occupancy at HC-UFG** (PIT/HU Brasil project).

## Guiding principle
The dashboard shows **decisions for hospital managers, not just data**. Every screen should answer
"what should I do?" before "what are the numbers?". Prefer a sentence with an action
("Priorizar as 8 altas previstas até o meio-dia") over another chart.

## Run
```bash
pip install -r requirements.txt      # venv lives one level up: ../.venv (Python 3.10)
streamlit run app.py
```
Run from this folder (`gdh-painel/`) — imports are `from core.xxx import ...`.

## Layout
| Path | Role |
|---|---|
| `app.py` | Home, "Decisões de hoje": prioritized decision cards + Kanban-style ward cards (now, 24/48/72 h) |
| `pages/1_Previsão.py` | Occupancy forecast curve with uncertainty band + "why" chart (future SHAP) |
| `pages/2_Simulador.py` | "E se...?" what-if: extra beds, shorter length of stay, demand surge (SimPy) |
| `core/dados.py` | **Data contract.** Currently SYNTHETIC; will be replaced by the team's models |
| `core/regras.py` | Turns numbers into decisions (thresholds, recommendations) |
| `core/simulacao.py` | Discrete-event simulation (SimPy): Poisson arrivals, log-normal stays, replications |
| `core/estilo.py` | Shared CSS + the "synthetic data" banner |

## The data contract (`core/dados.py`) — most important rule
Everything in `dados.py` is **fake data in the real shape**. The team will swap the function bodies for:
- **XGBoost** (+ SHAP) → `prever()` and `fatores_previsao()`
- **Prophet** → time-series forecasting for `prever()`
- **SimPy** → `core/simulacao.py` refinements (triage, transfers between wards)
- Real HC-UFG / DATASUS data → `carregar_historico()`, `estado_atual()`, `ALAS`

When editing, **keep the signatures and returned columns stable** so the screens don't change:
```
carregar_historico()  -> DataFrame [data, ala, ocupados, capacidade]
estado_atual()        -> DataFrame [ala, capacidade, ocupados, ocupacao, acima_permanencia,
                                    altas_previstas_hoje, eletivas_amanha]
prever(ala)           -> DataFrame [horizonte_h, data, previsto, lim_inf, lim_sup]   # fractions 0–1
fatores_previsao(ala) -> DataFrame [fator, impacto]
ALAS                  -> {ward name: (beds, arrivals/day, mean length of stay in days)}
```
UI code must not generate or fake data itself — go through `core/dados.py`.

## Decision rules (`core/regras.py`)
- Status: green < 85% ≤ yellow < 95% ≤ red (`LIMITE_ATENCAO`, `LIMITE_CRITICO`). These come from the
  SUS bed Kanban and **still need validation with HC-UFG management** — don't treat them as final.
- `recomendacoes()` returns `{prioridade (1=urgent,2,3), ala, titulo, motivo, acoes}` sorted by priority.

## Conventions
- UI text, identifiers and comments are in **Portuguese (pt-BR)**; keep it that way.
- Always show `aviso_dados()` on every page while data is synthetic.
- Percentages are stored as fractions (0–1) and formatted with `:.0%`.
- Colors: red `#B3261E`, amber `#B7791F`, green `#2E7D4F`, primary `#1F5F8B`, neutral `#5B7083`.

## Known quirks
- `carregar_historico()` starts with an empty hospital, so the first ~2 weeks of history are an
  unrealistic warm-up (occupancy as low as 5%).
- `fatores_previsao()` is a fixed example (always says "segunda") regardless of ward or date.
- Synthetic data is deterministic per `seed`, but dates are relative to `today()`.
