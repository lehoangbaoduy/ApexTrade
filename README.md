# ApexTrade — Multi-Agent AI Investment Committee Platform

**ApexTrade** is an institutional-grade paper trading platform powered by a cost-bounded multi-agent AI system. It orchestrates 23 specialized agents (4 Claude-based Director roles + 17 local Ollama specialists + 1 compliance engine) to perform autonomous market analysis, research debate, risk evaluation, trade construction, and executive decision-making—all within a strict API cost budget.

**Status:** Phase 4 (Trading & Options) in development | **Last Updated:** 2026-09-01

---

## Quick Start

### Prerequisites

- **Docker & Docker Compose** (for full deployment)
- **NVIDIA GPU** (optional but recommended for local Ollama)
- **Python 3.11+** (for local development)
- **Anthropic API key** (for Claude-based Directors)

### One-Command Deployment

```bash
make up
```

This spins up:
- **FastAPI** backend on `http://localhost:8000`
- **PostgreSQL/Timescale/pgvector** database
- **Redis** for caching
- **Ollama** with local specialist models
- **Caddy** reverse proxy on `https://localhost`
- **Frontend** static server

### Create Your First User

```bash
python backend/app/cli.py bootstrap --email your@email.com
# Enter a 12+ character password when prompted
```

Then log in at `https://localhost` with your email and password.

### Run Tests

```bash
make test
```

See `Makefile` for all available commands: `make up`, `make down`, `make logs`, `make migrate`.

---

## What Is ApexTrade?

ApexTrade is **not** a retail trading app. It's a self-directed committee of AI agents that:

1. **Autonomously analyzes** U.S. stocks, ETFs, and options using real market data
2. **Debates** bullish and bearish theses through specialized research agents
3. **Evaluates risk** across portfolio, position, event, and options metrics
4. **Constructs trades** as multi-leg strategies (spreads, straddles, covered calls, etc.)
5. **Synthesizes** executive recommendations through a CIO agent
6. **Executes** paper trades to a shared ledger (no real capital)
7. **Persists** all decisions, audits, and reasoning for review

### Core Constraints

| Constraint | Value |
|-----------|-------|
| **Trading Mode** | Paper only (no real money or broker order routing) |
| **Asset Universe** | U.S.-listed stocks & ETFs; options on eligible underlyings |
| **Users** | 2–5 named members; one shared organization |
| **Starting Capital** | $100,000 USD (paper) |
| **External API Budget** | $10/month hard maximum (Anthropic) |
| **Deployment** | Local/LAN-only (Docker Compose) |
| **Data Source** | Real market data (Alpaca Basic, FRED, Alpha Vantage, SEC Edgar) |
| **Decision Authority** | 5-stage committee approval chain |

---

## Architecture Overview

### Multi-Agent System

**23 Total Agents:**

- **4 Director Roles** (Claude Sonnet 5)
  - Strategy Architect (Analysis → Trade ideas)
  - Research Director (Debate → Consensus)
  - Risk Director (Risk metrics → Approval)
  - Trading Director (Construction → Candidate)
- **1 CIO Role** (Claude Sonnet 5 + 3-way synthesis)
- **17 Specialists** (Ollama local, QwenMoe or equivalent)
  - **Analyst Division:** News Researcher, Technical Analyst, Flow Analyst, Macro Analyst
  - **Research Division:** Bull Specialist, Bear Specialist, Synthesis Engine
  - **Risk Division:** Position Risk, Event Risk, Portfolio Risk, Options Risk, Correlation Shield, Hedging Assistant
  - **Trading Division:** Strategy Catalog, Post-Auditor
  - **Compliance:** Deterministic guardrail engine (cannot be paused)

**Agent States:**
- `Active` — runs, votes, contributes normally
- `Shadow` — runs & logs, but does not vote (for training)
- `Paused` — does not run or vote (CIO, all Directors, and Compliance cannot be paused)

### Five-Stage Pipeline

Every analysis run flows through:

