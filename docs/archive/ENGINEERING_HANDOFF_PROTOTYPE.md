SUPERSEDED — DO NOT IMPLEMENT FROM THIS DOCUMENT.
See ENGINEERING_HANDOFF_FINAL.md and ApexTrade_PRD_Final_Reconciled.md.

---

# ApexTrade — Engineering Handoff & Backend Integration Guide

Status: frontend prototype, UI/UX considered final. Zero mock/demo agent data ships in this build — every AI-derived value renders "—" / "Not available" / "Not Connected" until real data is wired in. This document tells the implementing team exactly what exists, what's real math vs. placeholder, and the two integration seams that make every control in the app functional without touching a single screen file.

---

## 1. What this build is (and isn't)

ApexTrade is a **multi-agent AI investment committee** UI: 23 named AI agents organized into 4 divisions feed a central "Apex CIO" that makes the final trade decision. The frontend is a static, no-build React app (React 18 UMD + Babel-in-browser, no bundler) — see `index.html` for the full script load order.

**What is real, working code today (not mocked):**
- A complete client-side charting engine (canvas candlesticks, 27 technical indicators, harmonic pattern detection, UT Bot signals) — real math, currently fed by deterministic synthetic price data.
- A complete Black-Scholes options pricing engine with real Greeks.
- A full paper-trading ledger (positions, cash, order history) persisted to `localStorage`.
- A persisted, backend-ready **configuration store** (`ApexConfig`) that every toggle/slider/console in the app reads from and writes to.
- A global **pipeline engine** (`ApexPipeline`) that drives the 5-stage decision flow (Analyst → Research → Risk Approval → Trade Construction → CIO Review) from any screen.

**What is intentionally empty (not mocked, not faked):**
- All agent confidence scores, health telemetry, outputs, and natural-language synthesis (`null` / `[]` / `"Not Connected"` in `js/data.jsx`).
- The CIO's final recommendation (`RECO = null`).
- News, options-flow, macro-calendar, opportunity/threat, correlation, and audit feeds (all empty arrays / `null`).
- The AI Copilot's chat — it only replies if `window.claude.complete` exists; otherwise it says so.

**What is real market-adjacent data but simulated prices:**
- `TICKERS` (topbar tape) and the chart/options engines run on seeded-random synthetic OHLCV series (`genCandles`), clearly labeled "SIMULATED" in the UI. The 38-symbol universe (`UNIVERSE` in `js/quant.jsx`) uses real tickers/names/sectors with hardcoded reference prices.

---

## 2. Tech stack & file map

No build step. `index.html` loads React/ReactDOM/Babel from a CDN, then each `.jsx` file as `<script type="text/babel">`, in this order (order matters — later files depend on globals set by earlier ones via `Object.assign(window, {...})`):

```
data.jsx            → domain model: agents, teams, math utilities, formatters
config.jsx          → ApexConfig + ApexPipeline (the two backend seams)
ui_teams.jsx        → <TeamAccordion> shared component
ui.jsx              → icons, <Panel>, <Stat>, <Pill>, <EmptyState>, <SystemFocusBar>
charts.jsx          → <CandleChart> canvas engine, <RadialGauge>, <SentimentGauge>
indicators.jsx      → indicator catalog/math, <IndicatorLibrary>, <DrawingLayer>
quant.jsx           → UT Bot, zigzag/harmonic pattern detection, symbol universe
portfolio.jsx       → Black-Scholes engine, Portfolio (paper-trading) store
screens_auth.jsx    → sign-in screen
screens_bridge.jsx  → Command Center (network viz + per-agent console)
screens_dashboard.jsx
screens_workspace.jsx  → Trading Workspace (main charting + CIO panel)
screens_options.jsx    → Options Desk (+ shared <SymbolPicker>)
screens_agent.jsx / screens_agent2.jsx → per-agent workspace bodies (News/Tech/Flow/Macro) + <AgentDetail>
screens_analyst.jsx    → Analyst Division hub
screens_modules.jsx    → Alert Center
screens_risk.jsx       → Risk Division hub
screens_warroom.jsx    → War Room
screens_neural.jsx     → Neural Market Map
screens_copilot.jsx    → AI Copilot
screens_settings.jsx   → Settings
screens_auditor.jsx    → Post-Trade Auditor
screens_research.jsx   → Research Division hub
screens_trading.jsx    → Trading Division hub
app.jsx             → shell, router (string-based, no URL routing), top-level state, <PipelineBar>
```

