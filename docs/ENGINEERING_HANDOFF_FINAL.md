# ApexTrade — Final Engineering Handoff & Frontend Integration Guide
## Authoritative replacement for the prototype `ENGINEERING_HANDOFF.md`

| | |
|---|---|
| **Status** | Final — implementation handoff |
| **Date** | 2026-08-23 |
| **Frontend package audited** | 86 files total |
| **Source files audited** | 26 JSX files + `app.css` + `index.html` + prototype handoff |
| **Visual references audited** | 55 screenshots + 1 uploaded design image + thumbnail |
| **Behavioral authority** | `ApexTrade_PRD_Final_Reconciled.md` |
| **Visual authority** | Existing ApexTrade ZIP, subject to the corrections in this handoff |
| **Core instruction** | Preserve design; replace prototype behavior with truthful production behavior |

---

## 1. Read This First

The frontend is **not being redesigned**.

It is also **not production-correct as shipped**.

The implementing team should preserve:

- layout;
- visual hierarchy;
- dark institutional design system;
- panels/cards/tables;
- chart placement and interaction patterns;
- division navigation;
- Command Center composition;
- War Room composition;
- Neural Market Map composition;
- typography/spacing/color system;
- general button/control placement where it still represents a real action.

The implementing team MUST change or remove frontend behavior that conflicts with the Final PRD.

### 1.1 The ZIP is design authority, not data/behavior authority

Do not implement a prototype behavior simply because it exists in JSX.

Examples of prototype residue that MUST NOT survive production:

- random stock prices;
- synthetic candles silently treated as market data;
- crypto/VIX;
- hard-coded IV/OI/GEX/PCR;
- fake indicator hit-rate percentages;
- fake AI indicators;
- fake harmonic win rates;
- localStorage as the authoritative portfolio/config/auth store;
- Guest Trader/Create Account;
- fake SOC2 copy;
- direct browser model/API-key patterns;
- naked option selling;
- frontend-generated CIO conviction;
- dead "Export", "Clone", "Send to CIO", "Track Whale", etc.;
- fake pipeline progress when backend is missing.

### 1.2 Supersede the old handoff

Move the ZIP's existing handoff to:

```text
docs/archive/ENGINEERING_HANDOFF_PROTOTYPE.md
```

Prepend:

```text
SUPERSEDED — DO NOT IMPLEMENT FROM THIS DOCUMENT.
See ENGINEERING_HANDOFF_FINAL.md and ApexTrade_PRD_Final_Reconciled.md.
```

### 1.3 Screenshot policy

The `screenshots/` folder is **visual reference only**.

Do not restore an old route, mock metric, crypto feature, Backtesting/Strategy Lab screen, old agent count, or obsolete workflow merely because it appears in a screenshot.

---

## 2. Final Product Contract in One Page

### Supported

- U.S.-listed stocks and ETFs;
- options strategies on eligible stock/ETF underlyings;
- real Alpaca Basic IEX equity data;
- real Alpaca indicative options data;
- SEC fundamentals;
- FRED macro/rates/calendar;
- Alpha Vantage earnings calendar;
- Alpaca News + optional Marketaux;
- shared $100,000 USD paper ledger;
- 23-agent hierarchy;
- local Ollama specialists;
- Claude Directors/CIO within $10/month total hard budget;
- Risk veto;
- multi-leg options;
- persistent private Copilot conversations;
- War Room;
- Neural Market Map;
- real Risk/Post-Trade reports.

### Not supported

- live money;
- crypto;
- forex;
- futures;
- commodities;
- VIX/index trading;
- naked equity shorts;
- undefined-risk short options;
- social sentiment;
- dark-pool/sweep/dealer-positioning claims without a future real source;
- public signup;
- guest/demo mode in production;
- fake data as fallback.

---

## 3. Package Inventory

### 3.1 Root

```text
index.html
app.css
ENGINEERING_HANDOFF.md        # superseded
.thumbnail
uploads/
screenshots/
js/
```

### 3.2 JSX source files

```text
app.jsx
charts.jsx
config.jsx
data.jsx
indicators.jsx
portfolio.jsx
quant.jsx
screens_agent.jsx
screens_agent2.jsx
screens_analyst.jsx
screens_auditor.jsx
screens_auth.jsx
screens_bridge.jsx
screens_copilot.jsx
screens_dashboard.jsx
screens_modules.jsx
screens_neural.jsx
screens_options.jsx
screens_research.jsx
screens_risk.jsx
screens_settings.jsx
screens_trading.jsx
screens_warroom.jsx
screens_workspace.jsx
ui.jsx
ui_teams.jsx
```

All were reviewed. File-specific instructions are in §8.

---

## 4. Source-of-Truth and State Ownership

### 4.1 Organization-shared state

Backend/Postgres authority:

```text
fund
cash/NAV
positions/orders/trades
risk policy
execution policy
agent config
scheduler config
provider policy
Claude budget
pipeline runs/results
CIO recommendations
War Rooms
circuit breaker
reports
audit
```

### 4.2 User-private state

Backend/Postgres authority:

```text
current focus symbol
personal watchlist
continuous-monitor opt-outs
appearance preferences
chart timeframe/preferences
indicator presets
drawings/annotations
Copilot conversations
notification preferences
alert read state
```

### 4.3 Redis/Valkey

Cache/pub-sub only.

Do not make it the only owner of:

- circuit breaker;
- spend counters;
- pipeline result;
- paper orders;
- user conversations.