```
1. Analysis
   ├─ Ticker + config → Strategy Architect + Analyst specialists
   └─ Output: Trade ideas & fundamental thesis

2. Research Debate
   ├─ Ideas → Bull & Bear specialists + Research Director
   └─ Output: Consensus conviction (Strong Buy/Buy/Neutral/Sell/Strong Sell) + reasoning

3. Risk Approval
   ├─ Conviction + portfolio → Risk specialists + Risk Director
   └─ Output: Risk envelope approval or veto (circuit breaker if needed)

4. Trade Construction
   ├─ Risk envelope → Strategy Architect + Trading Director
   └─ Output: Candidate multi-leg strategy + post-construction validation

5. CIO Review
   ├─ Candidate + all prior stages → CIO agent
   └─ Output: Accept/Reject/Reduce decision + final recommendation
```

**Key Design:**
- Risk Director approval is a **risk envelope**, not final trade legs
- Post-construction validation runs deterministically after leg construction
- CIO may accept, reject, or reduce (never increase or invent parameters)
- Hard compliance veto cannot be overridden
- War Room triggered only by **material disagreement** across divisions

### Backend Stack

```
FastAPI
├── auth/              # TOTP, password reset, OAuth prep
├── db/                # SQLAlchemy async + Alembic migrations
├── agents/            # Agent orchestration, health, schemas
├── pipeline/          # 5-stage run lifecycle + WebSocket streaming
├── risk/              # Risk engine, circuit breaker, compliance
├── cost/              # Claude spend tracking, hard-cap enforcement
├── market/            # Alpaca/FRED/Alpha Vantage adapters
├── ledger/            # Paper portfolio, fills, settlement
├── config_/           # Organization & user settings
├── watchlist/         # Symbol tracking & eligibility
├── scheduler/         # Lightweight monitor + scheduled full runs
├── pricing/           # Black-Scholes fallback for options
└── notifications/     # Alerts & feed health
```

### Database

- **PostgreSQL** + **TimescaleDB** extension (hyper-time-series tables)
- **pgvector** for embeddings (future semantic search)
- **Alembic** for schema versioning
- **Migrations** auto-applied on startup

### Frontend

- **Vanilla JS** with no build step (for simplicity)
- **Dark institutional design system**
- **Real-time WebSocket** for pipeline progress
- **Command Center** war-room interface
- **Neural Market Map** for correlation analysis
- **Copilot** persistent CIO conversation interface

---

## Key Features

### 1. Real Market Data Integration

- **Alpaca Basic** (free tier)
  - Real-time stock/ETF quotes, historical bars, trade data
  - Options chain & indicative quotes
  - Exchange calendar for regular session hours
- **FRED** (Federal Reserve)
  - Treasury yields for risk-free rate (Black-Scholes)
- **Alpha Vantage**
  - Earnings data, macro indicators
- **SEC Edgar**
  - 10-K/10-Q filings & fundamental data

**Truthfulness:** Every metric displayed must have an authoritative source or deterministic computation. No synthetic/random data in production.

### 2. Cost-Bounded AI

- **Hard budget:** $10/month Anthropic (Claude Sonnet 5 only)
- **Soft budget:** $0–$10/month external APIs
- **Cost ledger** tracks every LLM call
- When Claude budget exhausted:
  - Claude-dependent operations pause visibly
  - Free/local specialists (Ollama) continue
  - No silent fallback substitution
- **Monitoring dashboard** shows current spend + projected burn

### 3. Risk Engine & Compliance

- **Circuit Breaker:** Halts exposure-increasing orders when risk thresholds exceeded
  - Triggered by Compliance FAIL + Risk Director veto
  - Allows risk-reducing exits & continued analysis
- **Risk Envelope Approval:** Dimensions include
  - Position risk (Greeks, vega/gamma exposure)
  - Event risk (earnings, product launches)
  - Portfolio risk (correlation, concentration)
  - Options risk (IV crush, liquidity)
- **Deterministic Guardrails:**
  - No naked shorts
  - No undefined-risk short options
  - No unsupported asset classes
  - Cannot be paused by any operator

### 4. Multi-Leg Options Support

Supported strategies:
- Long/short options
- Defined-risk debit/credit spreads
- Iron butterflies, straddles, strangles
- Covered calls, cash-secured puts, protective puts, collars

**Pricing:**
- Primary: Real Alpaca options quotes (strikes, expirations, implied volatility)
- Fallback: Black-Scholes theoretical (labeled as degraded, uses real Treasury rate from FRED)
- **Probability of Profit (POP):** Deterministic from complete legs[] strategy

