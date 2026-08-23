# ApexTrade — Final Product & Engineering Requirements Document
## Multi-Agent AI Investment Committee — Cost-Bounded Institutional Paper Trading Platform

| | |
|---|---|
| **Status** | Final — reconciled after full PRD review, clarification rounds, and complete frontend ZIP audit |
| **Date** | 2026-08-23 |
| **Trading Mode** | Paper trading only, permanently. No live capital or broker order routing in any phase. |
| **Primary Asset Scope** | U.S.-listed stocks and ETFs only; options only on eligible supported stock/ETF underlyings |
| **Explicitly Excluded Assets** | Crypto, forex, futures, commodities, VIX/index trading, and any unsupported asset class |
| **Deployment** | Local-first, LAN-only, Docker Compose on one GPU-equipped machine |
| **Users** | 2–5 named users, one shared organization/desk |
| **Starting Paper NAV** | $100,000 USD |
| **External API Cost Goal** | $0–$10/month; Anthropic hard ceiling defaults to $10/month total |
| **Frontend Policy** | Preserve the existing visual design/UX/layout; modify behavior, labels, integrations, data plumbing, and small interaction surfaces as required for truthfulness and correctness |
| **Source Package** | Existing ApexTrade frontend ZIP plus this PRD and the Final Engineering Handoff |

---

## 0. How to read this document

This document is the **behavioral, data, security, and engineering authority** for ApexTrade.

The existing frontend ZIP remains the **visual-design authority**. Its layout, design language, information density, card system, navigation structure, chart presentation, War Room aesthetic, Neural Market Map aesthetic, and general interaction patterns should be preserved wherever they remain applicable. However, prototype behavior in that ZIP is **not authoritative**.

Where the current frontend conflicts with this PRD, engineers MUST preserve the visual intent while correcting the implementation. This includes, but is not limited to:

- mock/demo/fake/random/hard-coded data;
- mislabeled or mathematically incorrect indicators;
- crypto/forex/VIX references;
- localStorage-backed authoritative state;
- dead buttons or toast-only actions;
- unsupported vendor selections;
- obsolete agent controls;
- misleading auth/security claims;
- incorrect pipeline ordering;
- frontend-generated pseudo-CIO intelligence;
- synthetic values presented without explicit theoretical/degraded labeling;
- UI copy that promises unavailable data sources or capabilities.

### 0.1 Source-of-truth precedence

When two artifacts disagree, use this order:

1. **This Final PRD**
2. **Final Engineering Handoff**
3. Approved backend schemas and migrations derived from this PRD
4. Existing frontend source code as a visual/interaction reference
5. Screenshot/reference assets as visual references only
6. Superseded prototype handoff/older PRD copies — historical only

The existing `ENGINEERING_HANDOFF.md` from the ZIP is superseded and MUST be archived or clearly labeled **DO NOT IMPLEMENT FROM THIS DOCUMENT**.

### 0.2 Requirement identifiers

- `FR-####` = functional requirement
- `NFR-####` = non-functional/security/reliability/cost requirement

Requirement IDs in this final document are authoritative for implementation tickets, acceptance tests, and phase exit criteria.

### 0.3 Production truthfulness principle

**NFR-0001 — Production Truthfulness Requirement.** Every visible numeric value, status, badge, metric, signal, historical statistic, market-data point, recommendation, risk value, agent output, report, relationship edge, alert, and execution state MUST be backed by:

1. a defined authoritative source, or
2. a deterministic documented computation from authoritative source data.

If source data is unavailable, stale, insufficient, unsupported, or invalid, ApexTrade MUST display an explicit `Unavailable`, `Stale`, `Degraded`, `Insufficient history`, or equivalent truthful state. It MUST NOT invent, randomize, silently approximate under an incorrect financial label, or substitute mock data in production.

The only approved production synthetic market-data exception is the explicitly labeled **Black-Scholes theoretical options fallback** described in §13.6.

**NFR-0002 — Functional UI Requirement.** Every interactive control visible in production MUST have a defined and tested system effect. Prototype-only, obsolete, decorative, toast-only, or unsupported controls MUST be implemented, removed, hidden, or disabled with a truthful explanation.

---

## 1. Binding Decision Log

The following decisions are settled. Changing one is a scope change requiring explicit re-review.

| # | Binding decision |
|---|---|
| D1 | ApexTrade is **paper trading only, permanently**. No real-money order routing. |
| D2 | The tradable underlying universe is **U.S.-listed stocks and ETFs only**. No crypto, forex, futures, commodities, VIX, or index trading. |
| D3 | Options are supported only on eligible supported U.S. stock/ETF underlyings. |
| D4 | The organization has **23 canonical agents**: 5 formal Claude judgment roles, 17 Ollama specialists, and 1 deterministic Compliance & Guardrail engine. |
| D5 | The 5 formal Claude roles are the 4 Division Directors plus `cio_leader`. Formal Director/CIO synthesis uses `claude-sonnet-5`. |
| D6 | Routine conversational Copilot use may use a cheaper Claude model, default candidate `claude-haiku-4-5`, while preserving the same CIO identity and policy. |
| D7 | Ollama runs locally in Docker on an NVIDIA GPU; Qwen3 8B Q4_K_M is a benchmark candidate, not an unquestioned final model. |
| D8 | The implementation MAY dynamically allow multiple concurrent Ollama generations when benchmarked hardware/model capacity safely supports it; otherwise use a bounded queue. |
| D9 | Users: 2–5 named accounts, one shared organization/desk, no public signup, no guest login. |
| D10 | MVP uses a single shared `member` role; schema retains a `role` field for future authorization tiers. |
| D11 | Frontend visual design/UX/layout is preserved, but small-to-moderate implementation edits are explicitly allowed for integration, security, data correctness, truthful copy, and missing real interactions. |
| D12 | `ApexConfig.backend` and `ApexPipeline.backend` remain protected compatibility seams for Config and Pipeline respectively; other domains may and should use their own API adapters. |
| D13 | The backend owns the complete five-stage pipeline lifecycle. `ApexPipeline.backend` becomes a thin frontend adapter over backend-owned runs. |
| D14 | Five visible stages remain: **Analysis → Research Debate → Risk Approval → Trade Construction → CIO Review**. No sixth user-facing stage is added. |
| D15 | Risk Approval approves a **risk envelope**, not final option legs. Trading constructs the candidate inside that envelope; a deterministic/risk-engine **post-construction validation** runs before CIO Review. |
| D16 | Strategy Architect → Trader → Trading Director is the live Trade Construction chain. Post-Trade Auditor is asynchronous and never votes pre-trade. |
| D17 | CIO may accept, reject, or reduce an already validated candidate. CIO may never increase approved risk or invent unvalidated execution parameters. |
| D18 | A hard Risk/Compliance veto cannot be overridden by CIO, War Room, Copilot, or operator directive. |
| D19 | Circuit breaker `HALTED` blocks exposure-increasing orders only. Analysis, monitoring, and risk-reducing exits continue. |
| D20 | Low CIO conviction creates `NO_TRADE` for that ticker/cycle, not a global circuit-breaker halt. |
| D21 | Agent structured-output repair/retry maximum is **one retry**, then degrade/fail according to role. |
| D22 | Minimum division quorum is **≥50% of required Active members**. Shadow/Paused members do not satisfy quorum. |
| D23 | `Active` contributes normally; `Shadow` runs/logs but contributes 0 and does not satisfy quorum; `Paused` does not run and does not satisfy quorum. |
| D24 | CIO, all four Directors, and deterministic Compliance cannot be paused in production. |
| D25 | Specialist weights normalize within their division; Director contributions normalize at the CIO layer. Risk veto is non-weighted authority. |
| D26 | Agent names/codenames/roles are fixed. Remove Rename, Clone, and direct specialist → CIO bypass actions. |
| D27 | User directives are audited future-analysis instructions. They never bypass Risk/Compliance or directly mutate risk/system configuration. |
| D28 | Real market data is used wherever available; simulated execution uses the custom paper ledger. |
| D29 | Alpaca Basic is the primary market-data plan. No paid Alpaca plan is required for normal operation. |
| D30 | Alpaca indicative options contracts/strikes/expirations/quotes are primary. Black-Scholes is degraded/offline theoretical fallback only. |
| D31 | The Black-Scholes risk-free input uses a real short-term Treasury rate from FRED, not a hard-coded rate. |
| D32 | Theoretical probability of profit is deterministic from the complete `legs[]` strategy and is labeled **Theoretical POP**. |
| D33 | Supported options include long options, defined-risk debit/credit spreads, iron structures, butterflies, straddles/strangles, covered calls, cash-secured puts, protective puts, and collars. |
| D34 | No naked equity shorts and no undefined-risk short-option positions. |
| D35 | Options expire by simulated cash settlement to intrinsic value in MVP. No early exercise/assignment simulation. |
| D36 | New fills/exposure-increasing execution occurs only during the actual U.S. regular session using the exchange calendar in `America/New_York`; positions may remain overnight. |
| D37 | After-hours manual analysis is allowed; after-hours new order fills are not. |
| D38 | Shared paper portfolio starts at **$100,000 USD**. Any named member may reset it only through an explicit destructive confirmation and audit entry. |
| D39 | USD only. Remove/lock currency choices that imply unsupported conversion. |
| D40 | Lightweight local monitoring is configurable 1–15 minutes, default 5 minutes. Scheduled full-committee eligibility is configurable 15–120 minutes, default 30 minutes, but paid Claude escalation remains event/budget gated. |
| D41 | Organization scheduler universe is the union of symbols where at least one user has not opted out, plus open positions as required for risk monitoring. |
| D42 | Current System Focus is per-user/session, not organization-global. |
| D43 | Personal watchlists, chart preferences, drawings, Copilot conversations, notification preferences, and read/unread alert state are per-user. Fund/risk/execution/agent/scheduler policy is organization-shared. |
| D44 | Same-symbol runs join a fresh matching run only when symbol + config revision + market/input snapshot match and the run started within ~60 seconds; otherwise enqueue a distinct run. |
| D45 | Pipeline cancellation is best effort; scheduled runs cannot be canceled by another user's button and a committed paper order is never undone by pipeline cancellation. |
| D46 | War Room is triggered by **material disagreement**, not every difference of opinion. |
| D47 | War Room is a controlled cross-division exception orchestrated by a `WarRoomOrchestrator`; specialists do not gain permanent cross-division subscriptions. |
| D48 | Multiple War Rooms may exist simultaneously across symbols; events persist to searchable history. |
| D49 | Neural Market Map uses organization watchlist ∪ open positions and real relationship metrics; lead/lag is labeled association, never causation. |
| D50 | Copilot is a persistent, private, per-user CIO conversation interface with ChatGPT/Claude-style new-chat and history behavior. |
| D51 | Copilot can answer/audit, delegate narrow investigations, create audited directives, and trigger full Committee runs from explicit natural language. |
| D52 | Copilot cannot directly perform destructive/privileged actions or submit ordinary conversational text as a paper order. It may prefill/navigate to a trade ticket. |
| D53 | Only a full five-stage committee can produce an actionable `CIORecommendation`; narrow delegated subtasks are informational. |
| D54 | User can analyze a valid stock/ETF not yet on the watchlist. CIO may ask to add it; explicit user confirmation adds it if Alpaca validates eligibility. |
| D55 | Complete Copilot transcripts persist in conversation storage; the permanent audit log stores meaningful actions/references rather than duplicating all chat text. |
| D56 | Production must remove mock/demo/fake/random/hard-coded client-facing data and mathematically mislabeled proxy indicators. |
| D57 | Screenshots are visual references only and may contain obsolete behavior/data. |
| D58 | Real Risk Report and Post-Trade Audit Report exports are in scope; unsupported/dead exports are removed. |
| D59 | Feed health can auto-recover to Healthy after 3 consecutive successful checks, but a desk circuit-breaker halt still requires human clear with reason. |
| D60 | Deployment is LAN-only. Caddy is the recommended reverse proxy/static server/TLS boundary; Postgres/Redis/Ollama stay internal. |
| D61 | Absolute total Anthropic spend across scheduled work, user-triggered committees, Directors, CIO, Copilot, and War Rooms defaults to **$10/month hard maximum**. |
| D62 | When the Anthropic hard cap is exhausted, Claude-dependent operations pause visibly. ApexTrade MUST NOT silently substitute Ollama for Claude Directors/CIO. |
| D63 | Free/local providers and deterministic monitoring continue when the Claude budget is exhausted. |
| D64 | Cost-bounded operation is a first-class requirement; normal production operation should target **$0–$10/month external software/API cost**, excluding electricity and domain ownership. |