---

## 5. Frontend Adapter Strategy

The original two seams are retained as compatibility/protected adapters for their actual domains.

### 5.1 Config

```js
ApexConfig.backend = {
  load: async () => api.get("/api/config"),
  save: async (cfg) => api.put("/api/config", cfg)
};
```

`ApexConfig` should represent **organization-shared policy**, not personal UI preferences.

Move personal settings to a user-preferences adapter.

### 5.2 Pipeline

Production backend owns orchestration.

Preferred adapter:

```js
ApexPipeline.backend = {
  run: async (symbol, context) => api.post("/api/pipeline/runs", { symbol, ...context }),
  get: async (runId) => api.get(`/api/pipeline/runs/${runId}`),
  cancel: async (runId) => api.post(`/api/pipeline/runs/${runId}/cancel`)
};
```

The frontend subscribes to run updates.

Do not loop through stages in the browser.

Do not simulate successful progress if backend is unavailable.

### 5.3 Add dedicated adapters

Recommended small global objects/modules:

```text
ApexAuth
ApexMarket
ApexPortfolio
ApexWatchlist
ApexAnnotations
ApexAlerts
ApexCopilot
ApexWarRoom
ApexNeural
ApexReports
ApexProviders
ApexAudit
ApexUserPrefs
```

These may be thin fetch/WebSocket wrappers. Do not contort them into `ApexConfig`.

---

## 6. Recommended Backend API Surface

Names may be refined, but domain separation and behavior should remain.

### 6.1 Auth

```text
POST /api/auth/login
POST /api/auth/logout
POST /api/auth/refresh
POST /api/auth/forgot-password
POST /api/auth/reset-password
POST /api/auth/totp/setup
POST /api/auth/totp/verify
GET  /api/me
```

No production `/signup`.
No Guest Trader endpoint.

### 6.2 User preferences/watchlist

```text
GET  /api/me/preferences
PUT  /api/me/preferences

GET  /api/me/watchlist
POST /api/me/watchlist/items
DELETE /api/me/watchlist/items/{symbol}
PUT  /api/me/watchlist/items/{symbol}/monitoring
```

### 6.3 Organization config

```text
GET /api/config
PUT /api/config
GET /api/config/revisions
PUT /api/config/agents/{agent_id}
```

### 6.4 Market/reference

```text
GET /api/market/assets/search?q=
GET /api/market/assets/{symbol}
GET /api/market/quotes/{symbol}
GET /api/market/bars/{symbol}
GET /api/market/options/{symbol}/expirations
GET /api/market/options/{symbol}/chain
GET /api/market/news
GET /api/market/earnings
GET /api/market/macro
GET /api/providers/health
WS  /ws/market
```

All asset search must reject unsupported classes.

### 6.5 Pipeline

```text
POST /api/pipeline/runs
GET  /api/pipeline/runs/{run_id}
POST /api/pipeline/runs/{run_id}/cancel
GET  /api/pipeline/runs?symbol=&limit=
WS   /ws/pipeline/{run_id}
```

### 6.6 Agents/directives

```text
GET /api/agents
GET /api/agents/{id}
PUT /api/config/agents/{id}
GET /api/directives
POST /api/directives
DELETE /api/directives/{id}
```

No rename/clone endpoint in MVP.

### 6.7 Portfolio/orders

```text
GET  /api/portfolio
GET  /api/portfolio/positions
GET  /api/portfolio/orders
POST /api/portfolio/orders
POST /api/portfolio/positions/{id}/close
POST /api/portfolio/reset
```

`POST /portfolio/reset` requires explicit confirmation payload/reason.

### 6.8 Risk

```text
GET  /api/risk/snapshot
GET  /api/risk/circuit-breaker
POST /api/risk/circuit-breaker/clear
GET  /api/risk/dis
GET  /api/risk/var
POST /api/reports/risk
```

### 6.9 War Room

```text
GET  /api/warrooms
GET  /api/warrooms/{id}
POST /api/warrooms/{id}/acknowledge
POST /api/warrooms/{id}/stand-down
POST /api/warrooms/{id}/apply
```

### 6.10 Neural Map

```text
GET /api/neural-map?lens=correlation
GET /api/neural-map?lens=theme
GET /api/neural-map?lens=lead_lag
PUT /api/neural-map/tags/{symbol}    # organization manual override
```

### 6.11 Copilot

```text
GET  /api/copilot/conversations
POST /api/copilot/conversations
GET  /api/copilot/conversations/{id}
POST /api/copilot/conversations/{id}/messages
POST /api/copilot/conversations/{id}/archive
WS   /ws/copilot/{conversation_id}
```

Copilot message response can emit structured action cards:

```text
message
pipeline_run
war_room
directive
navigation
trade_ticket_prefill
watchlist_confirmation
report_reference
```

### 6.12 Alerts/reports/audit

```text
GET  /api/alerts
POST /api/alerts/{id}/read
POST /api/alerts/read-all
GET  /api/reports
GET  /api/reports/{id}/download
POST /api/reports/post-trade
GET  /api/audit
```

---

## 7. WebSocket/Event Contracts

### 7.1 Market

```json
{
  "type": "quote",
  "symbol": "NVDA",
  "source": "ALPACA_IEX",
  "timestamp": "...",
  "bid": 0,
  "ask": 0,
  "last": 0,
  "stale": false
}
```

### 7.2 Pipeline