### 5. War Room & Disagreement Resolution

When material disagreement detected across divisions:
- Convene cross-division War Room
- Specialists from different divisions debate in context
- CIO acts as tiebreaker
- Full event persisted to searchable history
- No permanent cross-division agent subscriptions

### 6. Copilot: Personal CIO Interface

- **Persistent, private conversation** (per-user)
- **Narrow delegated investigations** ("Is XYZ earnings coming up?")
- **Audited directives** ("Add ABC to our watchlist")
- **Committee triggers** ("Run full analysis on AAPL")
- **Cannot:** Directly execute orders, submit text as trades, bypass risk/compliance
- **Can:** Prefill trade tickets, navigate to analysis screens, ask for audited advice

### 7. Neural Market Map

- Correlation heatmap of watchlist + open positions
- Real metrics (correlation, lead/lag association)
- Labeled as **association, never causation**
- Updates as market data refreshes

### 8. Audit & Reporting

- **Complete Copilot transcripts** persisted
- **Permanent action audit log** (trades, config changes, directives, risk events)
- **Real Risk Report** export (risk envelope, vetos, circuit-breaker events)
- **Post-Trade Audit Report** export (fills, settlement, P&L, risk outcome)
- **Agent Health Log** (per-agent performance, retry counts, failures)

---

## API Overview

### Authentication

```bash
POST /api/auth/login
  body: { email, password }
  returns: { access_token, refresh_token }

POST /api/auth/totp/generate
POST /api/auth/totp/verify
  (TOTP setup for 2FA)

POST /api/auth/password-reset
  (Email-based password reset flow)
```

### Pipeline & Runs

```bash
POST /api/pipeline/runs
  body: { symbol, config }
  returns: { run_id, stage, progress }
  (Kicks off analysis run)

GET /api/pipeline/runs/{run_id}
  returns: { stage, agents, results, recommendations }

WebSocket /api/pipeline/ws/{run_id}
  (Stream pipeline progress in real-time)

GET /api/pipeline/runs
  (List all runs with filters)

POST /api/pipeline/runs/{run_id}/cancel
  (Best-effort cancellation)
```

### Agents & Health

```bash
GET /api/agents
  returns: [ { id, name, role, division, state, health_status } ]

PATCH /api/agents/{agent_id}
  body: { state: "Active" | "Shadow" | "Paused" }
  (Adjust agent contribution level)

GET /api/agents/{agent_id}/health
  returns: { status, last_run, error_rate, latency_p95 }
```

### Risk & Compliance

```bash
GET /api/risk/envelope/{run_id}
  returns: { approval_status, constraints, veto_reason }

GET /api/risk/circuit-breaker
  returns: { status: "HEALTHY" | "HALTED", reason, clear_required }

POST /api/risk/circuit-breaker/clear
  body: { reason }
  (Requires human authentication; logs reason)
```

### Market Data & Watchlist

```bash
GET /api/market/assets
  query: { query }
  returns: [ { symbol, name, type, eligible } ]

POST /api/market/bars
  body: { symbol, timeframe, start, end }
  returns: [ { time, open, high, low, close, volume } ]

GET /api/watchlist
  returns: [ { symbol, added_date, user_opted_out } ]

POST /api/watchlist
  body: { symbol }

DELETE /api/watchlist/{symbol}
```

### Ledger & Portfolio

```bash
GET /api/ledger/portfolio
  returns: { nav, cash, positions: [ { symbol, qty, cost_basis, unrealized_pnl } ] }

POST /api/ledger/tickets
  body: { symbol, legs: [ { side, qty, strike, expiry } ] }
  returns: { ticket_id, candidate_strategy }

POST /api/ledger/tickets/{ticket_id}/execute
  (Submit ticket for execution in next regular session)

GET /api/ledger/fills
  query: { symbol, start, end }
  returns: [ { time, symbol, qty, price, settlement } ]
```

### Configuration & User Preferences