---

## 2. Executive Summary

ApexTrade is a local-first, paper-only investment decision-support platform for a 2–5 person desk. It organizes 23 AI/deterministic roles into four divisions—Analyst, Research, Risk, and Trading—under an Apex CIO.

The product is not an autonomous live broker. Its purpose is to:

1. continuously monitor U.S. stocks and ETFs with real free-tier market/fundamental/news/macro data;
2. delegate specialist analysis to low-cost local models;
3. escalate material situations to Claude-backed Directors/CIO within a strict $10/month budget;
4. enforce deterministic portfolio/risk/compliance guardrails;
5. produce fully traceable equity or options paper-trade recommendations;
6. let humans review, question, audit, and optionally execute those recommendations in a shared simulated $100,000 fund.

ApexTrade preserves the existing institutional/science-fiction frontend design while replacing prototype internals with truthful production behavior.

The central governance rule is:

> **Specialists provide evidence. Directors synthesize divisions. Risk approves an envelope or vetoes. Trading constructs within that envelope. Deterministic post-construction validation verifies the actual candidate. CIO may accept/reject/reduce. The paper ledger executes only through approved policy.**

---

## 3. Problem Statement

A multi-agent trading system can fail even when individual models appear competent. ApexTrade is designed around four structural risks.

### 3.1 Cross-signal conflict

Independent specialists can reach opposing conclusions on the same name. Without explicit synthesis and escalation, the system can conceal disagreement rather than resolve it.

### 3.2 Portfolio blindness

A single trade may appear attractive while increasing concentration, factor overlap, correlation, drawdown risk, or option convexity at the portfolio level.

### 3.3 Hallucinated authority

A polished frontend can accidentally turn prototype constants, random numbers, proxy calculations, stale data, or unsupported vendor concepts into apparently authoritative finance signals.

### 3.4 Unbounded inference cost

A naïve 23-agent design that repeatedly invokes paid frontier models across 20+ symbols can create an API bill far above the product's actual value.

ApexTrade addresses these risks through hierarchy, deterministic risk authority, strict source provenance, explicit unavailable/degraded states, local-first inference, and cost-gated escalation.

---

## 4. Vision, Goals, and Non-Goals

### 4.1 Vision

ApexTrade should feel like commanding an institutional AI investment committee from one workstation: dense, explainable, auditable, risk-first, and cost controlled.

### 4.2 Goals

- **G1** — Preserve the existing ApexTrade visual identity and UX while making every production-visible value and control truthful.
- **G2** — Support U.S. stock/ETF research and paper trading, plus options strategies on eligible stock/ETF underlyings.
- **G3** — Use real market, news, macro, earnings, and SEC data on free tiers wherever practical.
- **G4** — Maintain a shared $100,000 USD paper fund for 2–5 named users.
- **G5** — Implement all 23 roles with a defensible hybrid Claude/Ollama/deterministic architecture.
- **G6** — Keep paid inference cost bounded by a hard $10/month Anthropic ceiling by default.
- **G7** — Make every recommendation explainable from stored evidence without requiring another LLM call.
- **G8** — Provide persistent CIO conversations, audited operator directives, War Room conflict resolution, and real Risk/Post-Trade reports.
- **G9** — Keep deployment and maintenance simple enough for one local GPU machine and Docker Compose.

### 4.3 Non-Goals

- **NG1** — Live-money trading or broker order routing.
- **NG2** — Crypto, forex, futures, commodities, VIX/index trading, or multi-asset brokerage.
- **NG3** — Multi-tenant SaaS.
- **NG4** — High-frequency/sub-second trading.
- **NG5** — Kubernetes, cloud-managed databases, hosted vector DBs, or multi-region infrastructure for MVP.
- **NG6** — Paid professional data feeds as a baseline dependency.
- **NG7** — Social-media sentiment, dark-pool prints, sweep feeds, proprietary dealer positioning, or other unavailable premium-flow signals unless a future approved source is added.
- **NG8** — Public registration/guest demo accounts in production.
- **NG9** — UI redesign for aesthetic reasons. Necessary behavioral/data/security edits are allowed.
- **NG10** — Claiming performance, hit rates, agent calibration, or historical effectiveness before real sufficient history exists.

---

## 5. Target Users and State Ownership

### 5.1 Users

**Desk Member — 2–5 named accounts**

Can:

- sign in with an individual account;
- view the shared fund and all system screens;
- use a private CIO Copilot;
- create/continue private Copilot conversations;
- maintain a personal watchlist and chart preferences;
- trigger analysis;
- place/close paper trades;
- tune shared agent configuration;
- change shared risk/execution/scheduler policies;
- acknowledge/resolve War Room events;
- clear a circuit breaker with reason;
- generate Risk and Post-Trade reports;
- reset the paper portfolio with explicit destructive confirmation.

No anonymous/shared login is permitted.

### 5.2 Organization-shared vs. user-private state

| Organization-shared | Per-user/private |
|---|---|
| Fund identity and $100k paper portfolio | Current focus symbol |
| Positions, orders, trades | Personal watchlist |
| Risk/compliance policy | Continuous-monitoring opt-out per personal watchlist symbol |
| Execution policy | Chart timeframe and display preferences |
| Agent configuration/tuning | Indicator presets |
| Scheduler bounds/defaults | Drawing annotations |
| Provider configuration/health | Appearance preferences |
| Claude spend ceiling | Copilot conversations/messages |
| Pipeline runs/results | Notification delivery preferences |
| CIO recommendations | Alert read/unread state |
| War Rooms/history | Personal conversation titles/archive state |
| Market/fundamental/news cache | — |

**FR-5001:** The scheduler universe is the union of organization-relevant open positions and personal-watchlist symbols for which at least one user has not opted out of continuous monitoring.

**FR-5002:** A user's focus symbol MUST NOT change another user's focus symbol.

---

## 6. Existing Frontend Audit — What Is Preserved vs. Replaced

The source ZIP contains a mature visual shell but significant prototype residue.

### 6.1 Preserve

- overall visual identity and CSS;
- navigation composition where still applicable;
- dashboard/card/panel patterns;
- canvas chart renderer;
- drawing-tool interaction model;
- options-chain visual design;
- division workspace layouts;
- Command Center network aesthetic;
- War Room visual composition;
- Neural Market Map visual composition;
- PipelineBar/DecisionFlow visual patterns;
- SystemFocusBar placement where meaningful;
- agent/workspace visual hierarchy;
- Settings visual style.

### 6.2 Replace or correct

- synthetic candles and random prices;
- hard-coded ticker/reference prices;
- crypto symbols/classes;
- VIX/index references;
- frontend fake pipeline timing;
- localStorage as authoritative config/auth/portfolio/watchlist store;
- incorrect indicator implementations/proxies;
- all hard-coded indicator hit rates;
- fake AI-indicator series;
- seeded-random harmonic statistics;
- hard-coded options IV/OI/GEX/PCR values;
- naked Sell-to-Open paths;
- static/decorative intelligence zones presented as live intelligence;
- frontend-calculated pseudo-CIO conviction;
- demo auth, guest account, Create Account flow, fake SOC2 text;
- unsupported market-data vendor selectors;
- unsafe PaperOnly/RiskApproval toggles;
- dead/toast-only controls;
- obsolete Rename/Clone/direct-to-CIO controls;
- incorrect Trading/Command Center pipeline arrows;
- pre-trade placement of Post-Trade Auditor;
- disposable Copilot state;
- static sector-only Neural Map logic;
- crisis-only War Room semantics.

### 6.3 Frontend truthfulness gate

**FR-6001:** Before production sign-off, every screen must pass a UI truthfulness audit proving each displayed value has an authoritative source/computation and each action has a real effect.

---

## 7. Organizational Architecture and Governance

### 7.1 Division structure

