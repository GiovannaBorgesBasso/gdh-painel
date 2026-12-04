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
| `app.py` | Single scrolling page: loads data once, then capa → seção 1 → seção 2 → seção 3 → footer |
| `secoes/capa.py` | 100vh hero: inline SVG collage (photos in `static/`), title, anchor button to `#secao-1` |
| `secoes/situacao.py` | Seção 1: inline filters (profile, wards, horizon) + KPI cards + "o que fazer agora" alerts |
| `secoes/panorama.py` | Seção 2: now × forecast dumbbell chart, bed distribution bars, 72 h table |
| `secoes/detalhes.py` | Seção 3: one ward (forecast curve, SHAP, history, model errors) + "e se?" simulator |
| `static/` | Hero photos, served at `app/static/` (`server.enableStaticServing = true`) |
| `core/dados.py` | **Data contract.** Currently SYNTHETIC; will be replaced by the team's models |
| `core/regras.py` | Turns numbers into decisions (thresholds, recommendations) |
| `core/simulacao.py` | Discrete-event simulation (SimPy): Poisson arrivals, log-normal stays, replications |
| `core/estilo.py` | Palette, CSS, HTML components (kpi, pilula, barra), Plotly template `hcufg`, pt-BR number format |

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
- Colors: cream `#F8F2E4` background, hospital green `#3A8B74` (small text: `#2C6E5C`), cards `#FFFFFF` with `#DCE5E1` border, text `#1E2B2F`. Red `#B3261E` / amber `#B7791F`
  are ONLY for occupancy status and alerts; "tem vaga" (green status) is shown in neutral gray on purpose.
- Numbers in pt-BR: use `num()` / `pct()` from `core/estilo.py`; Plotly uses `separators=",."` via the `hcufg` template; call `st.plotly_chart(..., theme=None)` so Streamlit's chart theme doesn't override it.
- HTML passed to `st.markdown` must go through `html_bloco()` (no blank lines / 4-space indents, or Markdown turns it into code).

## Known quirks
- `carregar_historico()` starts with an empty hospital, so the first ~2 weeks of history are an
  unrealistic warm-up (occupancy as low as 5%).
- `fatores_previsao()` is a fixed example (always says "segunda") regardless of ward or date.
- Synthetic data is deterministic per `seed`, but dates are relative to `today()`.