Every file ends with `Object.assign(window, { ... })` — this is the module system. There is no `import`/`export`; everything is a global. Keep this pattern when adding files, or introduce a real bundler as a separate migration (out of scope here).

State/styling conventions worth knowing:
- All colors come from CSS custom properties in `app.css` (`--cyan`, `--up`, `--down`, `--news`, `--tech`, `--flow`, `--macro`, etc). Settings → Appearance rewrites `--cyan*` variables live via `document.documentElement.style.setProperty`.
- `localStorage` keys in use: `apex_user` (auth), `apex_config_v1` (ApexConfig), `apex_portfolio_v2` (Portfolio), `apex_wl` / `apex_inds_v2` (Workspace watchlist/indicators).

---

## 3. Core domain model: the Investment Committee

### 3.1 Divisions and the 5-stage pipeline

| Stage (`FLOW_STAGES[i].k`) | Division | Members |
|---|---|---|
| `Analysis` | Analyst Division | Analyst Director + 7 specialists |
| `Research Debate` | Research Division | Research Director + Bull/Bear Researchers |
| `Risk Approval` | Risk Division | Risk Director + 6 risk agents (veto authority) |
| `Trade Construction` | Trading Division | Strategy Architect (sizing) |
| `CIO Review` | — | Apex CIO (final decision + execution) |

`TEAMS` in `js/data.jsx` groups agents by division (`analyst`, `research`, `risk`, `trading`) each with a `leader` and `members[]`. `ALL_AGENTS` is the flat list of all 23 agents (used for the network graph, health lists, counts — **always derive counts from `ALL_AGENTS.length`, never hardcode "22" or "23"**, per a fixed regression).

### 3.2 The 23 agents

| id | Name | Division | Codename | Notes |
|---|---|---|---|---|
| `analyst_dir` | Analyst Director | Analyst | TEAM-01 | Team leader, synthesizes 7 specialists |
| `news` | News Analyst | Analyst | INTEL-01 | Base 4 |
| `tech` | Tech Analyst | Analyst | INTEL-02 | Base 4 |
| `flow` | Flow Analyst | Analyst | INTEL-03 | Base 4 |
| `macro` | Macro Analyst | Analyst | INTEL-04 | Base 4 |
| `fundamental` | Fundamental Analyst | Analyst | INTEL-05 | |
| `sentiment` | Sentiment Analyst | Analyst | INTEL-06 | |
| `tech_scanner` | Technical Scanner | Analyst | INTEL-07 | |
| `research_dir` | Research Director | Research | TEAM-02 | Arbitrates bull/bear |
| `bull_researcher` | Bull Researcher | Research | INTEL-BULL | |
| `bear_researcher` | Bear Researcher | Research | INTEL-BEAR | |
| `risk_dir` | Risk Director | Risk | TEAM-03 | Veto authority |
| `pos_risk` | Position Risk Agent | Risk | RISK-01 | |
| `port_risk` | Portfolio Risk Agent | Risk | RISK-02 | |
| `event_risk` | Event Risk Agent | Risk | RISK-03 | |
| `opts_risk` | Options Risk Agent | Risk | RISK-04 | |
| `compliance` | Compliance & Guardrail | Risk | RISK-05 | |
| `corr_shield_ag` | Correlation Shield | Risk | RISK-06 | |
| `cio_leader` | Apex CIO | (core) | CORE | Final decision + execution |
| `trading_dir` | Trading Director | Trading | TEAM-04 | Execution oversight |
| `strategy_arch` | Strategy Architect | Trading | TRADE-01 | Sizing/construction |
| `trader` | Trader Agent | Trading | TRADE-03 | Execution/fills |
| `trade_auditor` | Trade Auditor | Trading | TRADE-02 | Post-trade audit |