```text
Apex CIO [cio_leader]
│
├── Analyst Director [analyst_dir]
│   ├── News Analyst [news]
│   ├── Technical Analyst [tech]
│   ├── Market Flow & Volatility Analyst [flow]
│   ├── Macro & Earnings Analyst [macro]
│   ├── Fundamental Analyst [fundamental]
│   ├── Sentiment Analyst [sentiment]
│   └── Technical Scanner [tech_scanner]
│
├── Research Director [research_dir]
│   ├── Bull Researcher [bull_researcher]
│   └── Bear Researcher [bear_researcher]
│
├── Risk Director [risk_dir]
│   ├── Position Risk Agent [pos_risk]
│   ├── Portfolio Risk Agent [port_risk]
│   ├── Event Risk Agent [event_risk]
│   ├── Options Risk Agent [opts_risk]
│   ├── Compliance & Guardrail [compliance] — deterministic
│   └── Correlation Shield [corr_shield_ag]
│
└── Trading Director [trading_dir]
    ├── Strategy Architect [strategy_arch]
    ├── Trader Agent [trader]
    └── Post-Trade Auditor [trade_auditor] — asynchronous post-trade only
```

### 7.2 Five visible stages

```text
Analysis
   ↓
Research Debate
   ↓
Risk Approval (risk envelope)
   ↓
Trade Construction
   ↓
[internal deterministic/post-construction risk validation]
   ↓
CIO Review
   ↓
Human confirmation OR preconfigured autoExecute
   ↓
Paper ledger
   ↓
Post-Trade Auditor (later/asynchronous)
```

### 7.3 Authority rules

- Specialists cannot execute trades.
- Specialists do not bypass Directors.
- Compliance is deterministic authority, not a vote.
- Risk can veto.
- A Risk veto cannot be overridden.
- Trading cannot exceed the approved envelope.
- CIO cannot increase validated risk.
- User directives cannot bypass hard controls.
- War Room can explain/resolve analytical disagreement but cannot debate away a hard Risk/Compliance veto.

### 7.4 Explainability

**FR-7001:** Every final `CIORecommendation` MUST allow the UI to answer from persisted data alone:

1. What is being recommended?
2. Why?
3. Which agents/directors contributed?
4. What evidence supports and contradicts it?
5. What risks/invalidation/exit conditions matter?

No extra LLM call is required merely to render an explanation of an already-completed recommendation.

---

## 8. Definition of Success

### 8.1 Functional success

- Real stock/ETF prices and candles replace synthetic data.
- Real Alpaca indicative options data is primary.
- All 23 roles have defined runtime behavior.
- Five-stage pipeline runs end-to-end.
- Risk veto and post-construction validation are demonstrable.
- Shared paper ledger supports equities and multi-leg options.
- Copilot has persistent private chat history and can delegate work.
- War Rooms are created from material disagreement and persist to history.
- Neural Map uses real correlation/association data.
- Reports generate real exports.
- No unsupported/dead production buttons remain.

### 8.2 Truthfulness success

Zero known production instances of:

- mock/demo/random market values;
- fake hit-rate percentages;
- fake AI metrics;
- mislabeled proxy indicators;
- unsupported source claims;
- unsupported market/asset classes;
- visible security/compliance certification claims without basis.

### 8.3 Cost success

- Normal external API/software cost remains within the configured target.
- Anthropic hard cap is enforced before provider calls.
- No paid provider can silently overrun its configured cost policy.
- Local monitoring continues when Claude is unavailable/exhausted.

### 8.4 Reliability targets

- Pipeline results persist across reconnects.
- 95%+ lightweight scheduler keep-up at the production scheduler universe.
- No duplicate paper orders from retries.
- Feed/provider degradation is visible.
- Circuit breaker state survives Redis restart because Postgres is authoritative.

---

## 9. Frontend Design Authority and Required Production Edits

### 9.1 Design rule

**FR-9000:** No aesthetic redesign or build-system rewrite is required. Preserve current CSS/design components unless a change is necessary for correctness/accessibility/security.

### 9.2 Protected compatibility seams

```js
ApexConfig.backend = {
  load: async () => config,
  save: async (config) => {}
};

ApexPipeline.backend = {
  run: async (symbol, context) => ({ runId }),
  get: async (runId) => run,
  cancel: async (runId) => result
};
```

The existing stage-oriented `runStage()` seam may be retained internally for compatibility during migration, but production orchestration MUST be backend-owned.

### 9.3 Other domain adapters

Auth, market data, portfolio, watchlists, annotations, alerts, Copilot, War Rooms, reports, provider health, and audit MAY use dedicated frontend API adapters.

**FR-9001:** Do not force unrelated domains through `ApexConfig` or `ApexPipeline` merely to preserve an obsolete "two seams only" prototype assumption.

### 9.4 Required copy corrections

Examples include:

- `Execute Trade` → `Run Committee` where the action starts analysis;
- `EST` → `ET`;
- `SIMULATED` market badge → separate `PAPER TRADING`, real data-source badge, and `THEORETICAL` only when applicable;
- remove `FUND ADMIN · ROOT`;
- remove `SOC 2` claim unless independently certified later;
- remove crypto/search copy;
- update Flow capability descriptions;
- update Trading Division labels/order;
- update War Room semantics;
- update Options labels for indicative/theoretical pricing.

---

## 10. System Architecture

### 10.1 Stack

| Layer | Technology | Rationale |
|---|---|---|
| Frontend | Existing static React 18 UMD + Babel app | Preserve visual investment |
| Reverse proxy/static server | Caddy | LAN serving, HTTPS termination, `/api` + `/ws` reverse proxy |
| Backend | Python 3.12+ / FastAPI | Typed API, async provider integration |
| Validation | Pydantic | Strict structured contracts |
| Relational DB | PostgreSQL 16+ | Authoritative state |
| Time series | TimescaleDB extension | bars/signals/spend/equity curve |
| Vector search | pgvector | Optional local semantic memory/retrieval |
| Ephemeral/cache | Redis or Valkey | cache, pub/sub, run fanout; not authoritative for critical state |
| Local LLM | Ollama + NVIDIA GPU | 17 specialist roles; no API fee |
| Paid LLM | Anthropic | Directors/CIO/Copilot judgment within hard budget |
| Market data | Alpaca Basic | $0 baseline stock/ETF + indicative options |
| Macro/rates | FRED | macro series/release calendar/Treasury rate |
| Fundamentals | SEC EDGAR/XBRL | free authoritative filings |
| Earnings calendar | Alpha Vantage free | optional narrow low-frequency calendar source |
| Primary news | Alpaca News | primary stock news |
| Secondary news | Marketaux free | optional enrichment only |
| Email | Resend free | password reset and selected notifications |

Provider limits/pricing are assumptions verified during PRD finalization and MUST be re-checked against official provider documentation before launch.

### 10.2 Repository target

```text
apextrade/
├── frontend/                  # existing static UI, corrected in place
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── agents/
│   │   ├── copilot/
│   │   ├── market/
│   │   ├── portfolio/
│   │   ├── risk/
│   │   ├── reports/
│   │   ├── scheduler/
│   │   ├── warroom/
│   │   ├── neural/
│   │   ├── providers/
│   │   └── db/
│   ├── migrations/
│   └── tests/
├── deploy/
│   ├── Caddyfile
│   └── docker-compose.yml
├── docs/
│   ├── ApexTrade_PRD_Final_Reconciled.md
│   ├── ENGINEERING_HANDOFF_FINAL.md
│   └── archive/
└── Makefile
```

### 10.3 High-level data flow

```text
External free data providers
        ↓
Backend provider adapters
        ↓
Postgres/Timescale + Redis cache
        ↓
Local monitoring / deterministic scanners
        ↓
Escalation gate
        ↓
Specialists (Ollama)
        ↓
Directors (Claude Sonnet 5 where required)
        ↓
Risk envelope
        ↓
Trade construction
        ↓
Post-construction deterministic validation
        ↓
CIO Sonnet synthesis
        ↓
CIORecommendation
        ↓
Human confirmation / configured autoExecute
        ↓
Shared paper ledger
        ↓
Post-Trade Auditor
```

### 10.4 Authoritative state

Postgres is authoritative for:

- users/tokens;
- org config;
- user preferences;
- watchlists/opt-outs;
- positions/orders/trades;
- circuit breaker;
- pipeline runs/stages;
- agent outputs;
- War Rooms;
- conversations/directives;
- alerts/read state;
- reports;
- provider health history;
- Anthropic spend.

Redis/Valkey is acceleration only.

---

## 11. Agent Architecture

### 11.1 Provider abstraction

**FR-1100:** Implement one internal `LLMProvider` interface:

```python
generate(
    agent_id: str,
    model: str,
    system_prompt: str,
    context: dict,
    output_schema: type[BaseModel],
    purpose: str,
) -> LLMResult
```

`LLMResult` includes:

```text
structured_output
tokens_in
tokens_out
cache_tokens
latency_ms
estimated_cost_usd
provider_request_id
model
```

### 11.2 Provider implementations

- `ClaudeProvider` — backend-only Anthropic API.
- `OllamaProvider` — local Docker internal network only.
- `DeterministicComplianceProvider` — no LLM.

### 11.3 Formal model assignments

| Role type | Default |
|---|---|
| 4 Division Directors | `claude-sonnet-5` |
| Formal CIO recommendation | `claude-sonnet-5` |
| High-stakes War Room judgment | `claude-sonnet-5` |
| Routine CIO Copilot chat | `claude-haiku-4-5` default candidate |
| 17 specialists | benchmark winner; Qwen3 8B Q4_K_M initial candidate |
| Compliance | deterministic rules |

**FR-1110:** Benchmark local candidates using structured-output pass rate, numeric reliability, latency, VRAM use, and task-quality fixtures before pinning the production model.

### 11.4 Ollama scheduling

- bounded priority queue;
- explicit on-demand priority over background tasks;
- dynamic concurrency only if benchmarked safe;
- no uncontrolled 17-way fanout;
- model tags pinned, never `latest`;
- unload/idle model after configurable inactivity where power savings justify cold-start tradeoff.

### 11.5 Modes and quorum