```json
{
  "type": "pipeline.stage",
  "run_id": "uuid",
  "stage": "RISK_APPROVAL",
  "status": "COMPLETED",
  "detail": "Risk envelope approved",
  "payload_ref": "uuid"
}
```

Other types:

```text
pipeline.queued
pipeline.started
pipeline.joined
pipeline.stage
pipeline.warroom
pipeline.completed
pipeline.no_trade
pipeline.failed
pipeline.canceled
```

### 7.3 Alerts

```text
alert.created
alert.updated
circuit_breaker.halted
circuit_breaker.cleared
warroom.created
warroom.resolved
```

Frontend reconnect MUST fetch authoritative current state after reconnect.

---

## 8. File-by-File Frontend Instructions

This section is intentionally prescriptive. It is meant to prevent the downstream team from re-discovering the audit.

---

### 8.1 `js/app.jsx`

#### Preserve

- shell;
- Sidebar/Topbar/Tape visual composition;
- Command Palette;
- PipelineBar component style;
- route model unless explicitly removed below.

#### Replace/correct

1. Remove synthetic/random ticker ticking.
2. Tape data comes from real backend market state.
3. Remove all crypto/VIX symbols.
4. Auth state comes from backend session, not `localStorage`.
5. Load the full canonical 23-role state from backend rather than initializing only a partial subset.
6. `focusSymbol` becomes per-user/session state backed by user preferences, not org config.
7. Replace `FUND ADMIN · ROOT` with named desk-member identity.
8. Remove orphan/deprecated `agents` and `strategy` routing unless a current navigation path genuinely needs them.
9. Do not calculate a flat frontend consensus that bypasses division hierarchy. Display backend-provided consensus/Director/CIO state.
10. `PipelineBar` subscribes to a real persisted backend run.
11. On backend unavailable, show `Pipeline unavailable`; do not fake successful stage timing.

#### Acceptance

- User A can focus NVDA while User B focuses MSFT.
- Reload/reconnect does not lose current valid backend pipeline state.
- No `Math.random()` drives production finance values.

---

### 8.2 `js/config.jsx`

#### Preserve

- public `ApexConfig` API pattern where convenient;
- schema/deep-merge concept for shared organization config;
- pub/sub for local UI re-rendering.

#### Replace/correct

1. Remove localStorage as authoritative config.
2. Remove fake fallback pipeline timing.
3. Split organization config vs per-user preferences.
4. Use ET/exchange calendar, not a hard-coded `09:30-16:00 EST` string as trading logic.
5. Update final risk defaults from PRD.
6. Lock Paper Trading Only and Risk Approval Required.
7. Add scheduler controls:
   - lightweight default 5m, 1–15m;
   - full-committee eligibility default 30m, 15–120m.
8. Add $10 total Anthropic hard budget.
9. Add provider/data-mode policies.
10. `autoHedge` means proposal through normal workflow, never bypass.
11. CPI/event rules are risk restrictions/advisories, not magical auto-liquidation bypasses.

---

### 8.3 `js/data.jsx`

This file contains agent identity/config/catalog prototype data and must be cleaned carefully.

#### Preserve

- canonical visual identities/codenames/colors where desired;
- team grouping;
- output display shape;
- fixed 23-role organization.

#### Replace/correct

1. `cio_leader` is the one canonical CIO ID. Remove legacy duplicate `cio` behavior.
2. Correct count: 23 = 5 Claude formal + 17 Ollama + 1 deterministic.
3. Rename/re-scope Flow role to **Market Flow & Volatility Analyst** while preserving visual identity if desired.
4. Remove unsupported descriptions:
   - social/Reddit/X sentiment;
   - dark pool;
   - sweeps;
   - whale tracking;
   - dealer positioning;
   - proprietary flow;
   - unsupported short-interest/institutional ownership claims.
5. Update Trading team:
   - Strategy Architect;
   - Trader;
   - Trading Director live chain;
   - Post-Trade Auditor explicitly asynchronous.
6. Update `FLOW_STAGES` copy to final stage semantics.
7. Remove crypto/VIX from ticker/demo constants.
8. Empty data arrays are acceptable when they represent "awaiting backend"; do not replace with demo values.
9. `AGENT_CONTROLS` must contain only real controls with backend effects.
10. Remove direct specialist `Send to CIO` semantics.

---

### 8.4 `js/portfolio.jsx`

This is not production-ready as a ledger despite having useful math.

#### Preserve

- Black-Scholes math only after unit validation;
- normal CDF utility;
- some presentation helpers if useful.

#### Replace

1. LocalStorage ledger → backend/Postgres shared ledger.
2. NAV/base assumptions → $100,000 starting shared fund.
3. Remove random spot movement.
4. Remove crypto volatility branches.
5. Remove hard-coded risk-free rate.
6. FRED rate supplied by backend.
7. Alpaca real option expirations/contracts primary.
8. `baseIV()/buildChain()` become degraded theoretical fallback only.
9. Support equities.
10. Support `positions` with `position_legs`.
11. Support `orders` with `order_legs`.
12. Add collateral/max-loss calculations.
13. Cash-settle expiration.
14. Add idempotent order commit.
15. Do not seed demo trades.

#### Important

Do not use frontend-generated option prices as authoritative execution state.

---

### 8.5 `js/quant.jsx`

#### Preserve conditionally

- UT Bot implementation if validated and still desired;
- zigzag/harmonic geometry if unit-tested.

#### Replace/correct