```bash
GET /api/config/org
  returns: { nav_start, trader_names, risk_policy, scheduler_config }

PATCH /api/config/org
  body: { risk_policy, scheduler_interval, ... }

GET /api/config/me
  returns: { email, system_focus_symbol, watchlist_prefs, chart_prefs }

PATCH /api/config/me
  body: { system_focus_symbol, ... }
```

### Reports & Exports

```bash
GET /api/reports/risk?start=DATE&end=DATE
  returns: PDF | JSON (Risk Report)

GET /api/reports/post-trade?trade_id=ID
  returns: PDF | JSON (Post-Trade Audit Report)

GET /api/reports/agent-health
  returns: JSON (Per-agent performance log)
```

---

## Development & Testing

### Environment Setup

```bash
# Create & activate venv
python3.11 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt

# Create .env from template
cp .env.example .env
# Fill in: ANTHROPIC_API_KEY, ALPACA_API_KEY, FRED_API_KEY, etc.
```

### Running Locally

**Option A: Full Docker stack**
```bash
make up
```

**Option B: Backend only (for development)**
```bash
# Terminal 1: PostgreSQL + Redis + Ollama
docker compose -f deploy/docker-compose.yml up postgres redis ollama

# Terminal 2: FastAPI dev server
cd backend
uvicorn app.main:create_app --reload --host 0.0.0.0 --port 8000

# Terminal 3: Frontend (simple HTTP server)
cd frontend
python -m http.server 8001
```

### Testing

```bash
# Run all tests
make test

# Run specific test file
pytest backend/tests/test_pipeline_driver.py -v

# Run with coverage
pytest --cov=backend/app backend/tests

# Watch mode (if pytest-watch installed)
ptw backend/tests
```

**Test Structure:**
- Unit tests for utilities, schemas, services
- Integration tests for API endpoints, database operations
- E2E tests for pipeline flows (Playwright)
- Conftest isolation fixtures per test

### Code Quality

```bash
# Format
black backend/

# Lint
flake8 backend/

# Type check
mypy backend/

# All together
make lint  # (if configured in Makefile)
```

### Database Migrations

```bash
# Auto-generate migration from schema changes
cd backend
alembic revision --autogenerate -m "Add risk_envelope table"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1
```

---

## Configuration

### Environment Variables

```bash
# API Keys
ANTHROPIC_API_KEY=sk-ant-...
ALPACA_API_KEY=...
ALPACA_SECRET_KEY=...
FRED_API_KEY=...

# Database
DATABASE_URL=postgresql+asyncpg://user:pass@postgres:5432/apextrade

# Redis
REDIS_URL=redis://redis:6379/0

# Ollama
OLLAMA_HOST=http://ollama:11434
OLLAMA_MODEL=qwen2-moe:7b-moe-q4_1  # or your chosen model

# Claude (cost control)
ANTHROPIC_BUDGET_CENTS=1000  # $10/month = 1000 cents

# Session
SECRET_KEY=your-secret-key-here
DEBUG=false
```

### Organization Configuration

Edit via API or CLI:

```json
{
  "nav_start_cents": 10000000,  // $100,000
  "trader_names": ["Alice", "Bob"],
  "risk_policy": {
    "max_position_loss_pct": 5.0,
    "max_portfolio_loss_pct": 10.0,
    "max_options_leverage": 2.0
  },
  "scheduler_monitor_interval_minutes": 5,
  "scheduler_committee_interval_minutes": 30,
  "tradable_assets_only": true,
  "require_risk_approval": true,
  "require_cio_approval": true
}
```

### User Preferences

Per-user settings stored separately:

```json
{
  "system_focus_symbol": "AAPL",
  "watchlist_opt_out": ["XYZ"],
  "chart_timeframe": "1h",
  "notification_preferences": {
    "email_on_risk_alert": true,
    "email_on_trade_execution": true,
    "push_on_war_room": true
  }
}
```

---

## Production Deployment

### Caddy Reverse Proxy

See `deploy/Caddyfile` for TLS termination, static serving, and API routing:

```
:443 {
  root * /frontend
  file_server
  reverse_proxy /api/* http://backend:8000
  reverse_proxy /ws http://backend:8000
  tls internal
}
```

### Docker Compose

Full stack in `deploy/docker-compose.yml`:
- PostgreSQL with TimescaleDB
- Redis
- Ollama (GPU support)
- FastAPI backend
- Caddy reverse proxy
- Frontend static files