Only the base 4 (`news/tech/flow/macro`) are surfaced in the top bar/App state as `agents` (`AGENTS` in data.jsx, wired through `App`'s `agents` state) — these are the ones with dedicated per-agent workspace pages (`screens_agent.jsx`/`screens_agent2.jsx`) and appear in the sign-in screen's ticking-confidence loop conceptually. All 23 are addressable individually via `ApexConfig.agent(id)` / `ApexConfig.setAgent(id, patch)` regardless.

### 3.3 The Agent object shape (what the UI expects)

Every agent object in `data.jsx` — and every object the backend should eventually produce — has this shape:

```ts
{
  id: string,                 // stable slug, see table above
  name: string,
  codename: string,
  glyph: string,               // single Unicode glyph, decorative
  role: string,                // one-line role description
  color: string,                // CSS var reference, e.g. "var(--news)"
  hex: string,                  // resolved hex for canvas/SVG drawing
  blurb?: string,               // long-form description (base 4 + extra 3 analysts only)

  confidence: number | null,    // 0-100. null = "not connected" (renders "—")
  contribution: number,         // 0-100 design-time weight into the CIO blend
                                 // (overridable per-agent via ApexConfig; see §4)

  health: {
    status: "Not Connected" | "Online" | "Paused" | "Shadow" | "Degraded",
    uptime: number | null,      // %
    latency: number | null,     // ms
    signalsToday: number | null,
    calib: number | null,       // calibration score, e.g. 0.90
    load: number | null,        // 0-100, drives the LOAD meter
  },

  outputs: Array<{ name: string, value: string, state: "bull"|"bear"|"neutral"|"warn", pct?: number }>,
  indicators: Array<{ k: string, v: string, s: "bull"|"bear"|"neutral"|"warn", w: number }>, // 0-100 meter width
  synthesis: string | null,     // one-paragraph natural-language explanation, rendered as prose
}
```

**`health.status` vs. the operator's `tune.status`** — these are two different concepts the UI already distinguishes:
- `health.status` should be pushed by the backend/runtime and represents *actual* connectivity/operational state.
- `tune.status` (`Active` | `Shadow` | `Paused`) lives in `ApexConfig.agent(id).status` and represents the *operator's configured desired mode*, set from the Command Center console (`AgentConsole` in `screens_bridge.jsx`). The frontend currently mirrors a Paused/Shadow tune into `health.status` for display continuity when no backend is present — a real backend should treat `tune.status` as an instruction (respect it when deciding whether to run the agent at all) and report actual `health.status` independently.

### 3.4 Team-leader `outputs` vs. member `outputs`

`TeamAccordion` (`ui_teams.jsx`) and `AgentHero`/`AgentOverviewCard` render up to 4 `outputs` per agent as small stat tiles (e.g. NVDA Tech Analyst might show `{name:"Trend", value:"Bullish", state:"bull"}`, `{name:"RSI", value:"62", state:"bull"}`). This is a generic, per-agent free-form array — there is no fixed schema per agent type beyond `{name, value, state}`. Decide the specific output fields per agent in the backend design (e.g. News Analyst might emit `Sentiment`/`Catalyst Score`/`Filing Alerts`/`Social Velocity`; Position Risk Agent might emit `Max Position`/`Current Exposure`/`Breach Count`/`Largest Name`).

---

## 4. The two backend integration seams

This is the most important section for the implementing team. **Every interactive control in the app already writes to one persisted store; nothing is component-local throwaway state.** Wiring a backend requires implementing exactly two objects — no screen file needs to change.

### 4.1 `ApexConfig` — configuration persistence (`js/config.jsx`)

A single JSON document is the source of truth for: fund profile, risk policy, notifications + alert rules, appearance, market-data feed toggles, security settings, execution policy, the system-wide focus symbol, and **every agent's tuning** (operating mode, risk appetite, decision speed, CIO contribution weight, signal sensitivity, module toggles, custom sliders/segments, and the operator's directive command log).