1. `UNIVERSE` must no longer be a fixed 38-symbol stock/ETF/crypto list with stale reference prices.
2. Symbol search uses backend asset search.
3. Remove all crypto classes.
4. `harmonicStats()` seeded-random output is forbidden.
5. Harmonic statistics either:
   - query real stored backtest/outcome history; or
   - show `Insufficient history`/hide.
6. Sector/theme metadata comes from backend/reference data.

---

### 8.6 `js/indicators.jsx`

This is a critical remediation file.

#### Preserve

- Indicator Library UI;
- panes/overlay integration;
- drawing layer code;
- correctly implemented indicator functions after tests.

#### Mandatory corrections

1. Remove all hard-coded `success` percentages from production display until real history exists.
2. Remove `aiSeries()` synthetic AI values.
3. `ai_*` indicators read persisted backend outputs:
   - conviction → CIO;
   - regime → Macro;
   - consensus → hierarchical agreement;
   - news → News;
   - volatility → real Flow/volatility output;
   - POP → deterministic strategy POP;
   - risk → Risk Director/engine.
4. SMA 200 requires real 200-observation lookback.
5. Implement true Ichimoku or hide/unavailable.
6. Implement true MFI or hide/unavailable.
7. Real Volume Profile or hide/unavailable.
8. IV Rank requires actual IV history. If the free feed/history cannot support it correctly, mark unavailable.
9. OI comes from real provider data only.
10. GEX cannot be a fixed number; if reliable dealer-side methodology cannot be supported, mark unavailable.
11. PCR requires a defensible real put/call volume/OI definition.
12. Never compute one indicator by substituting an unrelated metric under that indicator's label.

#### Static CI gate

Flag direct literal returns such as:

```js
"POC hold"
"34"
"+38%"
"−$1.2B"
"0.52"
```

in production indicator evaluation.

---

### 8.7 `js/charts.jsx`

This is one of the most reusable files.

#### Preserve

- candlestick rendering;
- overlays/bands/panes;
- Heikin-Ashi rendering where correct;
- gauges/sparks.

#### Requirement

Feed only validated real candles/derived indicators.

No market-data generation belongs in this renderer.

---

### 8.8 `js/ui.jsx`

#### Preserve

- `Icon`, `Panel`, `Stat`, `Pill`, `Signal`, `WeightBar`, `Spark`, etc.;
- general `SystemFocusBar` design.

#### Change `SystemFocusBar`

1. CTA text `Run Committee`.
2. Per-user focus.
3. real backend pipeline state.
4. do not render on Post-Trade Auditor if semantically unnecessary.
5. while selected War Room is OPEN/DELIBERATING, show War Room-specific actions rather than generic new run action.
6. asset search/options must be stock/ETF only.
7. status badges distinguish:
   - `PAPER TRADING`;
   - actual equity source (`IEX/ALPACA`);
   - `INDICATIVE OPTIONS`;
   - `THEORETICAL` fallback;
   - stale/degraded.

---

### 8.9 `js/ui_teams.jsx`

#### Preserve

- TeamAccordion visual.

#### Requirement

Inputs come from real backend team/agent state.

Do not show fake reliability/confidence when missing.

Use `Insufficient history`/`Not available`.

---

### 8.10 `js/screens_auth.jsx`

Critical security/truthfulness cleanup.

#### Remove

- Create Account;
- Guest Trader;
- demo terms;
- hard-coded example user;
- fake market ticker;
- crypto;
- `SOC 2` claim;
- short 4-character password behavior;
- "spin up a simulated fund in seconds" copy.

#### Implement

- Sign In;
- Forgot Password via Resend;
- optional TOTP flow;
- 12+ password minimum;
- real backend error handling;
- named user session.

The page may retain the same visual layout, but any market data displayed before login must be genuinely sourced from an approved public backend route. Simplest MVP: remove the fake ticker content.

---

### 8.11 `js/screens_dashboard.jsx`

#### Preserve

- layout;
- NAV hero;
- KPI cards;
- Intelligence Contribution;
- calendar/risk panel placement.

#### Replace

- fake NAV/equity curve;
- `SIMULATED SANDBOX` phrasing that conflates paper account and market data;
- fake/current random metrics.

#### Production

- paper NAV/equity from ledger;
- real quote source badge;
- upcoming macro calendar from FRED;
- earnings calendar from Alpha Vantage when configured;
- unavailable states if provider absent;
- no crypto/VIX.

---

### 8.12 `js/screens_workspace.jsx`

High-value screen; preserve its design.

#### Replace/correct

1. `DEFAULT_WL` prototype symbols → backend personal watchlist.
2. Remove BTC/ETH/crypto strings.
3. `localStorage` watchlist/indicator state → backend user preferences.
4. chart candles → real Alpaca bars/stream.
5. drawings → per-user backend annotations.
6. arbitrary symbol add → backend validation.
7. `System focus` is per user.
8. `Execute Trade` → `Run Committee`.
9. static/decorative intelligence layers → real agent/evidence overlays or remove unavailable ones.
10. frontend CIO blend → remove. Display actual backend CIO/Director state.
11. `SIMULATED CHART DATA` → actual source/staleness badge.
12. indicator pane uses remediated indicators.
13. Explainability Center uses stored recommendation/evidence.
14. harmonic stats only from real history.
15. no fake "agreement" constants in default watchlist.

#### Watchlist add

If a user/Copilot asks to add ARM:

- validate via Alpaca asset;
- ensure U.S. stock/ETF;
- explicit confirmation if prompted through Copilot;
- add to that user's watchlist;
- scheduler union updates accordingly.

---

### 8.13 `js/screens_options.jsx`

#### Preserve

- chain/table aesthetic;
- Greeks/strategy desk layout;
- symbol/expiration flow.

#### Replace

1. stock/ETF only symbol picker.
2. real Alpaca eligible contracts/expirations.
3. indicative quote badges.
4. Black-Scholes fallback only as explicit theoretical mode.
5. remove naked single-leg Sell-to-Open behavior.
6. build multi-leg strategy ticket.
7. show:
   - legs;
   - qty;
   - debit/credit;
   - max loss;
   - max profit where bounded;
   - collateral;
   - Greeks;
   - Theoretical POP;
   - pricing mode;
   - risk validation.
8. allow approved covered/cash-secured structures.
9. final submit uses backend paper order endpoint.

---

### 8.14 `js/screens_analyst.jsx`

#### Preserve

- division overview;
- agent cards;
- tab/workspace structure.

#### Replace

- generic placeholder metrics with real outputs;
- unsupported agent descriptions;
- direct/flat consensus assumptions.

Analyst Director synthesis is authoritative for the division.

Technical Scanner scans the organization scheduler universe, ranks opportunities, and exposes selected-symbol detail; it does not randomly scan the entire market in MVP.

---

### 8.15 `js/screens_agent.jsx`

#### Preserve

- visual News and Technical workspaces where their components are useful.

#### Remove/correct

- Rename action;
- fake heatmaps/feed rows;
- unsupported sources;
- any metric without source.

News = Alpaca News + optional Marketaux.

Technical = real bars/indicators only.

---

### 8.16 `js/screens_agent2.jsx`

Contains Flow/Macro detail.

#### Flow

Re-scope to **Market Flow & Volatility Analyst**.

Allowed signals can include:

- relative volume;
- volume acceleration;
- VWAP relationship;
- accumulation/distribution;
- option volume/OI when real;
- IV/skew/term structure where data supports it;
- Greeks;
- liquidity;
- real put/call ratios where derivable.

Remove/unavailable:

- Dark Pool Prints;
- Sweeps;
- Dealer Positioning;
- unsupported GEX claims;
- Track Whale.

#### Macro

Use:

- FRED series;
- FRED release calendar;
- Alpha Vantage earnings calendar;
- real event metadata.

No fake Fed/earnings state.

---

### 8.17 `js/screens_research.jsx`

#### Preserve

- Bull/Bear debate visual layout;
- Research Director page.

#### Remove

- direct `Send to CIO`;
- fake export/toast-only export.

All results route through Research Director then normal pipeline.

If a generic Export is not implemented with product value, hide it. Real required exports are Risk and Post-Trade Audit.

---

### 8.18 `js/screens_risk.jsx`

#### Preserve

- risk visual shell/cards;
- correlation shield presentation.

#### Implement

- real risk defaults;
- risk envelope;
- projected post-trade metrics;
- real VaR;
- real DIS;
- real position/portfolio/event/options risk state;
- deterministic Compliance rule table;
- circuit breaker status;
- `Clear Halt` with reason/confirmation;
- Risk Report generation.

Remove fake calibration/metrics.

Risk-reducing close remains possible while halted.

---

### 8.19 `js/screens_trading.jsx`

The current semantics need correction.

#### Live Trade Construction

Display:

1. Strategy Architect
2. Trader Agent
3. Trading Director

Post-Trade Auditor is not a live voter.

#### Copy

Strategy Architect:

```text
Strategy construction · sizing within approved risk envelope
```

Trader:

```text
Paper execution planning · entry/exit · simulated fill
```

Trading Director:

```text
Trade construction oversight · execution-plan synthesis
```

CIO Review is separate after internal post-construction validation.

Remove live `Auditor WR` KPI or similar pre-trade Auditor performance claim.

---

### 8.20 `js/screens_auditor.jsx`

#### Preserve

- visual audit/report screen.

#### Implement

- backend closed-trade history;
- outcome attribution;
- real execution score;
- rolling agent reliability only after sufficient history;
- alpha-decay only when data supports it;
- real `Generate Report`.

#### Remove

- global `Run Committee` CTA;
- fake win rates/metrics;
- arbitrary agent weight adjustments without policy.

Trade Auditor may propose future tuning recommendations, but weight changes remain explicit/audited configuration actions.

---

### 8.21 `js/screens_bridge.jsx` — Command Center

This file is visually important and behaviorally dense.

#### Preserve

- network visualization;
- CIO core;
- agent node/cards;
- Agent Console panel shape.

#### Correct network

Final logical chain:

```text
Analyst specialists → Analyst Director
Research specialists → Research Director
Risk specialists + Compliance → Risk Director
Trading specialists → Trading Director
Directors → orchestration/CIO according to pipeline
Risk envelope precedes Trade Construction
Trade Construction → internal post-check → CIO Review
Post-Trade Auditor sits after execution, not in live arrows
```

Do not imply CIO constructs or validates the trade before Risk/Trading.

#### Agent Console

Remove/replace dead/unsupported actions:

- Rename;
- Clone;
- direct Send to CIO;
- Track Whale;
- Dark Pool;
- Sweeps;
- Dealer Model;
- no-op Maximize if not implemented.

Keep `Send Directive`, but it MUST create a backend audited directive.