### Scaling Notes

- **Ollama concurrency:** Configurable queue depth; benchmark on your GPU
- **Claude cost control:** Hard-cap enforced; visible pause when exhausted
- **Local deployment:** Single machine (recommend 16GB RAM, NVIDIA GPU)
- **Multi-user session:** SharedResource concurrency via asyncio locks
- **Database backups:** PostgreSQL point-in-time recovery recommended

---

## Project Structure

```
ApexTrade/
├── backend/
│   ├── app/
│   │   ├── agents/          # Agent orchestration, schemas, health
│   │   ├── auth/            # Login, TOTP, password reset
│   │   ├── config_/         # Org & user settings
│   │   ├── core/            # Logging, error handling
│   │   ├── cost/            # Cost ledger, hard-cap enforcement
│   │   ├── db/              # SQLAlchemy models, async session
│   │   ├── ledger/          # Paper portfolio, fills, settlement
│   │   ├── market/          # Data provider adapters
│   │   ├── notifications/   # Alerts, feed health
│   │   ├── pipeline/        # 5-stage run lifecycle
│   │   ├── pricing/         # Black-Scholes, Greeks
│   │   ├── quality/         # Anti-fabrication checks
│   │   ├── risk/            # Risk engine, circuit breaker
│   │   ├── scheduler/       # Monitor, scheduled runs
│   │   ├── watchlist/       # Symbol eligibility
│   │   ├── cli.py           # CLI bootstrap
│   │   └── main.py          # FastAPI app factory
│   ├── migrations/          # Alembic schema versions
│   ├── tests/               # Comprehensive test suite
│   ├── alembic.ini          # Alembic config
│   ├── requirements.txt     # Python dependencies
│   └── Dockerfile
├── frontend/
│   ├── index.html           # Single-page app
│   ├── app.css              # Dark institutional design
│   ├── js/
│   │   ├── auth.js          # Login, session
│   │   ├── api.js           # API client
│   │   ├── pipeline.js      # Run orchestration UI
│   │   ├── copilot.js       # CIO conversation interface
│   │   ├── war-room.js      # Disagreement resolution UI
│   │   ├── neural-map.js    # Correlation heatmap
│   │   └── ...
│   ├── screenshots/         # Visual references (archived)
│   └── uploads/             # User-uploaded files
├── deploy/
│   ├── docker-compose.yml   # Full stack
│   ├── Caddyfile            # Reverse proxy config
│   └── Dockerfile.* 
├── docs/
│   ├── ApexTrade_PRD_Final_Reconciled.md    # Authoritative spec
│   ├── ENGINEERING_HANDOFF_FINAL.md         # Implementation guide
│   ├── IMPLEMENTATION_PLAN.md               # Milestone tracking
│   └── archive/             # Superseded docs
├── pyproject.toml           # Project metadata, pytest config
├── Makefile                 # Common commands
└── README.md                # This file
```

---

## Key Design Decisions

| ID | Decision | Rationale |
|----|----------|-----------|
| D1 | Paper trading only, permanently | Remove real-money risk; focus on AI committee logic |
| D2 | U.S. stocks & ETFs only | Simplify compliance, data sourcing, regulatory surface |
| D3 | Options on eligible underlyings | Expand strategy space while maintaining risk control |
| D4 | 23-agent ensemble (Claude + Ollama) | Specialized roles + local model cost efficiency |
| D5 | $10/month Claude hard cap | Ensure cost-bounded operation; pause gracefully when exhausted |
| D6 | 5-stage pipeline approval chain | Enforce separation of concerns; prevent single-point decision |
| D7 | Risk envelope approval, not final legs | Enable flexible strategy construction within approved risk |
| D8 | Hard compliance veto (cannot be overridden) | Unambiguous guardrail; operator cannot bypass |
| D9 | War Room only on material disagreement | Avoid overhead; focus on genuine conflicts |
| D10 | Real market data required for production | No synthetic/random data; truthfulness NFR-0001 |
| D11 | Alpaca Basic (free tier) primary | Minimize external costs while maintaining real quotes |
| D12 | Black-Scholes as degraded fallback | Theoretical pricing when Alpaca quotes unavailable |
| D13 | Circuit breaker blocks exposure-increasing only | Allow risk-reducing exits, continued monitoring during halt |
| D14 | Per-user Copilot, shared organization policy | Personal AI advisor + team alignment |