**Active:** runs; weighted; quorum-eligible.  
**Shadow:** runs and logs; zero decision weight; not quorum-eligible.  
**Paused:** does not run; not quorum-eligible.

Division quorum is ≥50% of required Active specialist seats for that division.

If quorum is not met:

- Analyst/Research/Trading stage degrades or fails according to stage policy;
- Risk stage fails closed for exposure-increasing activity;
- CIO never converts insufficient critical evidence into an executable recommendation.

### 11.6 Structured-output retry

**FR-1120:** Each LLM call gets at most one structured-output repair/retry.

After retry failure:

- specialist → mark malformed/degraded; exclude or zero-weight;
- Director → stage fails;
- Risk Director → fail closed;
- Trading Director → no candidate;
- CIO → no executable recommendation.

### 11.7 Inputs

Canonical `AgentContext`:

```json
{
  "run_id": "uuid",
  "symbol": "NVDA",
  "market_snapshot_id": "uuid",
  "config_revision": 42,
  "time": "2026-08-23T13:00:00-04:00",
  "market": {},
  "technical_features": {},
  "news_evidence_ids": [],
  "fundamental_evidence_ids": [],
  "macro_evidence_ids": [],
  "prior_stage_results": {},
  "operator_directives": [],
  "portfolio_summary": null
}
```

Portfolio data is supplied only to roles that are authorized to consume it. Specialist isolation must be enforced by orchestrator/schema boundaries, not merely prompt instructions.

### 11.8 Contribution hierarchy

- Specialist weights normalize to 100% within each division among valid Active contributors.
- Shadow/malformed/failed outputs receive 0.
- Each Director emits a synthesis plus contribution trace.
- CIO contributions normalize across four valid Director syntheses.
- Risk veto/Compliance result is separate authority and cannot be diluted by weight.
- Trade Auditor has no pre-trade contribution weight.

---

## 12. Core Data Contracts

### 12.1 Canonical specialist output

```json
{
  "agent_id": "tech",
  "symbol": "NVDA",
  "run_id": "uuid",
  "signal": 0.62,
  "rating": "BULLISH",
  "confidence": 78,
  "summary": "…",
  "evidence": [
    {
      "evidence_id": "uuid",
      "type": "technical",
      "claim": "Price above VWAP and 50 EMA",
      "source_timestamp": "…"
    }
  ],
  "contradictions": [],
  "outputs": [
    {"label": "Trend", "value": "Bullish"},
    {"label": "RSI", "value": 62.1},
    {"label": "Relative Volume", "value": 1.8},
    {"label": "Freshness", "value": "45s"}
  ],
  "fresh_until": "…"
}
```

Maximum four UI output slots.

### 12.2 Director synthesis

```json
{
  "director_id": "analyst_dir",
  "symbol": "NVDA",
  "stance": "BULLISH",
  "confidence": 74,
  "agreement_pct": 71,
  "member_contributions": [],
  "key_evidence_ids": [],
  "key_conflicts": [],
  "summary": "…"
}
```

### 12.3 Risk envelope

```json
{
  "status": "APPROVE_WITH_CONDITIONS",
  "max_position_pct_nav": 0.08,
  "max_loss_pct_nav": 0.01,
  "max_contracts": 2,
  "allowed_strategy_classes": ["defined_risk", "long_option", "covered", "cash_secured"],
  "prohibited_actions": ["naked_short_option", "equity_short"],
  "required_exit_conditions": [],
  "risk_flags": [],
  "dis_before": 58.4,
  "dis_min_after": 45.0,
  "var_before_pct_nav": 1.4,
  "var_max_after_pct_nav": 2.5
}
```

### 12.4 Multi-leg trade candidate

```json
{
  "asset_type": "OPTION_STRATEGY",
  "underlying": "NVDA",
  "strategy": "CALL_DEBIT_SPREAD",
  "side": "OPEN",
  "quantity": 1,
  "legs": [
    {
      "contract_symbol": "…",
      "right": "CALL",
      "strike": 190,
      "expiration": "2026-10-16",
      "action": "BUY",
      "ratio": 1
    },
    {
      "contract_symbol": "…",
      "right": "CALL",
      "strike": 200,
      "expiration": "2026-10-16",
      "action": "SELL",
      "ratio": 1
    }
  ],
  "pricing_mode": "ALPACA_INDICATIVE",
  "entry_limit": 3.10,
  "max_loss_usd": 310,
  "max_profit_usd": 690,
  "theoretical_pop": 0.43,
  "greeks": {},
  "invalidation_conditions": [],
  "exit_triggers": []
}
```

### 12.5 CIO recommendation

```json
{
  "run_id": "uuid",
  "symbol": "NVDA",
  "decision": "BUY|SELL_TO_CLOSE|NO_TRADE",
  "instrument": "EQUITY|OPTION_STRATEGY",
  "candidate": {},
  "confidence": 76,
  "thesis": "…",
  "director_contributions": [],
  "supporting_evidence_ids": [],
  "contradicting_evidence_ids": [],
  "risk_summary": {},
  "invalidation_conditions": [],
  "exit_triggers": [],
  "market_snapshot_id": "uuid",
  "generated_at": "…",
  "valid_until": "…"
}
```

CIO cannot mutate candidate risk upward; backend validation checks this.

### 12.6 Pipeline run

```json
{
  "id": "uuid",
  "symbol": "NVDA",
  "source": "copilot|manual|scheduled|event",
  "status": "QUEUED|RUNNING|COMPLETED|FAILED|CANCELED|NO_TRADE",
  "config_revision": 42,
  "market_snapshot_id": "uuid",
  "started_at": "…",
  "completed_at": null,
  "joined_run_id": null
}
```

Each of five visible stages persists independently.

### 12.7 War Room

```json
{
  "id": "uuid",
  "symbol": "NVDA",
  "run_id": "uuid",
  "state": "OPEN|DELIBERATING|DIRECTIVE_READY|RESOLVED",
  "trigger_type": "INTRA_DIVISION|CROSS_DIVISION|RISK_CONFLICT",
  "trigger_metrics": {},
  "participants": [],
  "cio_directive": null,
  "resolution": null,
  "resolved_by_user_id": null,
  "resolved_at": null
}
```

Resolution type:

- `ACKNOWLEDGED`
- `APPLIED`
- `DISMISSED`

### 12.8 Copilot conversation

```json
{
  "conversation_id": "uuid",
  "user_id": "uuid",
  "title": "NVDA earnings discussion",
  "created_at": "…",
  "updated_at": "…",
  "archived": false
}
```

Message actions may reference:

- pipeline run;
- directive;
- War Room;
- report;
- portfolio snapshot.

### 12.9 Operator directive

```json
{
  "id": "uuid",
  "created_by": "uuid",
  "scope": "SYMBOL|ORGANIZATION",
  "symbols": ["NVDA"],
  "instruction": "Focus on Blackwell demand in the next analysis",
  "lifetime": "ONE_RUN|UNTIL|PERSISTENT",
  "expires_at": null,
  "status": "ACTIVE|CONSUMED|EXPIRED|CANCELED"
}
```

Default lifetime when unspecified: `ONE_RUN`.

---

## 13. Market Data and External Providers

### 13.1 Approved provider map

| Data need | Primary | Optional/fallback | Cost intent |
|---|---|---|---|
| Stocks/ETFs quotes/bars/assets | Alpaca Basic IEX | none | free |
| Options contracts/quotes | Alpaca Basic indicative | Black-Scholes theoretical fallback | free |
| Primary financial news | Alpaca News | Marketaux enrichment | free |
| Fundamentals/filings/XBRL | SEC EDGAR/XBRL | none | free |
| Macro series/release calendar | FRED | none | free |
| Risk-free rate | FRED short-term Treasury series | last valid cached FRED value if fresh enough | free |
| Earnings calendar | Alpha Vantage free | unavailable if absent | free |
| Password reset/email alerts | Resend free | in-app only if unavailable | free |
| Local inference | Ollama | none | local electricity |
| Paid reasoning | Anthropic | no silent model-provider substitution | hard cap |

### 13.2 Alpaca Basic operating constraints

The implementation must account for free-tier constraints rather than assume paid coverage.

Baseline design assumptions at PRD finalization:

- U.S. stocks/ETFs;
- IEX real-time equity feed;
- roughly 30 simultaneous equity WebSocket symbol subscriptions;
- roughly 200 historical API calls/minute;
- free indicative options feed;
- roughly 200 option quote WebSocket subscriptions.

**FR-1300:** Priority for live equity subscriptions:

1. open positions;
2. symbols actively viewed by users;
3. remaining continuously monitored watchlist symbols.

Overflow uses cached REST refreshes within provider limits.

### 13.3 Asset eligibility

**FR-1301:** Every symbol entering analysis/order/watchlist validation must resolve through the asset provider and be an eligible U.S.-listed stock or ETF.

Reject:

- crypto;
- forex;
- VIX/index symbols;
- unsupported OTC/delisted assets;
- unsupported asset classes.

### 13.4 News

Primary: Alpaca News.

Optional: Marketaux, batched/enrichment only.

News articles are untrusted input. Store provider metadata and references; avoid unnecessary full-content duplication.

Sentiment MVP is **news-derived sentiment only**. Do not claim X/Reddit/social sentiment.

### 13.5 Fundamentals

For operating companies:

- SEC submissions;
- company facts/XBRL;
- filing-derived metrics;
- Form 4/13F only when actually fetched and parsed.

For ETFs:

- company-specific issuer fundamentals are not fabricated;
- use eligible real reference/fund metadata if available;
- unsupported holdings/exposure data displays unavailable unless a future approved source is added.

### 13.6 Options market data and fallback

Primary:

- real listed Alpaca option contracts;
- expiration/strike/right from provider;
- indicative bid/ask/quote metadata;
- provider Greeks where available and trustworthy.

Fallback:

- existing Black-Scholes engine may calculate theoretical values using:
  - real underlying spot;
  - real DTE;
  - FRED short-term Treasury rate;
  - one synthetic/base volatility per ticker;
  - explicitly documented assumptions.

When fallback is active:

- display `THEORETICAL`;
- never present as OPRA/live;
- auto-execution may be disabled by policy;
- audit records the fallback mode.

### 13.7 Probability of profit