Agent mode controls:

- Active;
- Shadow;
- Paused.

Prevent pausing Directors/CIO/Compliance.

---

### 8.22 `js/screens_warroom.jsx`

The visual composition is strong; reuse it.

#### Replace semantics

From generic macro/crisis bunker to material disagreement event.

Show:

- event selector;
- symbol/run;
- trigger;
- disagreeing agents/directors;
- evidence;
- confidence/agreement;
- risk status;
- CIO deliberation;
- final directive;
- lifecycle status;
- history.

Use existing actions:

- Acknowledge Directive;
- Stand Down.

Applying CIO recommendation can resolve as APPLIED.

Do not show generic Run Committee while selected event is OPEN/DELIBERATING.

Risk veto cannot be overturned.

---

### 8.23 `js/screens_neural.jsx`

#### Preserve

- constellation/network visual;
- lens UI.

#### Replace

Current static sector geometry/links.

Backend supplies:

```text
nodes
sector
industry
themes
correlation edge
lead-lag association edge
edge strength
observation count
freshness
```

Node universe:

```text
scheduler/watchlist union + open positions
```

No crypto/VIX.

Never label lead/lag as causation.

---

### 8.24 `js/screens_copilot.jsx`

This requires an additive functional expansion but can retain its design.

#### Current prototype limitations to remove

- disposable conversation;
- browser-direct model pattern;
- no conversation list;
- no persistence;
- no action protocol;
- no directive lifecycle.

#### Production design

Add in the current style:

- New Chat;
- history list/sidebar/drawer;
- conversation title;
- reopen/continue;
- message streaming;
- CIO freshness/source context;
- Committee progress card;
- War Room card;
- directive card;
- watchlist confirmation;
- trade-ticket prefill/navigation.

#### Request behavior

Classify:

1. Ask/Audit
2. Investigate/Delegate
3. Operator Directive

Examples:

`What do you think about PLTR?`
- use fresh stored intelligence first;
- do not automatically spend on full committee unless explicit fresh-analysis intent.

`Look into ARM`
- explicit investigation;
- can dispatch.

`Run Committee on MSFT`
- full pipeline.

`Buy 100 NVDA`
- do not silently submit;
- explain/prefill paper ticket.

`Clear the halt`
- explain and navigate to Risk screen; user performs audited action.

#### Hierarchy

User talks only to CIO.

Narrow delegated subtask may use selected relevant hierarchy.

Only full Committee creates actionable `CIORecommendation`.

#### Conversations

Private per user.

Complete transcript stored in conversation DB.

Audit stores action references, not every message duplicate.

---

### 8.25 `js/screens_settings.jsx`

Major cleanup.

#### Remove provider options that are not approved baseline

- Polygon;
- Finnhub;
- Binance;
- generic TradingView provider selector;
- simulation sandbox as a production market-data provider.

#### Show operational health

- Alpaca equities;
- Alpaca indicative options;
- Alpaca News;
- FRED;
- SEC EDGAR;
- Alpha Vantage earnings;
- Marketaux optional;
- Anthropic;
- Ollama;
- Resend;
- Postgres/Redis if helpful under diagnostics.

#### Security

Never show secret values.

Low-level backend wiring diagnostics → `DEV_MODE`.

#### Execution

- Paper Trading Only = locked on.
- Risk Approval Required = locked on.
- autoExecute = configurable.
- no casual arbitrary buying-power editor.

#### Scheduler

Controls:

```text
Continuous Monitoring
Lightweight interval 1–15m, default 5m
Full Committee eligibility 15–120m, default 30m
queue/load health
```

#### Claude budget

Show:

```text
month spend / $10
scheduled/event bucket
Copilot bucket
user Committee/War Room bucket
remaining
budget exhausted state
```

The $10 total is hard by default.

#### Currency

USD only; remove EUR/GBP selector.

#### Notifications

In-app + email.

Remove Mobile Push until a real provider exists.

---

### 8.26 `js/screens_modules.jsx` — Alerts

#### Current

Component-local arrays/state.

#### Production

- backend-persisted alerts;
- organization event;
- per-user read status;
- real alert rules;
- marking read persists;
- email preferences per user.

Every alert rule toggle must change a backend rule/preference, not only local state/toast.

---

## 9. `index.html` and `app.css`

### 9.1 `app.css`

Treat as visual authority.

Do not broadly rewrite.

Add styles only for required production states/components:

- Chat history/action cards;
- source/freshness badges;
- unavailable/stale/degraded states;
- locked settings;
- War Room event selector/history;
- budget meter;
- multi-leg ticket additions.

### 9.2 `index.html`

Preserve no-build architecture unless implementation team explicitly proposes a separately approved migration.

Requirements:

- pin CDN versions;
- SRI;
- CSP-compatible load;
- no secrets;
- self-host existing fonts where licensing permits, especially for LAN resilience;
- Caddy serves the frontend.

---

## 10. Backend Service Responsibilities

Recommended internal modules.

### `MarketService`

- Alpaca IEX stream;
- REST bars/assets;
- options chain/quotes;
- source/freshness normalization;
- stream priority;
- cache.

### `FundamentalService`

- SEC ticker/CIK mapping;
- submissions;
- XBRL;
- cached metrics.

### `MacroService`

- FRED series;
- FRED releases;
- Treasury rate;
- cached natural cadence.

### `EarningsService`

- Alpha Vantage once/few times daily;
- full upcoming calendar cached and filtered locally.