---

## Roadmap

| Phase | Focus | Status |
|-------|-------|--------|
| **Phase 0** | Repo, auth, real market foundation | ✅ Complete |
| **Phase 1** | Pipeline, local monitoring, analyst divisions | ✅ Complete |
| **Phase 2** | Research division, debate, synthesis | ✅ Complete |
| **Phase 3** | Risk engine, compliance, circuit breaker | ✅ Complete |
| **Phase 4** | Trading division, real options, ledger | 🔄 In Progress |
| **Phase 5** | Copilot, War Room, Neural Map | ⏳ Planned |
| **Phase 6** | Reports, Post-Trade Auditor, indicators | ⏳ Planned |
| **Phase 7** | Hardening, internal launch | ⏳ Planned |

---

## Troubleshooting

### "Claude budget exhausted"

When `ANTHROPIC_BUDGET_CENTS` is reached:
- Claude-dependent operations (Directors, CIO) pause visibly
- Local Ollama specialists continue
- Cost dashboard shows exhaustion
- **To resume:** Update `ANTHROPIC_BUDGET_CENTS` in `.env`, restart containers

### "Circuit breaker HALTED"

Exposure-increasing orders blocked. To clear:
```bash
POST /api/risk/circuit-breaker/clear
  body: { reason: "Manual reset after risk review" }
```
Requires authentication. Logged with timestamp and user.

### "Agent health FAILED"

Check agent logs:
```bash
docker compose logs backend | grep agent_name
```

Common causes:
- Ollama not responding (GPU issue, model not loaded)
- Claude API timeout (network, API overload)
- Malformed input (schema validation)

Restart agent:
```bash
PATCH /api/agents/{agent_id}
  body: { state: "Active" }
```

### Database migration conflicts

Roll back & retry:
```bash
cd backend
alembic downgrade -1
alembic upgrade head
```

---

## Contributing

1. **Read the PRD:** `docs/ApexTrade_PRD_Final_Reconciled.md` is authoritative
2. **Check implementation plan:** `docs/IMPLEMENTATION_PLAN.md` tracks milestones
3. **Branch naming:** `feature/`, `fix/`, `chore/`, `docs/`
4. **Commit style:** Conventional commits (`feat:`, `fix:`, `refactor:`, etc.)
5. **Tests required:** 80%+ coverage; run `make test` before PR
6. **Code style:** Black formatting, flake8 lint, mypy type checking

---

## Support & Feedback

- **Issues:** GitHub issue tracker (if public)
- **Docs:** See `docs/` folder for detailed specs
- **Team:** Desk-member only; no public forum

---

## License

[To be determined by organization]

---

## Appendix: Supported Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/healthz` | GET | Liveness probe |
| `/api/auth/*` | POST | Login, TOTP, password reset |
| `/api/pipeline/runs` | POST/GET | Kick off or list runs |
| `/api/pipeline/runs/{id}` | GET | Run details |
| `/api/pipeline/ws/{id}` | WS | Stream progress |
| `/api/agents` | GET | List all agents |
| `/api/agents/{id}` | GET/PATCH | Agent details, state changes |
| `/api/risk/envelope/{run_id}` | GET | Risk approval status |
| `/api/risk/circuit-breaker` | GET/POST | Check status, manual clear |
| `/api/market/assets` | GET | Symbol lookup & eligibility |
| `/api/market/bars` | POST | Historical OHLCV data |
| `/api/watchlist` | GET/POST/DELETE | Manage watched symbols |
| `/api/ledger/portfolio` | GET | Current NAV & positions |
| `/api/ledger/tickets` | POST | Submit trade ticket |
| `/api/ledger/fills` | GET | Trade fills history |
| `/api/config/org` | GET/PATCH | Organization settings |
| `/api/config/me` | GET/PATCH | User preferences |
| `/api/reports/risk` | GET | Risk report export |
| `/api/reports/post-trade` | GET | Post-trade audit export |

---

**Built with ❤️ by the ApexTrade team**