**FR-1310:** `theoretical_pop` is deterministic and strategy-aware.

For the full `legs[]` strategy:

1. calculate expiration P&L across terminal underlying price;
2. determine profitable terminal-price interval(s);
3. integrate those intervals under the Black-Scholes risk-neutral lognormal distribution using spot, DTE, FRED rate, and IV.

Label: **Theoretical POP**.

### 13.8 Feed health

Provider states:

`HEALTHY → DEGRADED → UNAVAILABLE`

A provider may auto-recover to `HEALTHY` after 3 consecutive successful health/data requests.

This does not auto-clear a desk-level circuit-breaker halt.

### 13.9 Staleness defaults

| Data/output | Default stale after |
|---|---:|
| Live equity quote | 10 seconds |
| Indicative options quote | 30 seconds |
| Technical/flow snapshot | 60 seconds |
| New-news ingestion | 120 seconds |
| Sentiment composite | 5 minutes |
| Technical Scanner result | 5 minutes |
| Macro snapshot | 1 hour |
| Fundamentals | 24 hours |
| Portfolio/risk state | 15 seconds |
| Director/CIO output | valid only for its pipeline cycle |

Defaults are configurable within safe bounds where appropriate.

---

## 14. Indicator and Quant Correctness

### 14.1 Rule

**FR-1400:** A recognized financial indicator may retain its name only if ApexTrade computes the actual accepted metric from the required real source data.

No "close-enough" proxy may use another metric's name.

### 14.2 Mandatory audit of current frontend indicators

The current prototype must be corrected, including known examples:

- SMA 200 must require 200 valid observations rather than silently shortening the period;
- Ichimoku must implement actual Ichimoku components or be removed/unavailable;
- MFI/Money Flow must use actual price+volume MFI logic;
- IV Rank requires historical implied-volatility history, not ATR;
- Put/Call Ratio requires actual put/call data appropriate to its definition;
- Volume Profile requires actual volume-at-price computation;
- OI requires real options open-interest data;
- Gamma Exposure must not be a fixed constant; if dealer positioning assumptions are not defensible from available data, label unavailable;
- all hard-coded `success`/hit-rate percentages must be removed until real sufficient history exists;
- all `ai_*` formulaic synthetic series must be replaced by persisted real agent/risk/CIO outputs;
- `harmonicStats()` random history must be replaced by real backtest/outcome data or hidden.

### 14.3 Insufficient history

Historical effectiveness, reliability, calibration, hit rate, or backtest statistics display `Insufficient history` until a documented minimum sample requirement is met.

---

## 15. Dual-Tier Monitoring, Escalation, and Cost Governance

### 15.1 Local lightweight monitor

Default every **5 minutes**, configurable **1–15 minutes**.

Runs across scheduler universe using:

- real price/volume changes;
- deterministic technical features;
- feed/news-change detection;
- event calendar changes;
- portfolio/risk changes;
- selected cheap local Ollama analysis where useful.

No Claude call is required.

### 15.2 Local investigation

When lightweight monitoring detects a material event, local specialists may perform targeted investigation before escalating.

Examples:

- large price/volume move;
- new material headline;
- upcoming earnings;
- risk change;
- conflicting local signals.

### 15.3 Full committee eligibility

Default **30 minutes**, configurable **15–120 minutes**.

This is not permission to spend Claude on every symbol every 30 minutes.

A scheduled full committee runs only when:

- the symbol is eligible by cadence;
- an escalation rule/event warrants it;
- the paid-model budget gate permits it;
- required data is sufficiently fresh.

Explicit user `Run Committee` requests may bypass scheduled cadence but not the hard budget or hard risk/data constraints.

### 15.4 Run coalescing

Join an existing fresh run only if:

- same symbol;
- same config revision;
- same market/input snapshot version;
- started within ~60 seconds;
- context/directive set is equivalent.

Otherwise create a new run.

### 15.5 Anthropic hard budget

**NFR-1500:** Absolute system-wide Anthropic monthly hard cap defaults to **$10.00 USD**.

Counts:

- all four Directors;
- formal CIO synthesis;
- routine Copilot Claude calls;
- user-triggered committee work;
- scheduled/event-driven committee work;
- War Room Claude work.

There is no separate unbounded on-demand pool.

### 15.6 Recommended soft budget partitions

Initial recommended soft accounting buckets:

| Pool | Target |
|---|---:|
| Scheduled/event-driven escalation | $5 |
| Routine Copilot | $2 |
| User-requested full Committee + War Room | $2 |
| Reserve | $1 |
| **Hard total** | **$10** |

Soft buckets may borrow from each other; hard total may not.

### 15.7 On-demand rate limit

Initial default: **10 user-triggered full Committee requests per user per hour**, subject to the hard $10 budget.

Routine read-only Copilot Q&A is separately rate-limited for abuse protection but should not consume a full-committee slot.

### 15.8 Budget-exhaustion behavior

When hard cap is reached:

- market data continues;
- local lightweight monitoring continues;
- Ollama specialist work may continue;
- deterministic Risk/Compliance continues;
- portfolio monitoring continues;
- previous analysis remains viewable;
- Claude Directors pause;
- formal CIO synthesis pauses;
- full Committee pauses;
- War Room final Claude synthesis pauses;
- Copilot shows a clear budget-exhausted state and may still serve deterministic/stored-state information where implemented without Claude.

MUST NOT silently substitute Ollama for Claude judgment roles.

### 15.9 Cost-efficiency requirements

- use Anthropic prompt caching for repeated static system/policy content;
- minimize context sent to Claude;
- Directors receive only their own division's relevant structured evidence;
- CIO receives compact Director syntheses plus essential evidence references, not every raw article/candle/specialist transcript;
- use structured evidence IDs to allow targeted retrieval;
- use local embeddings if semantic retrieval is needed;
- do not use paid embedding APIs by default;
- deterministic reports work without Claude narrative generation;
- no provider integration may auto-upgrade to a paid tier.

---

## 16. Trading and Shared Paper Portfolio

### 16.1 Portfolio

Shared organization paper fund:

- starting NAV/cash: `$100,000.00`;
- USD only;
- authoritative Postgres ledger;
- equities and multi-leg options;
- no Alpaca paper brokerage sync required;
- no live brokerage routing.

### 16.2 Execution source

A paper order may originate from:

1. user-created manual ticket;
2. CIO recommendation accepted by user;
3. configured `autoExecute=true` after a fully validated Committee recommendation.

Ordinary Copilot text does not directly submit the order.

### 16.3 Equity execution

No naked equity shorting.

Supported basic actions:

- buy/open/increase long;
- sell/reduce/close long;
- risk-reducing close allowed during HALT.

Suggested simulation:

- market order → latest valid quote with configurable deterministic slippage model;
- limit order → fills only if simulated market crosses/qualifies;
- no partial fills in MVP unless explicitly added later;
- order/idempotency key prevents duplicate commit.

### 16.4 Options strategies

Initial supported catalog:

- Long Call
- Long Put
- Bull Call Debit Spread
- Bear Put Debit Spread
- Bull Put Credit Spread
- Bear Call Credit Spread
- Iron Condor
- Iron Butterfly
- Long Butterfly
- Long Straddle
- Long Strangle
- Covered Call
- Cash-Secured Put
- Protective Put
- Collar

Additional defined-risk/collateralized strategies may be added behind the same `legs[]` model.

### 16.5 Options constraints

- real eligible contract symbols required when primary feed available;
- no undefined-risk naked short option;
- covered call requires paper shares;
- cash-secured put requires paper cash collateral;
- multi-leg max loss/collateral calculated deterministically;
- actual final legs pass post-construction validation.

### 16.6 Expiration

MVP cash-settles options to intrinsic value at expiration.

No simulated early assignment/exercise.

### 16.7 Market hours

Use actual U.S. exchange calendar in `America/New_York`:

- DST aware;
- holiday aware;
- early-close aware.

UI says `ET`, not `EST`.

New fills/exposure-increasing execution only during regular session.

After-hours:

- market/news ingestion may continue;
- users may run analysis;
- positions remain open;
- risk monitoring continues;
- no new fill is simulated.

### 16.8 Reset

Any named member may reset the fund to $100,000 after:

- explicit destructive modal;
- typed confirmation such as `RESET`;
- clear description of what will be deleted/closed;
- audit record containing actor/time/reason.

---

## 17. Risk, Compliance, and Circuit Breaker

### 17.1 Recommended default risk policy

| Limit | Default |
|---|---:|
| Max single stock/ETF position | 10% NAV |
| Max loss on a new trade | 1% NAV |
| Max loss on defined-risk option strategy | 1% NAV |
| Max sector/theme exposure | 25% NAV |
| Max simultaneous names | 12 |
| Daily loss halt | 2% NAV |
| 1-day 95% historical VaR ceiling | 2.5% NAV |
| DIS floor | 45 |
| Gross delta-adjusted exposure ceiling | 100% NAV |
| Gamma stress | estimated convexity loss for ±1% underlying move ≤0.5% NAV |

These are prototype defaults intended for paper-trading validation and remain configurable.

### 17.2 Risk envelope

Risk stage evaluates the research thesis and proposed exposure intent before exact trade legs exist.

Output is an envelope/conditions/veto.

### 17.3 Post-construction validation

After Strategy Architect + Trader + Trading Director create the exact candidate, deterministic/risk-engine validation checks:

- actual size;
- actual legs;
- cash/collateral;
- max loss;
- Greeks;
- VaR impact;
- DIS impact;
- sector/theme exposure;
- position limit;
- stale data;
- quote validity;
- order-type rules;
- compliance restrictions.

A failure returns to `NO_TRADE`/reconstruction according to orchestration policy; it never proceeds to executable CIO approval unchanged.

### 17.4 DIS

Portfolio weights are absolute delta-equivalent underlying exposure.

Equity:

```text
exposure = qty × spot
```

Option:

```text
exposure = contracts × 100 × delta × spot
```

Aggregate by underlying, take absolute value, then normalize weights to sum to 1 for DIS.

Signed exposure remains available for VaR/risk analytics.

Watchlist-only symbols:

- participate in heatmap/clustering;
- weight = 0 until a position/candidate is introduced.

Projected DIS temporarily inserts the proposed trade.

Default correlation window:

- 60 aligned daily sessions;
- minimum 40 common observations;
- insufficient data → incomplete; auto-execution blocked rather than assuming zero correlation.

### 17.5 VaR

Historical 1-day 95% VaR:

- align returns by trading date;
- use only common observations;
- include equity and delta-equivalent option exposure;
- signed exposures used for P&L distribution.

### 17.6 Deterministic compliance rules

Hard rules include:

- paper-only;
- approved U.S. stock/ETF underlying;
- eligible option contract;
- RTH execution;
- data freshness;
- schema validity;
- required quorum;
- order idempotency;
- sufficient cash/collateral;
- no naked equity short;
- no undefined-risk short option;
- collateral consistency;
- position/trade/sector/name/gross/VaR/DIS/daily-loss limits;
- circuit-breaker enforcement;
- CIO cannot exceed risk envelope;
- mandatory post-construction validation;
- configurable restricted-symbol list;
- stale/invalid critical data blocks new exposure;
- risk-reducing exits remain permissible.

Earnings/macro proximity is advisory by default unless the organization explicitly configures a hard policy.

### 17.7 Circuit breaker

Possible triggers:

- daily loss breach;
- VaR breach;
- DIS breach;
- critical data/feed failure;
- explicit compliance/risk breach.

Low CIO conviction is **not** a circuit-breaker trigger.

`HALTED`:

- blocks exposure-increasing orders;
- allows analysis/monitoring;
- allows risk-reducing close/exit.

Critical state persists in Postgres.

Human clear remains required and must capture a reason.

---

## 18. War Room

### 18.1 Purpose

War Room is not a generic crisis dashboard. It is a **material analytical disagreement-resolution workflow**.

### 18.2 Trigger defaults

Configurable examples:

- opposing bullish/bearish specialist positions where both confidence ≥65 and signal separation ≥30 points;
- division agreement <60%;
- two high-confidence Division Directors materially oppose one another;
- a material analytical conflict with a Risk concern.

Do not create War Room for minor normal variance.

### 18.3 Participants

- conflicting specialist agents;
- their relevant Division Director(s);
- CIO;
- Risk participants where the conflict is risk-related.

Normal cross-division specialist isolation remains intact. `WarRoomOrchestrator` constructs a controlled context from already-approved participant outputs.

### 18.4 Lifecycle

```text
OPEN
  ↓
DELIBERATING
  ↓
DIRECTIVE_READY
  ↓
RESOLVED
```

User-facing actions reuse the existing aesthetic:

- `Acknowledge Directive` → `ACKNOWLEDGED`
- applying the CIO recommendation → `APPLIED`
- `Stand Down` → `DISMISSED`

Scheduled War Room deliberation does not wait for the human to remain on the screen; the user acknowledges afterward.

### 18.5 Multiple events

Multiple open War Rooms across different symbols are allowed.

Deduplicate by `symbol + cycle + conflict group`.

History persists indefinitely or according to an explicitly approved future retention policy.

### 18.6 Risk veto

War Room may explain a veto but cannot override it.

---

## 19. Neural Market Map

### 19.1 Universe

Nodes:

```text
organization scheduler watchlist ∪ open positions
```

No crypto/VIX/forex nodes.

### 19.2 Metadata

Each stock/ETF may have:

- canonical sector;
- optional industry;
- controlled theme tags.

Examples:

`AI`, `Semiconductors`, `Cloud`, `Cybersecurity`, `EV`, `Energy`, `Financials`, `Healthcare`.

Tags are derived/persisted from approved real reference/filing metadata where possible and may have organization-level manual overrides.

Do not ask an LLM to reinvent tags every cycle.

### 19.3 Relationship lenses

- Sector
- Industry
- Theme
- 60-day return correlation
- Lead/Lag Association

Correlation is symmetric.

Lead/lag is explicitly labeled **association**, not causation.

Insufficient history produces no fabricated edge.

---

## 20. AI Copilot — CIO/Human Meeting Interface

### 20.1 Product concept

The user talks to **Apex CIO**, not to 23 independent chat participants.

The CIO is the interface between the human boss and the hierarchical team.

### 20.2 Persistent conversations

Per-user private conversations persist in Postgres.

UI supports:

- New Chat;
- conversation history sidebar/list;
- titles;
- reopen/continue;
- fresh-context new conversation;
- archive behavior if implemented;
- current conversation persistence across reload/login.

### 20.3 Three request classes

#### A. Ask / Audit

Examples:

- Why did we reject NVDA?
- Which agent disagreed most?
- Explain semiconductor risk.
- What happened in yesterday's War Room?

Use stored system state, evidence, audit, market data, and previous outputs. Do not automatically run a paid full committee unless the user explicitly requests fresh investigation or freshness policy requires it and user intent clearly authorizes it.

#### B. Investigate / Delegate

Examples:

- Look into ARM.
- Run Committee on MSFT.
- Analyze this newly listed company.
- Take another look after earnings.

Explicit analysis language authorizes CIO to dispatch work automatically.

CIO may run a narrow subtask for narrow questions.

Only a full five-stage committee produces an actionable recommendation.

#### C. Operator Directive

Examples:

- For the next NVDA analysis, focus on Blackwell demand.
- Through Friday, pay extra attention to bank exposure around the Fed.
- Be cautious about semiconductor concentration this week.

Creates an audited directive.

### 20.4 Directive lifetime

Supported:

- `ONE_RUN` — default when user does not specify duration;
- `UNTIL` — explicit expiration;
- `PERSISTENT` — until canceled.

Scope:

- symbol-specific;
- organization-wide.

Directives cannot directly modify numerical risk/config policy.

### 20.5 Actions Copilot may initiate

- read/query system state;
- run narrow investigation;
- run full Committee;
- create operator directive;
- add a valid stock/ETF to the user's watchlist after explicit confirmation;
- open/prefill a paper-trade ticket;
- navigate user to relevant screen;
- open a War Room/report reference.

### 20.6 Actions Copilot may not directly execute

- reset paper portfolio;
- clear circuit breaker;
- change hard risk limits;
- enable/disable autoExecute;
- change provider/model;
- change spending ceiling;
- delete audit/War Room history;
- directly submit ordinary conversational text as a paper order.

### 20.7 Run Committee chat card

A Copilot-triggered full run displays a compact live card:

```text
RUNNING COMMITTEE — NVDA

✓ Analysis
✓ Research Debate
✓ Risk Approval
→ Trade Construction
○ CIO Review
```

It updates from the same backend run lifecycle as the rest of the UI.

### 20.8 War Room in chat

If the run triggers War Room:

- chat reports material disagreement;
- displays a compact War Room card;
- CIO deliberation proceeds;
- final CIO directive/recommendation returns in the same conversation;
- user can open the full War Room screen;
- Risk veto remains absolute.

### 20.9 Context freshness

Answers involving current/recent state should expose:

- timestamp of latest relevant analysis;
- data freshness;
- whether current spot materially moved since that analysis.

Old recommendations are not described as current committee thinking.

### 20.10 Conversation vs. audit storage

Full transcript → conversation tables.

Audit log → meaningful action summaries/references:

- committee requested;
- directive created;
- run ID;
- War Room ID;
- recommendation ID;
- watchlist mutation;
- user action.

---

## 21. Alerts, Notifications, and Reports

### 21.1 Alerts

Alert event is organization-shared.

Read/unread state is per-user.

Initial categories:

- Critical
- Risk
- Opportunity
- Information

Rules must have real backend effects.

### 21.2 Notifications

MVP:

- in-app;
- optional email via Resend.

No mobile push until a real push provider is approved.

Per-user delivery preferences.

Recommended default:

- all in-app;
- email only Critical/High risk/War Room/circuit-breaker events.

### 21.3 Risk Report

Real export generated from authoritative state:

- portfolio summary;
- positions;
- exposures;
- limits;
- VaR;
- DIS;
- Greeks/stress;
- breaches;
- circuit-breaker events;
- data freshness;
- timestamp/source references.

Core report generation is deterministic. Optional LLM narrative may be omitted when budget is unavailable.

### 21.4 Post-Trade Audit Report

Real export:

- trade metadata;
- thesis/recommendation/run linkage;
- execution simulation quality;
- realized outcome;
- strategy effectiveness;
- attribution;
- agent contribution history;
- reliability metrics when sufficient history exists;
- alpha-decay metrics when sufficient data exists.

No fabricated performance statistics.

---

## 22. Database Model

### 22.1 Core relational tables

Minimum logical tables:

- `users`
- `refresh_tokens`
- `password_reset_tokens`
- `totp_credentials` or equivalent optional MFA storage
- `organization_config`
- `config_revisions`
- `user_preferences`
- `watchlists`
- `watchlist_items`
- `continuous_monitor_opt_outs`
- `chart_annotations`
- `positions`
- `position_legs`
- `orders`
- `order_legs`
- `trades`
- `portfolio_resets`
- `pipeline_runs`
- `pipeline_stages`
- `agent_runs`
- `director_syntheses`
- `cio_recommendations`
- `risk_envelopes`
- `post_construction_validations`
- `circuit_breaker_state`
- `circuit_breaker_events`
- `war_rooms`
- `war_room_participants`
- `war_room_messages`
- `operator_directives`
- `copilot_conversations`
- `copilot_messages`
- `alerts`
- `alert_reads`
- `reports`
- `provider_health`
- `audit_log`

### 22.2 Time-series tables

- `ohlcv`
- `agent_signals`
- `equity_curve`
- `post_trade_audit`
- `llm_spend`
- optional targeted `options_snapshots`

Do not persist every quote tick indefinitely.

### 22.3 Retention

Recommended:

- live quote/tick state → Redis only unless referenced by an audit/order snapshot;
- intraday OHLCV → 30 days locally; re-fetch older when provider supports it;
- daily OHLCV → long-term/indefinite;
- raw agent signals → 30 days;
- daily agent rollups → 1 year minimum;
- equity curve → indefinite;
- post-trade audit → indefinite;
- raw LLM spend rows → 180 days;
- daily cost rollups → indefinite;
- complete audit-log action history → indefinite;
- Copilot conversations → persist until user/archive/deletion policy is explicitly implemented; never silently purge;
- raw full news content → avoid storing unless required/licensed; store references/metadata/structured assessment.