### `NewsService`

- Alpaca News primary;
- Marketaux optional;
- dedupe;
- untrusted-input normalization.

### `AgentOrchestrator`

- roles;
- prompts;
- output schemas;
- mode/quorum;
- one retry;
- hierarchy;
- evidence refs.

### `PipelineOrchestrator`

- full run;
- joins;
- cancellation;
- stages;
- War Room trigger;
- post-construction validation;
- persistence.

### `RiskEngine`

- limits;
- VaR;
- DIS;
- gamma stress;
- compliance;
- circuit breaker.

### `PortfolioLedger`

- $100k shared fund;
- equity/options positions;
- orders;
- fills;
- collateral;
- expiry settlement;
- reset.

### `Scheduler`

- personal-watchlist union;
- open-position monitoring;
- lightweight cadence;
- escalation;
- budget gate;
- queue.

### `CopilotService`

- conversations;
- message classification;
- stored-state Q&A;
- delegation;
- directives;
- action cards;
- budget routing Haiku/Sonnet.

### `WarRoomOrchestrator`

- trigger thresholds;
- controlled participant context;
- deliberation;
- resolution.

### `ReportService`

- deterministic Risk/Post-Trade exports.

### `CostService`

- price table;
- pre-call reservation;
- actual token posting;
- monthly hard cap;
- soft buckets.

---

## 11. Pipeline Implementation Detail

### 11.1 Analysis

Run required Analyst specialists.

Technical Scanner may rank scheduler-universe symbols; selected symbol receives detailed output.

Analyst Director synthesizes valid Active specialist outputs.

### 11.2 Research Debate

Bull and Bear receive approved Analyst synthesis/evidence, not unrestricted cross-agent chat.

Research Director synthesizes.

### 11.3 Risk Approval

Risk roles consume thesis plus authorized portfolio data.

Compliance deterministic.

Risk Director outputs envelope/veto.

### 11.4 Trade Construction

Only if Risk permits.

Strategy Architect builds structure inside envelope.

Trader adds entry/exit/order/slippage logic.

Trading Director synthesizes final candidate.

### 11.5 Internal post-construction validation

Not a sixth visible stage.

Validate exact candidate.

If failed, pipeline records rejection/reconstruction reason.

### 11.6 CIO Review

CIO receives compact Director syntheses, risk envelope, validated candidate, key evidence refs.

Can:

- accept;
- reject;
- reduce.

Cannot:

- increase size/risk;
- change to unvalidated legs;
- override veto.

---

## 12. Options Engineering Contract

### Primary data mode

`ALPACA_INDICATIVE`

### Fallback

`THEORETICAL`

### Leg schema

Use an array; never rely on only `strike`/`strike_short`.

### Strategies

Implement through leg templates/rules, not a one-off branch per screen.

### Risk

For every option candidate determine:

- net debit/credit;
- max loss;
- max profit when bounded;
- collateral;
- aggregate Greeks;
- Theoretical POP;
- DTE;
- liquidity/freshness;
- post-trade portfolio risk.

### Expiration

Backend job cash-settles at intrinsic.

---

## 13. Neural Map Engineering Contract

### Correlation

- 60 daily aligned sessions;
- minimum 40 common observations;
- no edge if insufficient.

### Lead/Lag

Use documented statistical association method.

Persist:

```text
source_symbol
target_symbol
lag_days
association_score
sample_count
window
computed_at
```

UI must say association.

### Tags

Controlled taxonomy + manual override.

Do not regenerate via LLM each render.

---

## 14. War Room Engineering Contract

### Trigger engine

Default configurable thresholds from PRD.

### Controlled context

Do not let specialists subscribe to one another globally.

The orchestrator assembles participant outputs into a War Room context.

### Persistence

Every event stores:

- trigger;
- participants;
- evidence;
- deliberation turns/summaries;
- CIO directive;
- Risk veto if present;
- user resolution.

### UI

Multiple open events; one selected.

---

## 15. Copilot Engineering Contract

### Model routing

Routine CIO conversation → cheaper Claude candidate by default.

Formal Committee/Director/CIO judgment → Sonnet 5.

### Budget preflight

Before any paid call:

1. estimate request cost;
2. compare monthly hard cap;
3. reserve;
4. call;
5. record actual;
6. release adjustment.

### Intent/action classification

Prefer deterministic/structured model output:

```json
{
  "class": "ASK_AUDIT|INVESTIGATE|DIRECTIVE",
  "needs_fresh_run": false,
  "needs_full_committee": false,
  "symbol": "NVDA",
  "requested_action": null
}
```

### No hidden action

Every state-mutating action produces a visible action card/result and an audit entry.

Watchlist add requires explicit yes.

Trade submit is not an ordinary chat side effect.

---

## 16. Cost-Control Implementation Checklist

The cost goal is not a comment; it is an acceptance requirement.

### Free/local first

- Alpaca Basic only;
- FRED;
- SEC;
- Alpha Vantage free calendar;
- Marketaux free optional;
- Resend free;
- local Ollama;
- local Postgres/Redis/Caddy;
- local embeddings if needed.

### Reduce Claude spend

- event-gated escalation;
- no 20-symbol 5-Claude sweep every 30 minutes;
- prompt caching;
- compact Director packets;
- evidence IDs instead of raw evidence repetition;
- Haiku routine CIO chat;
- local scanner before paid escalation;
- deterministic reports;
- no paid embeddings.