```js
// Full document shape (see DEFAULT_CONFIG in config.jsx):
{
  version: 1,
  focusSymbol: string | null,     // system-wide symbol every division analyses
  fund: { name, currency, buyingPower, tradingHours },
  risk: { maxPos, maxGamma, dailyStop, maxNames, autoHedge, flatCPI },
  notify: { inApp, email, push, rules: { [ruleName]: boolean } },
  appearance: { accent, density, motion, glow },
  data: { feeds: { [feedId]: boolean }, keys: {} },
  security: { twoFactor, sessionTimeout },
  execution: { autoExecute, requireRiskApproval, paperOnly },
  agents: { [agentId]: AgentConfig },   // see §3.3-adjacent shape below
}

// AgentConfig (DEFAULT_AGENT_CONFIG):
{
  status: "Active" | "Shadow" | "Paused",
  risk: "Conservative" | "Moderate" | "Aggressive",
  speed: "Slow" | "Medium" | "Fast",
  contribution: number | null,   // null = fall back to the agent's data.jsx default
  sensitivity: number,           // 0-100
  toggles: string[],             // enabled module/source labels (agent-specific catalog, see AGENT_CONTROLS)
  sliders: { [key]: number },
  segs: { [key]: string },
  log: Array<{ t: string, text: string }>,  // operator directive history, most-recent-first, capped at 8
}
```

**API to implement:**
```js
ApexConfig.backend = {
  load: async () => serverConfigJSON,     // called once on app boot; replaces local config
  save: async (config) => { /* POST to your API */ },  // called debounced (400ms) on every change
};
```
- `ApexConfig.get()` / `.update(patch)` / `.agent(id)` / `.setAgent(id, patch)` / `.allAgents()` / `.export()` are the read/write API already used throughout the app (Settings, Command Center console, all `SystemFocusBar` instances).
- `ApexConfig.export()` returns exactly what `save()` receives — visible live in **Settings → Backend Wiring** with a "Copy JSON" button, useful for contract testing.
- Until `backend.load/save` are set, everything persists to `localStorage` only (`apex_config_v1`).

**Suggested REST mapping** (not prescriptive, but matches the shape 1:1):
```
GET  /api/config                  → returns the full config document
PUT  /api/config                  → accepts a full or partial document (server should deep-merge)
GET  /api/config/agents/:id       → single agent's config
PUT  /api/config/agents/:id       → patch one agent's config (status/contribution/etc.)
```

### 4.2 `ApexPipeline` — the 5-stage decision run (`js/config.jsx`)

A global (app-wide, not per-screen) state machine. "Execute Trade" on **any** `SystemFocusBar` (present on all 13 top-level screens) calls the same `runPipeline(symbol)` in `app.jsx`, which calls `ApexPipeline.run(symbol)`. A `<PipelineBar>` fixed to the bottom of the shell (`app.jsx`) shows live progress on every page, including a halted/veto state.

```js
ApexPipeline.backend = {
  runStage: async (stageKey, ctx) => ({ ok: boolean, detail?: string, payload?: any }),
};
```
- Called once per stage, **in order**: `"Analysis"` → `"Research Debate"` → `"Risk Approval"` → `"Trade Construction"` → `"CIO Review"` (exact strings come from `FLOW_STAGES[i].k` in `data.jsx` — do not hardcode elsewhere).
- `ctx = { symbol, config, agentConfigs, results, stageIndex }` — `config` is `ApexConfig.get()`, `agentConfigs` is `ApexConfig.allAgents()`, `results` is the array of prior stages' `{stage, ok, detail, payload}`.
- Return `{ ok: false, detail }` to **halt** the pipeline (e.g. a Risk Division veto) — the UI immediately shows the halt at that stage, with `detail` displayed as the reason, on both `<PipelineBar>` and the calling screen's CIO panel.
- Without a `runStage` implementation, the pipeline still animates through all 5 stages on a fixed timer (700ms/stage) so the UX can be demoed, but nothing is actually computed and every stage reports `"No backend connected — stage not executed."`.
- `ApexConfig.get().execution` (`paperOnly`, `requireRiskApproval`, `autoExecute`) should be read and honored by your `runStage` implementation — the UI does not enforce these; they are policy flags for the backend.