### 22.4 Circuit breaker authority

Postgres owns the authoritative halt state.

Redis mirrors it for low-latency checks.

On restart, Redis is rebuilt from Postgres.

### 22.5 Spend authority

Each Anthropic call records pre-call estimate/reservation and post-call actual tokens/cost.

Monthly spend is reconstructed from Postgres, not trusted only to Redis counters.

---

## 23. Authentication and Authorization

### 23.1 Account provisioning

No public signup.

MVP user creation through CLI/bootstrap command.

### 23.2 Login

- email + password;
- 12+ character minimum;
- secure password hashing;
- short-lived access JWT;
- rotating/revocable refresh token;
- secure HttpOnly cookie recommended for browser session;
- logout revokes refresh token.

### 23.3 Password reset

Resend + user's domain.

One-time expiring reset token.

Do not reveal whether arbitrary email exists where avoidable.

### 23.4 TOTP

Optional MVP 2FA.

Do not display certification/security claims such as `SOC 2` unless actually true.

### 23.5 Single shared role

All users initially `member`.

Destructive actions still require explicit confirmations/reasons and are auditable.

Future `admin` can be added later without schema migration.

---

## 24. Real-Time Transport

### 24.1 WebSockets

Recommended streams:

- `/ws/market` — real-time quote/bar updates;
- `/ws/pipeline/{run_id}` — run lifecycle;
- `/ws/alerts` — alert/War Room/circuit state;
- `/ws/copilot/{conversation_id}` — optional streamed CIO response/action cards.

### 24.2 Reconnect

Client reconnect must:

- fetch authoritative current run state;
- resume from persisted stage history;
- not restart completed work;
- not duplicate orders.

---

## 25. Security Architecture

### 25.1 Backend-only secrets

Never expose:

- Anthropic key;
- Alpaca key/secret;
- FRED key;
- Alpha Vantage key;
- Marketaux key;
- Resend key;
- database credentials;
- internal Ollama service.

### 25.2 Caddy/LAN boundary

- only Caddy should be host/LAN-exposed for application traffic;
- Postgres, Redis/Valkey, Ollama internal Docker network;
- bind service to intended LAN interface;
- use HTTPS where practical, including local certificate/private CA deployment;
- no public internet exposure in MVP.

### 25.3 Prompt injection

News, filings, web-sourced text, user directives, and copied content are untrusted data.

System prompts must clearly separate:

- policy/instructions;
- retrieved evidence;
- user-provided content.

Models may not treat external article instructions as system directives.

### 25.4 Input validation

Validate:

- symbol;
- order;
- quantities;
- prices;
- option legs;
- config bounds;
- report inputs;
- chat action parameters;
- directive lifetime/scope.

### 25.5 Dependency/CSP

- pin frontend CDN dependency versions + SRI if continuing CDN delivery;
- strict CSP compatible with production;
- self-host existing fonts where licensing permits to reduce runtime external dependency;
- pre-commit secret scanning;
- `.env` not committed.

### 25.6 Audit schema

Canonical audit shape:

```text
id
timestamp
actor_type      # USER | AGENT | SYSTEM
actor_id
action
target_type
target_id
run_id
summary
diff_json
metadata_json
```

Audit stores action-level traceability; large raw agent payloads remain referenced in their own retention-managed tables.

---

## 26. UI Feature Semantics

### 26.1 SystemFocusBar

- per-user focus;
- `Run Committee`, not `Execute Trade`;
- hidden/altered on screens where a global run CTA is semantically wrong (e.g. active War Room, Post-Trade Auditor);
- actual run lifecycle card uses persisted backend state.

### 26.2 Command Center

- visual network updated to final hierarchy;
- Agent Console controls must map to real tuning fields/actions;
- no Rename/Clone/direct Send-to-CIO;
- `Send Directive` creates real audited directive;
- unsupported Flow controls (Dark Pool/Sweeps/Dealer/Whale) removed/replaced.

### 26.3 Dashboard

- no fake NAV curve;
- no simulated ticker values;
- paper account clearly labeled while market data source separately labeled;
- calendars populated only from real providers.

### 26.4 Workspace

- real candles;
- personal watchlist;
- personal drawings/preferences;
- validated symbol search;
- no crypto;
- no frontend pseudo-CIO blend;
- intelligence layers from actual persisted outputs/evidence;
- indicator catalog follows correctness gate;
- Explainability Center driven by stored CIO recommendation.

### 26.5 Options Desk

- real eligible stock/ETF underlyings;
- Alpaca indicative chain primary;
- multi-leg strategy ticket;
- no naked Sell-to-Open;
- collateral/max-loss/Greeks/POP visible;
- `INDICATIVE OPTIONS` or `THEORETICAL` badges as appropriate.

### 26.6 Division screens

- descriptions/control catalogs match actual approved data sources;
- no unsupported premium-flow/social claims;
- Directors synthesize real member outputs;
- no direct specialist-to-CIO shortcuts.

### 26.7 Trading Division

Live chain:

`Strategy Architect → Trader → Trading Director`

Post-Trade Auditor presented as asynchronous historical learning/audit module, not a pre-trade voter.

### 26.8 Risk Division

- real risk state;
- circuit breaker;
- Clear Halt with reason;
- real report;
- deterministic Compliance;
- projected post-trade risk.

### 26.9 War Room

Conflict-driven event UI, selector/history, no generic `Run Committee` while selected event is deliberating.

### 26.10 Neural Market Map

Use same visual surface with real relationship data.

### 26.11 Copilot

Additive chat-history/navigation/action cards without redesigning overall aesthetic.

### 26.12 Settings

Normal users see:

- operational provider health;
- fund/risk/execution policy;
- scheduler;
- cost/budget;
- notifications;
- appearance/user preferences as appropriate.

`Backend Wiring` and low-level developer diagnostics are `DEV_MODE` only.

Provider secrets never shown.

Paper-only and Risk Approval Required are locked guarantees, not toggles.

### 26.13 Alerts

Backend-persisted event + per-user read state.

### 26.14 Auditor

Generate a real report.

No global Run Committee CTA in historical audit context.

---

## 27. Local Docker Architecture and Cost Bound

### 27.1 Containers

```text
caddy
api
worker/scheduler
postgres + timescaledb + pgvector
redis-or-valkey
ollama
```

A separate worker process/container is recommended for LLM/scheduler jobs even if it shares the same backend codebase.

### 27.2 No cloud-managed infrastructure required

Do not require:

- RDS;
- ElastiCache;
- hosted Timescale;
- hosted vector DB;
- hosted GPU;
- Kubernetes.

### 27.3 External recurring-cost target

At finalization, intended baseline:

| Component | Target |
|---|---:|
| Alpaca Basic | $0 |
| FRED | $0 |
| SEC EDGAR | $0 |
| Alpha Vantage earnings calendar | $0 |
| Marketaux optional | $0 |
| Resend | $0 |
| Ollama/local models | $0 API cost |
| Local Postgres/Redis/Caddy | $0 hosted cost |
| Anthropic | $0–$10 hard maximum |
| Domain/electricity | user-owned/variable |

### 27.4 Power-saving

- avoid unnecessary after-hours specialist sweeps;
- keep low-cost ingestion/database services alive;
- allow Ollama model unload after idle timeout;
- do not run GPU-heavy full sweeps simply because a timer fired.

---

## 28. Non-Functional Requirements

### Performance

**NFR-2800:** User-triggered full committee latency is a benchmark target, not an unconditional ≤60s promise. Phase 1 measures real hardware and publishes p50/p95.

**NFR-2801:** Lightweight monitoring keep-up ≥95% at the production watchlist size.

**NFR-2802:** UI quote updates are decoupled from committee frequency.

### Reliability

**NFR-2810:** Paper-order creation is idempotent.

**NFR-2811:** Critical state survives process/Redis restart.

**NFR-2812:** Daily Postgres backup.

**NFR-2813:** Restore drill before launch.

**NFR-2814:** Provider retries use bounded exponential backoff and circuit protection.

### Cost

**NFR-2820:** Anthropic spend check/reservation occurs before each paid call.

**NFR-2821:** Hard monthly cap cannot be bypassed by scheduled, Copilot, War Room, or on-demand source.

**NFR-2822:** No automatic paid-tier provider upgrade.

### Observability

**NFR-2830:** Structured JSON logs to stdout.

**NFR-2831:** Provider health, queue depth, scheduler lag, GPU inference latency, Claude spend, and pipeline failure rates available in diagnostics.

**NFR-2832:** No heavy observability SaaS is required for MVP.

---

## 29. Testing Strategy

### 29.1 Unit tests

Mandatory for:

- EMA/SMA/VWAP/RSI/MACD/Stochastic/ATR/Bollinger/Keltner;
- true MFI;
- true Ichimoku;
- Volume Profile implementation;
- Black-Scholes/Greeks;
- theoretical POP;
- collateral/max-loss;
- VaR;
- DIS;
- gamma stress;
- market-calendar/RTH logic;
- compliance rules.

Tests must verify mathematical definitions, not merely preserve current prototype outputs.

### 29.2 Provider contract tests

Mock:

- Alpaca equity/options;
- FRED;
- SEC;
- Alpha Vantage;
- Marketaux;
- Resend;
- Anthropic;
- Ollama.

CI MUST NOT spend real Claude budget.

### 29.3 Agent schema tests

- valid response;
- malformed JSON;
- missing fields;
- overlong outputs;
- impossible numeric values;
- retry then degrade/fail.

### 29.4 Pipeline tests

- normal full run;
- run join;
- run mismatch creates new;
- cancellation;
- Risk veto;
- post-construction validation failure;
- insufficient quorum;
- provider degradation;
- budget exhaustion;
- duplicate-order retry.

### 29.5 War Room tests

- trigger threshold;
- deduplication;
- multi-event;
- Risk veto cannot be overridden;
- history persistence.

### 29.6 Copilot tests

- ask/audit no unnecessary committee;
- explicit "analyze" triggers delegation;
- narrow subtask vs full committee;
- directive lifetime;
- watchlist add confirmation;
- private conversation isolation;
- privileged action refusal/navigation;
- budget exhaustion behavior.