### Budget state

Expose real spend in Settings.

When exhausted, show fail-visible degraded state.

---

## 17. Security Migration Checklist

Before internal launch:

- [ ] Remove browser-stored API secrets.
- [ ] Remove browser-direct Anthropic call.
- [ ] Remove Guest/Create Account.
- [ ] Replace localStorage auth.
- [ ] Hash passwords securely.
- [ ] Refresh-token rotation/revocation.
- [ ] Resend reset.
- [ ] Optional TOTP.
- [ ] Backend-only provider keys.
- [ ] Caddy boundary.
- [ ] Ollama not publicly published.
- [ ] Postgres/Redis not publicly published.
- [ ] CSP.
- [ ] SRI.
- [ ] secret scanning.
- [ ] declared SEC user agent.
- [ ] prompt-injection tests.
- [ ] action audit.
- [ ] backup/restore.

---

## 18. Anti-Fabrication Final Sweep Checklist

Run this manually and with static checks before launch.

### Market/UI

- [ ] No `Math.random()` changes prices, signals, IV, OI, or finance state.
- [ ] No hard-coded stock price shown as current.
- [ ] No crypto/forex/VIX in search/tape/watchlist/options.
- [ ] Every quote has source/timestamp.
- [ ] Every options quote says Indicative or Theoretical as applicable.
- [ ] No fake calendars.

### Indicators

- [ ] No hard-coded hit rate.
- [ ] No AI series generated from RSI/ATR and presented as model output.
- [ ] True SMA 200.
- [ ] True Ichimoku.
- [ ] True MFI.
- [ ] True Volume Profile.
- [ ] IV Rank only with actual IV history.
- [ ] OI only from source.
- [ ] PCR only from real definition.
- [ ] GEX unavailable unless methodology/data are defensible.
- [ ] harmonic performance from real history or unavailable.

### Agents

- [ ] No fake confidence.
- [ ] No fake calibration/reliability.
- [ ] No unsupported social/dark-pool/sweep/dealer claims.
- [ ] No direct specialist-to-CIO bypass.
- [ ] No agent Rename/Clone.
- [ ] Agent controls have real effects.

### Portfolio/Risk

- [ ] No seeded demo trade.
- [ ] No fake NAV.
- [ ] No hard-coded 4.5% rate.
- [ ] Risk values from engine.
- [ ] Risk veto cannot be overridden.

### Buttons

- [ ] Every visible button has a tested effect.
- [ ] Toast-only prototype controls removed.
- [ ] Real Risk Report.
- [ ] Real Post-Trade Report.
- [ ] No dead Export/Maximize/Clone.

---

## 19. Database Migration Priorities

Recommended order:

1. auth/users;
2. org config + user preferences;
3. watchlist/annotations;
4. market cache/timeseries;
5. pipeline runs/stages;
6. agent outputs/evidence;
7. risk/circuit breaker;
8. portfolio/order/legs;
9. Copilot conversations/directives;
10. War Rooms;
11. alerts/read;
12. reports;
13. spend ledger.

Migrate existing localStorage only if the user explicitly needs prototype state preserved. Do not migrate prototype fake/demo finance data.

---

## 20. Testing/Acceptance Mapping

### Frontend contract tests

- Config adapter shape.
- Pipeline adapter/run event shape.
- Market DTOs.
- Multi-leg DTOs.
- Copilot action cards.

### Playwright

Test every production navigation and control.

Examples:

- login/reset;
- per-user focus isolation;
- watchlist add/remove;
- Run Committee;
- pipeline reconnect;
- risk veto;
- open trade ticket;
- options multi-leg;
- War Room resolution;
- new Copilot chat/history;
- directive creation;
- invalid crypto symbol rejection;
- budget exhausted;
- Clear Halt;
- report download.

### Mathematical fixtures

Compare indicator/risk/options math against trusted fixture values.

Do not assert today's prototype output when the prototype itself is known wrong.

---

## 21. Delivery Definition of Done

The implementation is not complete merely when the frontend "looks connected."

Before handoff to users:

1. every PRD decision is implemented or explicitly marked out-of-scope;
2. no known fake production financial data remains;
3. every visible production action works;
4. all unsupported asset classes are gone;
5. all 23 roles and authority paths are correct;
6. options use real listed contracts primarily;
7. risk envelope + post-construction validation work;
8. CIO cannot exceed Risk;
9. private Copilot chat/history works;
10. War Room/history works;
11. Neural Map uses real metrics;
12. real reports download;
13. $10 Anthropic cap is tested;
14. Claude exhaustion is fail-visible;
15. Postgres backup/restore is tested;
16. 20+ symbol scheduler/load test passes;
17. 2–5 concurrent user test passes;
18. screenshots/old handoff are clearly non-authoritative.

---

## 22. Final Instruction to the Implementation Team

Do not spend engineering time redesigning the frontend.

Spend engineering time making the **existing design tell the truth**.

When a prototype component is visually excellent but behaviorally wrong:

- keep its shell;
- replace its data source;
- correct its label;
- wire its action;
- enforce its backend contract;
- display unavailable/degraded rather than fabricate.

When a prototype component has no real product purpose:

- remove or hide it.

When a required behavior has no exact current control:

- add the smallest existing-style component necessary.

The final target is not "the ZIP with a backend attached."

The target is **the ApexTrade product defined by the Final PRD, expressed through the visual language of the ZIP.**

---

*End of Final Engineering Handoff.*