**Suggested REST/WS mapping:**
```
POST /api/pipeline/run { symbol }               → kicks off a run, returns a run id
GET  /api/pipeline/runs/:id                      → poll status (or use SSE/WebSocket for stage-by-stage push)
WS   /api/pipeline/runs/:id/stream                → { stage, ok, detail, payload } events, one per stage
```
If you push over WebSocket, have `runStage` await a promise that resolves when the matching stage event arrives — no other change needed.

---

## 5. Screen-by-screen inventory

Route ids are the string keys switched on in `App()` (`js/app.jsx`). "Reachable via" notes routes not in the left nav (`NAV` in `app.jsx`) — they still exist and render correctly, just aren't top-level nav items.

### `command` — Command Center (`screens_bridge.jsx`)
Compass-layout network graph of all 23 agents around a central CIO core, N/W/S/E grouped by division (`ALL_NODE_POS`, hand-tuned SVG coordinates — **do not regenerate programmatically**, positions are verified to sit inside their division's ellipse). Clicking any node opens `<AgentConsole>` (a drawer) with the full tuning UI described in §4.1. KPI strip, Agent Health list, Opportunity Radar, Threat Detection, Market Regime, System Confidence, Digital Twin are all empty-state until backend-fed.
- **Real:** node click → console → `ApexConfig.setAgent()` round-trip. SVG animation (pulses, flow-link particles) is decorative CSS/SVG, not data-driven.
- **Needs backend:** `agent.confidence`, `agent.health`, `OPPORTUNITIES[]`, `THREATS[]`, `REGIMES[]`, a "Digital Twin" scenario feed (currently no data shape defined — product should specify).

### `dashboard` — Fund Dashboard (`screens_dashboard.jsx`)
Executive overview: NAV hero (currently no equity history — needs a time series), sentiment, KPI strip, open positions (from the real `Portfolio` paper-trading store — not fake), Intelligence Contribution (`TeamAccordion` per division), Economic/Earnings calendars (empty), Risk Snapshot (empty).
- **Real:** the "Open Positions" table is genuinely fed by the same `Portfolio` singleton used on the Options Desk — trade there and it appears here.
- **Needs backend:** NAV/equity history endpoint for the hero chart, sentiment score, economic/earnings calendar feed, risk snapshot summary.

### `workspace` — Trading Workspace (`screens_workspace.jsx`)
The main charting environment: watchlist (persisted to `localStorage`), full drawing toolset (trend/fib/rect/long-short R:R/measure/pen/text — all real, self-contained), indicator library (27 real indicators + 7 fake "AI Indicators", see §7.3), agent intelligence "layers" toggle (news/tech/flow/macro — currently draws static decorative zones, not data-driven), `SystemFocusBar` + `DecisionFlow` pipeline strip, CIO Indicator Application panel (blends indicator signals — real math on simulated candles), Signal Contribution list (links to divisions), Explainability Center (empty).
- **Real:** charting, drawing tools, indicator math, watchlist, symbol search.
- **Simulated:** the actual candle data (`genCandles`) — swap for a real OHLCV feed and every indicator/pattern/signal computation works unchanged.
- **Needs backend:** `layers` zones/levels should come from the relevant agent's actual output (support/resistance from Tech Analyst, gamma/OI walls from Flow Analyst) instead of the current formulaic placeholder derived from the visible candle range. CIO Recommendation panel needs `RECO`. Explainability Center needs a "why" narrative from the CIO.

### `options` — Options Desk (`screens_options.jsx`)
Full option chain (real Black-Scholes pricing off a synthetic spot+IV), order ticket, positions/activity blotter, account panel with **editable** cash balance (calls `Portfolio.setCash`).
- **Real:** BS pricing/Greeks, order placement/closing logic, P&L math, all persisted via `Portfolio`.
- **Simulated:** `spot` price (`Portfolio.spot`, a random-walk off `symMeta().px`) and `baseIV()` (seeded-random implied vol). Replace both with a real quotes/IV feed; `buildChain()`'s math (strike ladder, skew curve shape) can stay as a starting point or be replaced by a real chain from your options data vendor.
- **Needs backend:** real spot quotes, real option chain (or real IV surface to drive the existing BS engine), real order routing (currently local-only paper trades).

### `analyst` — Analyst Division (`screens_analyst.jsx`)
Tabs: Division Overview + one tab per of the 7 analyst agents (News/Tech/Flow/Macro get bespoke workspace bodies from `screens_agent.jsx`/`screens_agent2.jsx`; Fundamental/Sentiment/Technical Scanner fall back to `GenericAnalystWorkspace`, which renders whatever is in `agent.outputs`/`agent.indicators`/`agent.synthesis`).
- **Needs backend:** per-agent `outputs`, `indicators`, `synthesis`, `health`, `confidence` for all 7; a Director-level synthesis for the Analyst Director.

### `research` — Research Division (`screens_research.jsx`)
Tabs: Division Central, Research Director, Bull Researcher, Bear Researcher. All bodies are `EmptyState` placeholders today (`RESEARCH = null` in data.jsx).
- **Needs backend:** bull/bear thesis text, a director "weighted verdict", confidence scores for all 3 agents.

### `risk` — Risk Division (`screens_risk.jsx`)
Tabs: Division Central (shows the **live, real** `riskPolicy` from `ApexConfig` under "Configured Risk Policy" — this is genuinely wired), Risk Director, and one tab per of the 6 risk agents + a dedicated Compliance rulebook page and Correlation Shield matrix page.
- **Real:** the risk policy limits shown are the actual configured values from Settings.
- **Needs backend:** VaR, active breaches, DIS score, portfolio beta, per-agent outputs/synthesis for all 6 risk agents, compliance rule evaluation results, correlation matrix data (`CORR_SHIELD` shape currently undefined — product should specify: likely a symbol×symbol correlation grid + cluster groupings + a stress-test scenario).

### `trading` — Trading Division (`screens_trading.jsx`)
Tabs: Division Central, Trading Director, Trader Agent, Strategy Architect, Post-Trade Auditor (embeds the full `screens_auditor.jsx` component as a tab).
- **Needs backend:** trade construction log, position sizing grid, R:R analysis, and outputs/synthesis for all 4 trading agents. See `audit` below for the auditor.

### `audit` (reachable via Trading Division's "Post-Trade Auditor" tab, not top-level nav) — `screens_auditor.jsx`
Trade outcome log, attribution, agent reliability scores, alpha decay model, strategy effectiveness — all empty (`AUDIT_TRADES = []`, `AGENT_RELIABILITY = []`).
- **Needs backend:** a closed-trade audit feed with per-trade attribution to the agents that contributed to the decision, and a reliability score per agent computed from historical accuracy.

### `war` — War Room (`screens_warroom.jsx`)
Crisis/event mode: live agent debate, real-time confidence bars (reuses the 4 base agents' `confidence`), market reactions, scenario projections, CIO directive — all empty.
- **Needs backend:** an event-triggered feed (e.g. FOMC/CPI print) that populates a live debate transcript and scenario branches.

### `neural` — Neural Market Map (`screens_neural.jsx`)
A static force-free constellation of the 38-symbol universe grouped by sector, with a "lens" selector (Consensus/Momentum/Flow/News/Macro) that currently does nothing (all nodes render neutral gray — no scoring engine is connected).
- **Important:** this is **not** a separate agent. It's meant to be a visualization surface over whichever agent's signal the user selects as the "lens." The `LENSES` array in `screens_neural.jsx` already maps each lens to the agent that should back it (e.g. `momentum` → `tech`).
- **Needs backend:** per-symbol, per-lens numeric score (e.g. `{symbol, lens, score: 0-100}` for all 38×5 combinations, or computed on demand) to drive node size/color.

### `copilot` — AI Copilot (`screens_copilot.jsx`)
Genuinely functional chat shell: if `window.claude.complete` exists it calls it and renders the response; if not, it says the CIO isn't connected. No scripted fallback dialogue.
- **Needs backend:** either keep the `window.claude.complete(prompt)` contract (a single string in, a string reply out) or replace `send()`'s implementation with a real chat completion endpoint call — it's isolated to one function.

### `settings` — Settings (`screens_settings.jsx`)
Fully wired to `ApexConfig` (see §4.1) except **Market Data** connectors and **API Keys**, which are genuinely inert until a backend exists (there's nothing to connect to yet — enabling a feed here only flips a config flag). **Backend Wiring** tab documents the two seams live and shows/copies the exact JSON `save()` would receive.

### `agents` (reachable only if `route` is set programmatically — not in nav; `goAgent()` now redirects to `analyst` instead) — `screens_agent2.jsx`'s `<AgentDetail>`
A legacy tabbed per-agent view for the base 4 agents, superseded in the nav by the `analyst` route's tab system but still functional and still using the same agent objects. **Recommend either removing this route or repointing it to something else** — it's dead code from the user's perspective but not broken.

### `strategy` (reachable only programmatically, not in nav) — `<StrategyArchitect>` in `screens_trading.jsx`
Same component is also mounted as the "Strategy Architect" tab inside `trading`. **Recommend removing the standalone route** — it's redundant with the tab.

---

## 6. The simulated market/quant/portfolio engine (keep, replace inputs only)

This entire layer is real, tested-shape financial math. **The math does not need to change** — only its inputs (currently synthetic/seeded-random) need to become real market data. Treat this as "swap the data source, keep the function signatures."

| Module | Function(s) | What it does | What's fake today |
|---|---|---|---|
| `data.jsx` | `genCandles(n, seed, base, vol)` | Generates OHLCV bars via a seeded PRNG (`rng`) | Everything — replace with a real historical/streaming OHLCV fetch keyed by symbol+timeframe |
| `data.jsx` | `ema/rsiSeries/sma/vwap/stddev/bollinger/atr/supertrend/macd/stochastic` | Standard TA math | Nothing — real, generic math over any candle array |
| `indicators.jsx` | `INDICATOR_CATALOG` (27 entries), `evalIndicator`, `computeRender` | Indicator definitions + per-indicator signal evaluation ("bull"/"bear"/reading) | Nothing structurally fake — `success` (hit-rate %) per indicator is a hardcoded design-time number, should become a real backtested stat if you want it accurate |
| `indicators.jsx` | `aiSeries()`, the 7 `ai_*` catalog entries | **Formulaic placeholders** dressed as "AI Indicators" (◇ CIO badge) — computed from RSI/ATR/price position, NOT from any agent or model | **Replace entirely** with real per-symbol model outputs (`ai_conviction`, `ai_regime`, `ai_consensus`, `ai_news`, `ai_volforecast`, `ai_pop`, `ai_risk`) before shipping — currently the most misleading part of the codebase if left as-is, flagged here explicitly |
| `quant.jsx` | `utBot()` | ATR trailing-stop signal system | Nothing — real, generic |
| `quant.jsx` | `zigzag()`, `detectHarmonic()`, `HARMONIC_TEMPLATES` | Swing-pivot + 6-pattern harmonic (XABCD) geometry detection | Nothing structurally fake — works on any OHLC series |
| `quant.jsx` | `harmonicStats()` | Per-symbol historical pattern win-rate table | **Fully fake** (seeded-random). Replace with a real backtest-results query, or remove the panel |
| `quant.jsx` | `UNIVERSE` (38 symbols) | Symbol/name/sector/reference-price list | Real tickers/names/sectors; `px` is a hardcoded stale reference price — wire to a real quote/reference-data service |
| `portfolio.jsx` | `bs()`, `normCdf/normPdf` | Black-Scholes price + Greeks | Nothing — real, production-grade formula (uses `RISK_FREE = 0.045`, should become a live rate) |
| `portfolio.jsx` | `baseIV()` | Per-symbol implied vol | **Fake** (seeded-random by symbol class). Replace with real IV (from a quotes vendor or your own vol surface) |
| `portfolio.jsx` | `buildExpiries()`, `buildChain()` | Expiry ladder + full option chain construction | Structurally fine as a fallback; ideally replaced by a real chain from an options data vendor, or keep `buildChain`'s math and feed it a real spot + real IV surface instead of `baseIV()` |
| `portfolio.jsx` | `Portfolio` singleton | Paper-trading ledger: cash, positions, closed trades, orders | **This is a real, legitimate paper-trading feature**, not mock data — it's a fully working simulated brokerage. Decide product-side whether real trading replaces it, sits alongside it as a "paper mode," or is fed live quotes while keeping simulated fills |

---

## 7. Known gaps / product decisions needed (not bugs)

1. **Per-agent console controls** (`AGENT_CONTROLS` in `data.jsx`) only have bespoke definitions for `news`/`tech`/`flow`/`macro`. All other 19 agents fall back to a generic `DEFAULT_CONTROLS` set (Active Modules / CIO weight / Signal sensitivity / Confidence threshold / Risk appetite / Decision speed) in `screens_bridge.jsx`. Decide whether each division's agents need bespoke control catalogs (e.g. Position Risk Agent's meaningful sliders are probably "max position %" and "breach sensitivity," not "signal sensitivity").
2. **Correlation Shield's data shape** (`CORR_SHIELD`) is undecided — likely a symbol×symbol matrix + cluster groupings + a stress-test scenario, but no schema exists yet in the frontend.
3. **Digital Twin** (Command Center panel) has no defined data shape — likely a set of named scenarios each with a probability and short description (the old removed mock had "Bull/Base/Bear Case" — that structure is a reasonable starting contract: `{name, probability, note}[]`).
4. **`agent.outputs`/`agent.indicators` are free-form** (`{name,value,state}` / `{k,v,s,w}`) with no fixed schema per agent type — backend/product should agree on the specific fields per agent before building the data pipeline, using the current UI's generic renderer as the constraint (max ~4 outputs fit the tile grid cleanly).
5. **Two orphaned routes** (`agents`, `strategy`) exist in `app.jsx`'s switch but aren't reachable from the left nav — recommend deleting them in a follow-up cleanup pass since their content is fully duplicated by `analyst` and the Trading Division's "Strategy Architect" tab respectively.

---

## 8. Non-goals — do not change without a design conversation

- The compass-layout Command Center node positions (`ALL_NODE_POS`) are hand-verified to sit inside their division ellipses — don't regenerate them from a layout algorithm without re-verifying containment at every node radius.
- The 5-stage pipeline names/order (`FLOW_STAGES`) are referenced by exact string in `ApexPipeline` and multiple screens — renaming a stage requires updating `FLOW_STAGES` only (everything else reads from it), but do not change the *number* of stages without redesigning `<PipelineBar>` and `<DecisionFlow>`.
- The "Not Connected" / "—" / "Not available" empty-state convention is intentional per explicit product direction (no fabricated data, ever) — new screens/features should follow the same `EmptyState` component pattern rather than inventing placeholder copy.
- Do not reintroduce randomized/interval-driven fake "confidence ticking" on agents — the pipeline's simulated stage delays (700ms/stage, used only when no `runStage` backend is set) are the one intentional exception, and are clearly labeled as inert in the UI.