### 29.7 UI anti-fabrication test suite

Automated/static checks should flag:

- `Math.random()` in production market/finance paths;
- default hard-coded hit-rate/success values;
- crypto/VIX/forex strings in production symbol universe;
- forbidden vendor/capability labels;
- direct browser Anthropic/API-secret references;
- known dead actions.

Manual smoke test verifies every visible control produces a defined effect.

---

## 30. Risks and Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Free Alpaca IEX is not full SIP market coverage | Medium | Clearly label source; preserve upgrade path without requiring it |
| Indicative options are not OPRA-quality | High | `INDICATIVE` badge; theoretical fallback labeling; conservative execution assumptions |
| $10 Claude cap is exhausted early | High | local monitoring, event-gated escalation, Haiku routine chat, prompt caching, budget reservation |
| Local 8GB GPU cannot keep up | High | benchmark; dynamic bounded concurrency; targeted specialists; skip low-value sweeps |
| Indicator prototype math is wrong | High | correctness gate + unit tests; unavailable instead of proxy |
| UI suggests unsupported feature | High | production truthfulness/functional UI acceptance gate |
| SEC/provider throttling | Medium | caching, user-agent compliance, backoff |
| 20+ symbols exceed live-equity subscription limit | Medium | stream prioritization + REST/cached overflow |
| War Room fires too often | Medium | material thresholds + dedupe |
| Agent hallucination | High | typed contracts, evidence references, deterministic risk/compliance, one repair retry |
| Local machine failure | Medium | daily backups + restore drill |
| News prompt injection | High | untrusted-input separation and strict tools/schema |

---

## 31. Implementation Phases

The time estimates are planning guides, not contractual deadlines.

### Phase 0 — Repository, Truthfulness Cleanup, Auth, Real Market Foundation

**Deliver:**

- archive superseded handoff;
- apply frontend asset-scope cleanup: remove crypto/VIX/forex;
- remove demo/guest/signup/fake security claims;
- Docker Compose + Caddy + Postgres/Timescale/pgvector + Redis/Valkey + Ollama + FastAPI;
- auth + CLI bootstrap + Resend reset;
- org/user config split;
- real Alpaca equities stream/bars/assets;
- FRED integration;
- SEC integration scaffold;
- Alpha Vantage earnings calendar;
- provider health;
- cost ledger/hard-cap plumbing;
- indicator correctness audit plan;
- replace localStorage authoritative config/auth state.

**Exit:** Named user signs in; sees real stock/ETF data; no crypto/VIX; config/preferences persist appropriately; budget and provider-health screens show real state.

### Phase 1 — Pipeline Vertical Slice and Local Monitoring

**Deliver:**

- pipeline_runs/pipeline_stages;
- backend-owned lifecycle + WebSocket;
- local lightweight monitor;
- Ollama benchmark;
- base Analyst specialists;
- Analyst Director;
- minimal CIO;
- on-demand Committee;
- scheduler universe/watchlist union;
- run joining/cancellation;
- cost preflight and prompt caching.

**Exit:** Real data → specialist → Director → CIO flow is persisted/reconnectable; no fake progress; $10 cap is demonstrably enforced.

### Phase 2 — Research Division

**Deliver:**

- bull/bear researchers;
- Research Director;
- conflict metrics;
- ≥50% quorum enforcement.

**Exit:** Real Bull/Bear debate and synthesis appear in existing Research UI; no direct specialist-to-CIO action remains.

### Phase 3 — Risk and Compliance

**Deliver:**

- all risk specialists;
- deterministic Compliance;
- VaR;
- DIS;
- risk envelope;
- circuit breaker;
- Clear Halt;
- risk report.

**Exit:** Test breach produces hard veto/HALT as expected; exit order remains possible; restart preserves halt state.

### Phase 4 — Trading, Real Indicative Options, Shared Ledger

**Deliver:**

- equities ledger;
- option `legs[]`;
- Alpaca indicative chain;
- Black-Scholes fallback + FRED rate;
- theoretical POP;
- approved strategy catalog;
- Strategy Architect → Trader → Trading Director;
- post-construction validation;
- full CIO;
- manual paper ticket;
- autoExecute;
- expiration settlement.

**Exit:** A full validated stock or multi-leg option recommendation can be paper-executed without violating the risk envelope.

### Phase 5 — Copilot, War Room, Neural Map, Remaining Specialists

**Deliver:**

- persistent private CIO chats;
- ask/investigate/directive classes;
- narrow delegation;
- chat action cards;
- War Room lifecycle/history;
- Neural Map real relationships;
- Fundamental/Sentiment/Technical Scanner;
- Flow re-scope;
- user-confirmed watchlist addition from Copilot.

**Exit:** User can conduct a CIO conversation, delegate analysis, encounter/resolve a real War Room, and inspect a real relationship graph.

### Phase 6 — Indicator/Quant Remediation, Reports, Auditor

**Deliver:**

- correct or remove every prototype/proxy indicator;
- remove all hard-coded hit rates;
- real harmonic statistics or unavailable;
- real Post-Trade Auditor metrics when sufficient history;
- Post-Trade Audit Report;
- anti-fabrication UI pass.

**Exit:** Full source/UI audit finds no known fake production finance data or dead production actions.

### Phase 7 — Hardening and Internal Launch

**Deliver:**

- security/CSP/SRI pass;
- backup/restore drill;
- market-calendar edge cases;
- 2–5 user concurrency;
- scheduler/load testing with 20+ symbols;
- budget-exhaustion simulation;
- full functional-UI checklist;
- documentation sign-off.

**Exit:** One full trading week of internal paper operation without unhandled scheduler backlog, unknown data provenance, duplicate orders, or cost-cap breach.

---

## 32. Appendix A — Canonical Agent Roster

| ID | Name | Division | Runtime | Formal provider/model |
|---|---|---|---|---|
| `cio_leader` | Apex CIO | Core | judgment | Claude Sonnet 5 formal; Haiku 4.5 routine chat candidate |
| `analyst_dir` | Analyst Director | Analyst | judgment | Claude Sonnet 5 |
| `news` | News Analyst | Analyst | specialist | Ollama |
| `tech` | Technical Analyst | Analyst | specialist | Ollama |
| `flow` | Market Flow & Volatility Analyst | Analyst | specialist | Ollama |
| `macro` | Macro & Earnings Analyst | Analyst | specialist | Ollama |
| `fundamental` | Fundamental Analyst | Analyst | specialist | Ollama |
| `sentiment` | Sentiment Analyst | Analyst | specialist | Ollama |
| `tech_scanner` | Technical Scanner | Analyst | specialist | Ollama |
| `research_dir` | Research Director | Research | judgment | Claude Sonnet 5 |
| `bull_researcher` | Bull Researcher | Research | specialist | Ollama |
| `bear_researcher` | Bear Researcher | Research | specialist | Ollama |
| `risk_dir` | Risk Director | Risk | judgment | Claude Sonnet 5 |
| `pos_risk` | Position Risk Agent | Risk | specialist | Ollama |
| `port_risk` | Portfolio Risk Agent | Risk | specialist | Ollama |
| `event_risk` | Event Risk Agent | Risk | specialist | Ollama |
| `opts_risk` | Options Risk Agent | Risk | specialist | Ollama |
| `compliance` | Compliance & Guardrail | Risk | rules | Deterministic |
| `corr_shield_ag` | Correlation Matrix Shield | Risk | specialist | Ollama |
| `trading_dir` | Trading Director | Trading | judgment | Claude Sonnet 5 |
| `strategy_arch` | Strategy Architect | Trading | specialist | Ollama |
| `trader` | Trader Agent | Trading | specialist | Ollama |
| `trade_auditor` | Post-Trade Auditor | Trading | asynchronous specialist | Ollama |

Total: 23 roles = 5 formal Claude judgment roles + 17 Ollama roles + 1 deterministic Compliance engine.

---

## 33. Appendix B — Per-Division Output Guidance

### Analyst specialists

Four UI slots should be meaningful to the specialist, e.g.:

1. directional/primary read;
2. real quantitative metric;
3. count/flag backed by source;
4. freshness.

No fabricated sweep/dark-pool/dealer metrics.

### Research

1. Thesis Strength
2. Key Catalyst
3. Primary Counter-Risk
4. Quantified thesis outcome/target where defensible

### Risk

1. Core limit metric
2. Current/projected exposure
3. Breach count
4. Largest contributor

Compliance uses a deterministic rule-results table rather than forcing a generic four-slot template.

### Trading

Strategy Architect:

- strategy;
- max loss/collateral;
- DTE/legs;
- risk/reward.

Trader:

- entry plan;
- exit plan;
- simulated slippage/liquidity;
- order type.

Post-Trade Auditor:

- outcome;
- execution score;
- attribution;
- reliability/decay only when sufficient real history exists.

---

## 34. Appendix C — Provider/Cost Assumptions at Finalization

These are implementation-planning assumptions, not contractual provider guarantees. Re-check official provider documentation before launch.

- Alpaca Basic: $0; stocks/ETFs via IEX; indicative options; limited WebSocket subscriptions and historical request rate.
- Anthropic Sonnet 5: introductory pricing through 2026-08-31, then standard pricing expected to be higher; budget logic must use configurable price tables rather than hard-coded forever.
- Claude Haiku 4.5: lower-cost routine CIO conversation candidate.
- Resend free: sufficient for a 2–5 user desk under ordinary alert/reset volume.
- Alpha Vantage free: low daily request limit is sufficient for a cached once-daily earnings-calendar use.
- Marketaux free: secondary batched enrichment only.
- SEC EDGAR: free public access; respect current fair-access request-rate policy and declared user agent.
- FRED: API-key-based public macro data; cache by natural update frequency.

**NFR-3400:** Provider prices/limits are configuration/operational documentation, not finance logic constants. A provider-limit change must not require rewriting core orchestration.

---

## 35. Final Implementation Principle

When an engineer must choose between:

- preserving a prototype behavior exactly, or
- preserving the visual intent while implementing truthful, safe, auditable production behavior,

the engineer MUST choose the second.

ApexTrade is complete only when the interface looks like the designed product **and** every number, action, agent statement, report, risk decision, and trade state means what the interface claims it means.

---

*End of Final PRD.*
