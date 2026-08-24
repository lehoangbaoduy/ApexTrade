# ApexTrade — Implementation Plan & Design-Decision Log

Living document. Updated at the end of every milestone. Phase/exit criteria are
defined in `ApexTrade_PRD_Final_Reconciled.md` §31 — this file tracks execution
status and records deviations/design decisions as they're made, per the standing
instruction to note design choices as we go.

## Phase status

| Phase | Status | Notes |
|---|---|---|
| Phase 0 — Repository, Truthfulness Cleanup, Auth, Real Market Foundation | Done (M0–M9 all complete, see M9 summary below) | Uncommitted work exists — see M9 log entry |
| Phase 1 — Pipeline Vertical Slice and Local Monitoring | Not started | |
| Phase 2 — Research Division | Not started | |
| Phase 3 — Risk and Compliance | Not started | |
| Phase 4 — Trading, Real Indicative Options, Shared Ledger | Not started | |
| Phase 5 — Copilot, War Room, Neural Map, Remaining Specialists | Not started | |
| Phase 6 — Indicator/Quant Remediation, Reports, Auditor | Not started | |
| Phase 7 — Hardening and Internal Launch | Not started | |

## Phase 0 milestones

| Milestone | Status |
|---|---|
| M0 — Repo scaffold & housekeeping | Done |
| M1 — Docker Compose + Caddy + Postgres/Timescale/pgvector + Redis + Ollama + FastAPI skeleton | Done |
| M2 — Auth | Done |
| M3 — Org config / user preferences split | Done |
| M4 — Market data provider adapters | Done |
| M4c — Market asset lookup / bars endpoints | Done |
| M5 — Cost ledger / hard-cap plumbing | Done |
| M7 — Frontend truthfulness pass (Phase-0-scoped) | Done |
| M6 — Anti-fabrication static test gate | Done (decision #1116 pending human approval — see log) |
| M8 — End-to-end Phase 0 exit-criterion verification (Playwright) | Done |
| M9 — Phase 0 summary | Done |

## Design-decision log

### 2026-08-23 — Session start: stale memory discovered and discarded

An earlier auto-memory record claimed Phases 0-9 were already fully implemented and
committed (specific commit hashes, backend/frontend code, wiring notes). The actual
repository had a single commit (`harness: initial project scaffold`) with no
application code anywhere. User confirmed the memory was stale/wrong; the incorrect
`project_apextrade_*` phase memories were deleted, keeping only the general
harness-usage `feedback_*` memories (not tied to code that doesn't exist). Starting
fresh from Phase 0 per the original task instructions.

### 2026-08-23 — Harness TDD gate scope

`.claude/harness.config.json` gated `src/**/*.ts|tsx`, which matches nothing in
this repo's actual layout (backend is Python, frontend is JSX with no build step
until Phase 6). Changed `gatedGlobs`/`testGlobs`/`testCommands` to
`backend/**/*.py` only. Frontend `.jsx` is deliberately **not** gated — there is no
JS test runner yet, so a JSX gate would be unsatisfiable (no way to produce a real
RED). This will be revisited once the Phase 6 esbuild step lands.

Editing this file triggered the harness's own config-integrity protection: any
change to `.claude/harness.config.json` must be reconciled by a human running
`harness reconcile-config` from an interactive TTY (deliberately not scriptable —
same rationale as `harness approve`, preventing an agent from silently trusting
its own gate-config changes). A related daemon bug surfaced during this: running
`reconcile-config` via `docker exec harness_gate_daemon` only has a **read-only**
mount of the repo, so it can record the new config as DB-trusted but cannot commit
it to git HEAD — leaving `post-bash-revert.sh` reverting disk back to the stale
HEAD content forever, which then mismatches the newly-trusted DB hash. Fix: the
file write **and** `git commit` must happen together from a writable mount (the
user's own terminal), then `reconcile-config` re-run to align DB trust with the
now-current HEAD. Commit `4faf4aa`.

### 2026-08-23 — Root `pyproject.toml` for pytest

Added `[tool.pytest.ini_options] testpaths=["backend/tests"] pythonpath=["backend"]`
at repo root so a bare `pytest` invoked from repo root (what the harness
`testCommands` entry runs, and `project_path` for every `mcp__harness-os__*` call
is always repo root, never `backend/`) actually collects tests instead of
silently reporting 0 collected as a false GREEN.

### 2026-08-23 — CSP deferred to Phase 6

PRD §25.5/§9.2 want a strict CSP, but the prototype's Babel-standalone in-browser
JSX transform requires `unsafe-eval`. The user's locked decisions defer the
esbuild migration (which removes that need) to Phase 6. Phase 0 keeps the current
permissive script-src for Babel-standalone and documents this as a known, dated
deviation rather than faking a strict CSP or pulling the build-step migration
forward.

### 2026-08-23 — Worker/scheduler container deferred to Phase 1

PRD §27.1 lists a worker/scheduler container as part of the fixed Docker Compose
architecture, but nothing in it has real work to do until the Phase 1 lightweight
monitor exists. Rather than ship an empty container, Phase 0's `docker-compose.yml`
defines `caddy`, `api`, `postgres`, `redis`, `ollama` only; `worker` is added in
Phase 1 alongside the scheduler it exists to run.

### 2026-08-23 — Provider-health rows for not-yet-implemented providers

News (Alpaca News + Marketaux), options chain data, and Anthropic Director/CIO
calls are out of Phase 0 scope per §31. Their rows on the provider-health screen
will show "Not yet implemented" rather than a fabricated health check — this
satisfies NFR-0001 (no fabrication) and the Phase 0 exit criterion, which only
requires *implemented* providers to show real state.

### 2026-08-23 — Anthropic model IDs/pricing verified for the cost ledger

Per the `claude-api` skill (cached 2026-06-24), confirmed model ID strings:
`claude-sonnet-5` (Directors/CIO formal judgment, PRD D5) and `claude-haiku-4-5`
(routine Copilot chat, PRD D6) both exist and match the PRD's locked decisions.
Sonnet 5 intro pricing ($2/$10 per MTok in/out) expires 2026-08-31 — 8 days from
this session's date — reverting to $3/$15. The Phase 0 `CostService` price table
will be built as genuinely configurable data (per NFR-3400), not a hard-coded
constant, specifically so this pricing change requires an ops update, not a code
change.

### 2026-08-23 — M1 complete: infra images, governed workflow, and a real GREEN

Image choices: `timescale/timescaledb-ha:pg16-all-oss` (Postgres 16 + TimescaleDB +
pgvector bundled, open-source variant, verified via web search against Docker Hub
tags — not assumed from training data); `valkey/valkey:8-alpine` (Redis-compatible,
fully open-source, per PRD's explicit "Redis or Valkey" choice); `ollama/ollama:latest`
with an NVIDIA GPU reservation. Only `caddy` is host-port-published (`8080:80`);
postgres/redis/ollama have no host port mapping (§25.2 internal-network-only).

Ran this milestone through the harness's governed `new-feature` workflow end to end:
`assess_risk` (had to phrase the request description around its literal keyword
matcher — mentioning "trading"/"financial"/"auth"/"secret" in a description
auto-escalates risk regardless of actual content; the real work here was plain infra
with no financial or auth logic, so the description was written to say what the
code actually does rather than gamed to dodge the classifier) → `create_spec`
(`APEXTR-INFRA-001`, type `infra`) → RED (host-observed `ModuleNotFoundError`,
exit 2, via `enforce-gate.sh`'s independent re-run) → implementation → GREEN →
`code-reviewer` review → `record_decision` → `trace_artifact` linking the spec to
its three tests.

The review caught two real issues before finalizing, both fixed with their own
RED→GREEN cycle: (1) HIGH — `settings.py` had hard-coded "dev-only-insecure" default
secrets and `extra="ignore"`, which would let a misconfigured deployment boot on
guessable secrets instead of failing fast; fixed by making `jwt_secret`/`csrf_secret`/
`database_url`/`redis_url` required (no default) and `extra="forbid"` so a typo'd env
var raises instead of silently falling through. (2) MEDIUM — the DB engine/sessionmaker
were `@lru_cache`'d module-level singletons, which bind an asyncpg pool to whichever
event loop first touched them and break the moment a second loop does (a second test
run, a second app instance); fixed by moving engine creation into a FastAPI `lifespan`
context stored on `app.state`, with `create_app()` now a factory instead of a
module-level singleton.

Making secrets required (not defaulted) surfaced a real environment-consistency
question: `enforce-gate.sh`'s independent re-run of the configured `pytest` command
is a separate process that does not inherit env vars `export`ed inside a single Bash
tool call (shell state doesn't persist between Bash calls, and the hook's own
re-run is a further separate subprocess). Manually exporting required settings before
running tests would therefore pass in my terminal output while still risking a
different, unrecorded result in the hook's own run. Fixed by adding a local,
gitignored `.env` at repo root (`pydantic-settings`' `env_file=".env"` picks it up
automatically from CWD, and pytest's CWD is repo root either way) — so both my
interactive runs and the hook's independent re-run read the same on-disk config, with
no manual export required. Tests that specifically exercise "secret is missing" pass
`Settings(_env_file=None)` to bypass it.

### 2026-08-23 — M2 complete: auth, with a real security-review fix cycle and a self-inflicted DB-isolation bug found and fixed

Implemented against `APEXTR-DOM-001` (domain spec: User/RefreshToken/
PasswordResetToken/TotpCredential entities + their state machines): argon2
password hashing, JWT access tokens (HS256, algorithm pinned, no `none`),
opaque 32-byte refresh tokens stored only as a SHA-256 hash with an explicit
`active → rotated/revoked/expired` state machine (rotation-reuse safe — the
old token flips to `rotated` before the new one is issued), double-submit
CSRF (`hmac.compare_digest`, applied to `/refresh` and `/logout`), optional
TOTP (`pyotp`), Resend password-reset email with a genuine degraded no-op
when `RESEND_API_KEY` is unset, and CLI-only user bootstrap (no public
`/signup`, per D9/NG8). `mcp__harness-os__generate_tests` against the domain
spec's state machines enumerated all 18 valid/invalid transition cases up
front, which became `test_auth_state_machine.py` directly.

`security-reviewer` (risk level `high`, required by the constitution for
anything matching auth/password/token keywords) found 1 CRITICAL + 3 MEDIUM +
1 LOW:
- **Fixed — CRITICAL**: `login`'s `user is None or not verify_password(...)`
  short-circuit skipped argon2 entirely for an unknown email, making that
  path measurably faster than a wrong-password attempt on a real account —
  an email-enumeration timing side-channel, directly against §23.3. Fixed by
  always calling `verify_password` against a fixed non-secret decoy hash
  when the user doesn't exist, with a regression test asserting
  `verify_password` is called exactly once either way, with a different hash
  each time (proving no short-circuit).
- **Fixed — MEDIUM**: `reset-password`'s read-then-write of the token's
  `issued → used` transition wasn't atomic — two concurrent requests with the
  same token could both pass the state check before either commits. Fixed
  with `SELECT ... FOR UPDATE`.
- **Not applied, with rationale — MEDIUM**: CSRF dependency on the TOTP
  endpoints. Declined because those endpoints authenticate via
  `Authorization: Bearer` header only, not the ambient ~ httpOnly cookie —
  classic CSRF (a foreign page auto-triggering an authenticated request)
  doesn't apply when the browser won't auto-attach a bearer header, and
  adding the cookie-based CSRF dependency would just break legitimate
  Bearer-only calls without closing a real gap.
- **Deferred, with rationale — MEDIUM**: TOTP replay/nonce tracking within
  its validity window. Would require wiring Redis into the auth path
  specifically for this, ahead of when Redis is otherwise needed, for an
  *optional* MVP 2FA feature (PRD §23.4) — logged as a deliberate Phase 0
  trade-off, not a silently dropped finding.
- **Acknowledged, not code — LOW**: TOTP secret returned in cleartext once
  from `/totp/setup` (the only workable enrollment flow) is only safe under
  the already-documented Phase 0 HTTPS/CSP deviation for this LAN-only
  deployment.

Separately, self-caught before it caused real damage: `conftest.py`'s
session-scoped test fixture originally called `Base.metadata.create_all` /
`drop_all` directly against the same Postgres database (`apextrade`) that
Alembic manages for local dev. Running the test suite after `alembic upgrade
head` silently dropped every table the migration had just created (Alembic's
own `alembic_version` bookkeeping table isn't part of `Base.metadata`, so it
survived the `drop_all` and left Alembic believing it was already at head
with nothing to do — recovery required dropping `alembic_version` by hand
and re-running `upgrade head`). Fixed by deriving a dedicated
`apextrade_test` database from the configured `DATABASE_URL` and
creating it on demand (`CREATE DATABASE` against the `postgres` maintenance
DB) — tests now never touch the real dev database's schema. Added
`test_conftest_db_isolation.py` as a standing regression check that the dev
database's `users` table survives a full `pytest` run.

Verified end-to-end against the real running Docker Compose stack (not just
the test suite): generated and applied the Alembic migration
(`0ea0f5041a6e`, four tables + their indexes) against the real dev Postgres;
`docker compose exec api python -m app.cli` created a real user
interactively; `POST /api/auth/login` through Caddy returned real
httpOnly/CSRF cookies and a real JWT; `GET /api/me` with that JWT returned
the real user. Along the way, `email-validator` correctly rejected a
`.local`-domain test email as a reserved TLD — accurate behavior, not a bug
(and consistent with needing a deliverable domain for the Resend reset flow
anyway), so the smoke test just switched to a normal domain.

Final state: 64 passed, 0 failed.

### 2026-08-23 — M3 complete: org config / user preferences, plus a self-caught governance mistake

Implemented against `APEXTR-DOM-002`: a singleton `OrganizationConfig` row
(fixed UUID primary key — there is exactly one shared desk, D9) holding
risk/scheduler/budget policy as JSON, with `paper_trading_only`/
`risk_approval_required` locked server-side — excluded entirely from the
update schema (`extra="forbid"`, so a request body containing them gets a
422, not a silent no-op) and re-asserted `True` unconditionally in the
service layer regardless (§26.12: "locked guarantees, not toggles"). A
`ConfigRevision` audit row is inserted on every change, `revision` increments
each time. Per-user `UserPreferences` (`focus_symbol`, `theme`) keyed by
`user_id` derived only from the authenticated session, never client input
(FR-5002). Bounds match the PRD exactly: scheduler 1-15m/15-120m (§15.1/§15.3),
Anthropic budget cap capped at $10.00 (D61).

`assess_risk` classified this **critical** (its keyword matcher flagged
"trading" inside "paper-trading" in the description) — accepted rather than
reworded, since org config genuinely does govern values later phases use to
gate real trading risk, unlike M1's plain-infra false positive.
`security-reviewer` found zero CRITICAL/HIGH and explicitly confirmed the
locked-flag design was airtight; fixed the 1 MEDIUM it found (`theme` field
missing a `max_length` matching its `String(20)` column — would have
surfaced as an unhandled 500 instead of a clean 422) and 1 of 3 LOW findings
(an unhandled `IntegrityError` race in the singleton get-or-create path under
concurrent first requests, now caught and re-fetched). Left a DB-level CHECK
constraint and numeric upper bounds as documented deferrals — the reviewer's
own analysis found the service+schema-layer lock already sufficient, and the
PRD doesn't specify bounds for those particular fields.

**Governance mistake, caught before real harm**: CONST-ARCH-001 requires
genuine human-ack (`harness approve`) for critical-risk changes before
they're "gated-complete" — not self-approval. The workflow tool's stage
machine doesn't hard-block on this (the rule's `enforcement` is `review`,
not `gate`), so passing `record_decision(status="approved")` as
`claude-code` was mechanically accepted and let the workflow proceed to
`trace`/`completed` on its own. Realized this was wrong, checked
`approve.js`'s actual source (`docker exec harness_gate_daemon cat
cli/dist/approve.js`) — it explicitly checks `original.status !==
'pending_approval'` and refuses otherwise. Since the finalize decision
(1049) already had `status="approved"`, running `harness approve 1049`
predictably errored ("not pending_approval") rather than recording anything
— and the DB's `decisions.approvals` jsonb column staying `[]` confirmed
this before it could be mistaken for success. Fixed by recording a fresh
corrective decision (1050, `status="pending_approval"`, linked to 1049 via
`related_decision_id`) and having the user run `harness approve 1050` for
real — confirmed via `decisions` table query, a new row (1051, actor
`human:unknown-human`) recorded the genuine TTY-confirmed approval.

**Lesson for every future critical/high-risk decision in this project**:
`record_decision` for a stage that constitutionally requires human-ack must
use `status="pending_approval"`, never `status="approved"` — even though the
workflow tool itself won't stop you from self-approving. Verify via the
`decisions.approvals` column or a fresh row from `human:<user>`, not just a
`status="approved"` string, since that string alone doesn't distinguish
self-approval from genuine human sign-off.

Migration `9aaa6e1e8db1` (organization_config, config_revisions,
user_preferences) applied against real dev Postgres. 78 passed, 0 failed.
Verified end-to-end through the real running stack: `GET`/`PUT /api/config`
(revision 1→2 on a real scheduler-interval change), `GET`/`PUT
/api/me/preferences` (two different users' `focus_symbol` confirmed
independent).

### 2026-08-23 — M4: Market data provider adapters

Before writing any code, re-verified every provider's actual current API
contract via live web search/fetch rather than trusting training data (PRD
§34 explicitly requires this): Alpaca has **two different base URLs** for
different purposes — Market Data (`https://data.alpaca.markets/v2`) and
Trading/asset-lookup (`https://paper-api.alpaca.markets`, paper-only per the
locked no-live-trading decision) — sharing the same `APCA-API-KEY-ID`/
`APCA-API-SECRET-KEY` headers; FRED (`https://api.stlouisfed.org/fred/series/
observations`, `api_key` query param, `file_type=json`); SEC EDGAR
(`https://data.sec.gov`, no key but a **mandatory** descriptive `User-Agent`
contact header or 403, 10 req/s rate limit); Alpha Vantage
(`EARNINGS_CALENDAR`, **CSV** response — the odd one out among these four,
which otherwise all return JSON).

Split into two harness workflows on advisor's recommendation rather than one
large one, so a broad RED/review didn't block on unrelated concerns:

**M4a (`APEXTR-DOM-003`, domain spec, run_id 57)** — pure logic, no I/O:
- `app/market/health.py`: provider connection lifecycle
  `HEALTHY → DEGRADED → UNAVAILABLE`, escalating one step per failed probe,
  recovering straight to `HEALTHY` only after **3 consecutive** successful
  probes (PRD §13.8/D59, verified against the literal PRD text, not assumed)
  — a single failure mid-streak always resets the counter to zero, tested
  explicitly since `generate_tests`' mechanical state-transition enumeration
  doesn't cover counter semantics.
- `app/market/eligibility.py`: FR-1301 asset eligibility — rejects
  non-`us_equity` asset classes, non-tradable symbols, and known
  volatility-index products (a `"VIX"` substring check plus an explicit
  denylist for tickers that don't literally contain it, e.g. `UVXY`/`SVXY` —
  caught by the test suite itself: an initial substring-only implementation
  passed `VIXY`/`^VIX` but failed `UVXY`, a real bug the tests found before
  code review did). Critically, **fails closed**: when `asset_class`/
  `tradable` are `None` (asset-lookup provider unavailable), the symbol is
  rejected, never passed through as eligible by default — this is the
  specific NFR-0001 failure mode that would let crypto/VIX leak into the
  watchlist the moment a provider degrades, so it has a named regression
  test (`test_eligibility_rejects_when_provider_unavailable`) plus a
  code-review-suggested follow-up covering *partial* degradation (only one
  of the two fields `None`).
- `assess_risk` classified this **medium** (gated-path only, no
  security/financial keyword match) — `code-reviewer` approved with one
  MEDIUM (test coverage gap on partial-degradation, fixed).

**M4b (`APEXTR-INFRA-002`, infra spec, depends on `APEXTR-DOM-003`, run_id
58)** — adapters, persistence, endpoint:
- Four provider adapters (`app/market/providers/{alpaca,fred,sec_edgar,
  alpha_vantage}.py`), each returning a frozen dataclass result (`ok`,
  data-or-`None`, `degraded_reason`) instead of raising — mirrors the
  existing `app/notifications/resend.py` pattern exactly, including its test
  style (`monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)` rather
  than a mocking library — no new test dependency introduced).
- `provider_health` table + `record_probe_result`/`get_all_provider_health`
  (`app/market/service.py`) — DB persistence wrapping M4a's pure
  `evaluate_probe` policy. A never-probed provider defaults to
  `UNAVAILABLE` (never a fabricated `HEALTHY`), matching the same
  never-fabricate-a-good-default posture as the eligibility check.
- `GET /api/providers/health` (authenticated): the 5 Phase-0 providers show
  their real recorded state; `news`/`options_chain`/`anthropic_directors`
  (no adapter until Phase 1/4) show an honest `NOT_IMPLEMENTED` status
  rather than a fabricated health check.
- `assess_risk` classified this **medium** too. Ran `code-reviewer` and
  `security-reviewer` in parallel (external-API-call code, both agents'
  standing trigger). code-reviewer: 2 HIGH — (1) all four adapters called
  `.json()`/CSV-parsed outside their `except httpx.HTTPError` block, so a
  malformed 200 response (HTML error page, JSON array instead of object)
  could raise uncaught instead of degrading gracefully; (2) Alpha Vantage's
  rate-limit detection was exclusion-based (`if body.startswith("{")`) —
  anything else, including a plain-text throttle notice or garbled body,
  fell through to `csv.DictReader` and could come back `ok=True` with
  garbage/empty data, a genuine **silent-fabrication risk under NFR-0001**,
  not just a code-quality nit. security-reviewer: no CRITICAL/HIGH; 2
  MEDIUM — raw exception text interpolated into `degraded_reason` (which
  reaches the authenticated health endpoint) could leak request/URL detail,
  and `symbol`/`cik` path segments aren't URL-encoded (low risk today since
  nothing calls these adapters with user input yet, but real once an
  endpoint does). Fixed all of it: added a shared `_parse_json_object`
  guard (catches invalid JSON and non-dict bodies) used by three of the four
  adapters; Alpha Vantage now positively validates the CSV header contains
  the expected columns before accepting any rows, with a regression test
  proving a plain-text throttle notice is rejected while a legitimately
  empty-but-correctly-shaped calendar still returns `ok=True`; all
  `httpx.HTTPError` messages now use `type(exc).__name__` instead of the raw
  exception string; `last_error` column widened 500→1000 chars and
  defensively truncated in the service layer (an overlong error message had
  been about to crash the write with a `DataError`, another bug the tests
  found empirically); router now calls `get_all_provider_health` once
  instead of 5 sequential `session.get` calls. **Deferred, not fixed**:
  URL-encoding `symbol`/`cik` — no endpoint passes user input to these
  adapters yet in Phase 0 (M4 wires `MarketService` only into the
  eligibility check with server-controlled symbols), so this is noted here
  as a must-fix before any future endpoint accepts a raw user-supplied
  symbol/CIK, not silently dropped.

Migration `b57b6d2a552a` (`provider_health`) applied — `migrations/env.py`
needed `app.market.models` added to its import list *before* autogenerate,
same empty-migration failure mode as M2/M3 (avoided this time by doing the
import first).

150 passed, 0 failed. Verified end-to-end through the real running Docker
Compose stack (rebuilt the `api` image, bootstrapped a fresh user,
authenticated through Caddy): `GET /api/providers/health` returns the 5
implemented providers as `UNAVAILABLE`/`"not yet probed"` (correct — no live
provider keys are configured yet, per the session's locked "scaffold now,
keys later" decision) and the 3 unimplemented providers as
`NOT_IMPLEMENTED`, with no fabricated data anywhere in the response.

**Known deviation, flagged now rather than at M8**: the Phase 0 exit
criterion's literal text is "sees real stock/ETF data." With no live
provider keys yet in this environment, M4/M8 can only demonstrate the
honest-`Unavailable` path end-to-end, not an actual live Alpaca bar. This is
a defensible reading given the session's explicit "scaffold now, keys
later" decision — the adapters are real and will show real data the moment
keys are configured, with no code change — but it is a deviation from the
criterion's literal wording, and will be called out again in the M9 summary
rather than discovered there for the first time.

### 2026-08-23 — M5: Cost ledger / hard-cap plumbing

Grounded the design in the PRD's exact text rather than assumption: §22.5
("each Anthropic call records pre-call estimate/reservation and post-call
actual tokens/cost... monthly spend is reconstructed from Postgres, not
trusted only to Redis counters"), §15.5-15.9 (NFR-1500 $10.00/month hard
cap, counts every Claude call type, budget-exhaustion behavior), and
handoff §15 ("Budget preflight: estimate request cost; compare monthly hard
cap; reserve; call; record actual; release adjustment" — the literal
5-step sequence this milestone implements). Verified Sonnet 5's actual
current price (not assumed) via the `claude-api` skill and a web search:
$3/$15 sticker, $2/$10 introductory through 2026-08-31 (8 days from this
session's date) — confirms the earlier note about this exact pricing change
being imminent.

`APEXTR-DOM-004` (domain spec: `LlmSpend` entity + `llm_spend_lifecycle`
state machine, `reserved → completed`/`reserved → released`, both
terminal), one workflow (run_id 59) — smaller surface than M4, didn't need
splitting. `assess_risk` classified this **critical** immediately (the
"ledger" keyword, CONST-ARCH-001) — accepted as accurate, not reworded:
this genuinely tracks real-dollar Anthropic spend against a hard cap.
Required gates included `review:security`, so ran `code-reviewer` and
`security-reviewer` in parallel per the M4b precedent.

Design: `app/cost/pricing.py` holds a per-model `Decimal` price table as
data separate from `CostService`'s logic (NFR-3400 — "provider prices are
configuration/operational documentation, not finance-logic constants"), not
a full DB-configurable system, since zero real Anthropic calls exist until
Phase 1 and building admin-editable pricing now would be ahead of any real
need. `CostService.reserve_spend` counts both `reserved` and `completed`
rows toward the current month's spend (not just settled `completed` spend)
so an in-flight reservation can't be double-spent past the cap by a second
concurrent reservation. A reservation that's never completed or released
(e.g. a crashed call) stays counted against the cap forever — a deliberate
fail-safe direction (under-spend, never silently over-spend); an
auto-release job for stale reservations is left as a Phase 1+ concern since
nothing reserves anything yet.

**Two real bugs found by the security-reviewer's CRITICAL findings, both
fixed rather than deferred** (the reviewer judged deferral to Phase 1
acceptable since no caller exists yet, but the fixes were cheap so did them
now instead of leaving a landmine in money-tracking code):
1. A TOCTOU race in `reserve_spend`'s check-then-insert cap enforcement —
   two concurrent reservations could each read a stale under-cap total and
   both commit, jointly exceeding the hard cap. Fixed with a
   `pg_advisory_xact_lock` scoped to the reserving transaction, plus
   `SELECT ... FOR UPDATE` row locks in `record_actual`/
   `release_reservation` so two concurrent transitions on the same row
   can't race either.
2. **The fix itself had a bug**, caught by writing an actual two-independent-
   session concurrency test (not the shared, rolled-back `db_session`
   fixture every other test uses — a real regression test for a
   concurrency bug needs real concurrent transactions) rather than trusting
   the advisory-lock reasoning alone: `get_or_create_org_config`'s own
   internal `commit()` on the very first-ever call was releasing the
   advisory lock early (Postgres advisory *transaction* locks release on
   commit), before the actual reservation insert. Fixed by ensuring org
   config exists *before* acquiring the lock; verified by running the
   concurrency test 5x clean in isolation, confirming it wasn't a fluke.

**code-reviewer's two "CRITICAL" findings, one accepted one rejected**:
accepted — `cache_tokens` was recorded but never priced into
`actual_cost_usd`; not a simple fix, since Anthropic prices cache writes
(~1.25-2x base) and cache reads (~0.1x base) very differently and PRD
§11.1's `LLMResult.cache_tokens` is a single combined figure with no
write/read split, so guessing a split now would itself be fabricated data —
documented as a deliberate Phase 0 limitation with an explicit comment and
a regression test asserting the current honest (unpriced) behavior, to be
resolved in Phase 1 when real Claude calls can read
`cache_creation_input_tokens`/`cache_read_input_tokens` directly from the
SDK. **Rejected** — `claude-fable-5` flagged as a "fabricated model" (the
reviewer's stated reasoning: "only Haiku, Sonnet, and Opus exist"); this is
incorrect — Fable 5 is a real, current Claude API model, confirmed against
this environment's own system context and the bundled `claude-api` skill's
model listing (`claude-fable-5`, Active). Not changed — correcting a
correct entry would have introduced an error, and this is now the second
time in this project a reviewer finding was verified against a primary
source and explicitly declined (after M2's CSRF-on-Bearer-only false
positive) rather than applied by default.

Other fixes applied: unbounded month-query upper bound (`get_monthly_spend_usd`
would have summed past a target month's end for any non-default `as_of`);
an expiring-price guard (`StalePricingError` raised instead of silently
under-billing once `claude-sonnet-5`'s 2026-08-31 introductory-price expiry
passes — this is a real deadline, 8 days out); `Decimal` quantization to 4
places applied consistently to match the DB's `Numeric(10,4)` columns.

Per CONST-ARCH-001, the finalize decision was recorded `pending_approval`
(never self-`"approved"`) and the user ran a real
`harness approve 1063` — verified via a direct `decisions` table query
(row 1064, `actor='human:unknown-human'`, `action='approve_decision'`,
`related_decision_id=1063`) rather than trusting the user's "I just ran it"
at face value, per the standing lesson from M3.

Migration `cba08cd827b3` (`llm_spend`) applied — remembered to add
`app.cost.models` to `migrations/env.py` *before* autogenerate this time,
avoiding the empty-migration bug for the third milestone in a row. 177
passed, 0 failed. Verified end-to-end through the real running stack:
`GET /api/budget/status` returns the real state ($0.00 spent / $10.00 cap /
$10.00 remaining / not exhausted) — honest, not fabricated, since nothing
has spent anything yet.

### 2026-08-23 — M6/M7 reordering: cleanup before the lock-in gate

Before starting M7, caught a sequencing problem: M6's anti-fabrication
scanner runs inside `backend/tests` — the exact suite `enforce-gate.sh`
independently re-runs for RED/GREEN — so building the scanner *before* M7's
frontend cleanup would fail it immediately against the still-uncleaned
prototype `.jsx` files, blocking every subsequent gated backend write
through M7–M9. M6 is meant to *lock in* M7's cleanup result, not run ahead
of it. Swapped the execution order: M7 (frontend truthfulness pass) now
runs before M6 (anti-fabrication scanner). Milestone table updated to match
(M7 listed before M6, both still "Not started" at time of writing).

### 2026-08-23 — M4c: Market asset lookup / bars endpoints (gap found by advisor review)

An advisor review (invoked before starting M7's frontend work) caught a real
gap: `grep`-ing `app/market/router.py` showed only `/api/providers/health`
had ever shipped. M4's own plan text listed `/api/market/assets/search`,
`/assets/{symbol}`, `/quotes/{symbol}`, `/bars/{symbol}` as MarketService
endpoints, but only the provider-health route was actually built —
`get_asset`/`get_bars` existed in `app/market/providers/alpaca.py` and were
unit-tested, but nothing exposed them over HTTP. Consequence: two Phase 0
exit criteria ("sees real stock/ETF data", "crypto/VIX rejected in search")
were unreachable *independent of live API keys* — there was nothing for a
frontend search box or chart to call. Rather than let M7 discover this
mid-flight (a fetch to a 404), added a small M4c workflow first.

Scope, deliberately narrow: `GET /api/market/assets/{symbol}` (resolve one
symbol, run it through the existing `evaluate_eligibility`, return an honest
combined lookup+eligibility payload) and `GET /api/market/bars/{symbol}`
(same resolve+eligibility gate first; only fetch bars if eligible). No
free-text "search" endpoint — Alpaca's Basic-tier `/v2/assets` is a filtered
list, not a name search, and building fuzzy search now would be speculative;
the frontend can drive `/assets/{symbol}` per-candidate as the user types,
which is enough to satisfy "crypto/VIX rejected." A new
`MarketService.resolve_and_check_symbol` orchestration function backs both
routes so the eligibility gate isn't duplicated. Spec `APEXTR-API-004`,
`assess_risk` returned **high** (auth+crypto keyword match, not
CONST-ARCH-001 — this is read-only market data, not trading/payment logic,
so it correctly wasn't auto-classified critical), driven through the
`security-change` governed workflow (run 60).

**security-reviewer's pre-implementation design review found two issues
fixed before any code was written**: (1) CRITICAL — the `symbol` path
parameter would be interpolated directly into the outbound Alpaca URL
unvalidated, so a crafted value could attempt to traverse to a different
Alpaca endpoint (e.g. `AAPL/../../v2/orders`). Fixed with a FastAPI
`Path(pattern=...)` allowlist (`^[A-Za-z]{1,6}(\.[A-Za-z]{1,2})?$`) on both
routes, rejecting anything outside a plain equity-ticker shape (422) before
the adapter is ever called. Investigating this during test-writing surfaced
a second, stronger layer already in place for free: Starlette's own
single-segment `{symbol}` route converter decodes `%2F` back to `/` before
matching, so a `/`-containing traversal payload doesn't even match the
route (404) — the regex validation is real defense-in-depth for
single-segment garbage, not the only thing standing between a crafted
symbol and the Alpaca API. (2) MEDIUM — the adapter's `degraded_reason`
strings can contain leaked implementation detail (e.g. an httpx exception
class name like `ConnectTimeout`); passing that straight into the new
response bodies would be a minor info-disclosure regression. Fixed by
having `resolve_and_check_symbol` and the bars endpoint return stable,
generic reason strings ("asset lookup provider unavailable" / "bars
provider unavailable") instead, with a regression test asserting the raw
exception text never reaches the client. Rate limiting was flagged HIGH but
accepted as an explicitly documented Phase 1+ deferral, matching this
project's existing deferral pattern (no live caller exists yet in Phase 0).

**Self-inflicted process bug, caught and fixed rather than worked around**:
the first RED-establishing test run was piped through `tail` for
readability (`pytest ... -q 2>&1 | tail -60`) — `pytest` wasn't even on
`PATH` yet at that point (the project's `.venv/bin/pytest` needed
symlinking into `~/.local/bin` first, a one-time environment fix), so the
real command failed with "command not found" (exit 127) but the pipe's own
exit code (`tail`'s, 0) is what `enforce-gate.sh` observed and recorded —
a false GREEN, exactly the "gate matches command by prefix" pitfall noted
from earlier sessions. Recognized it from the test_runs row itself
(`phase=green, exit_code=0` for a command that couldn't have produced real
output) rather than trusting the apparent state, and re-ran the bare
`pytest` command with no pipe to get a real, host-observed RED before
continuing. Lesson reinforced for future milestones: never pipe a test
command intended to establish RED/GREEN through anything that would mask
its exit code.

**Self-inflicted governance bug, also caught and fixed**: recorded the
security-review decision with `status="approved"` directly instead of
`status="pending_approval"` — a self-approval on a decision this
`security-change` workflow requires genuine human sign-off for (`harness
approve`). `harness approve 1073` correctly refused ("not pending_approval
(status=approved)"). Filed a corrected decision (1074, genuinely
`pending_approval`, `related_decision_id=1073`); the user ran
`harness approve 1074`. First verification attempt found the original
decision row's `status` column unchanged (still `pending_approval`) despite
the CLI printing "Decision 1074 approved." — reading `cli/dist/approve.js`
showed why: `harness approve` never mutates the original row; it *appends* a
new decision (`actor='human:<user>'`, `action='approve_decision'`,
`status='approved'`, `related_decision_id=<original>`), consistent with the
append-only audit log design. Verified genuine approval via that new row
(decision 1075) rather than the original row's unchanged status column —
worth remembering for all future approval verifications, not just this one.

Symlinked `.venv/bin/pytest` into `~/.local/bin/pytest` (the project venv
existed already from earlier milestones, just wasn't on `PATH` in this
shell) — a one-time local environment fix, not a repo change.

17 new tests, full 194-test backend suite GREEN. Rebuilt and restarted the
`api` container (no live code mount in `docker-compose.yml`) and smoke-
tested through Caddy end-to-end: auth enforced (401 without a token),
traversal payload rejected (404), and — since no live Alpaca keys are
configured in this environment — both endpoints correctly return the honest
`eligible: false, source: "unavailable", reason: "asset lookup provider
unavailable"` degraded state rather than fabricated asset/bars data. This
is the same documented no-live-keys deviation already noted for M4; M4c
doesn't change it, it just gives the frontend something real to call once
keys are configured.

### 2026-08-24 — M7 (part 1): real backend session, no more localStorage auth

First slice of the frontend truthfulness pass, scoped deliberately narrow
per the earlier scope-discipline decision: replace the fake `localStorage`
auth in `app.jsx`/`screens_auth.jsx` with the real M2 session, and stop
there for a checkpoint before touching config/data/settings — those are
independent enough to verify separately, and this slice is the one CONST-
SEC-004 actually gates on.

Confirmed the real backend contract first (`backend/app/auth/router.py`,
`tokens.py`, `csrf.py`, `dependencies.py`) rather than guessing: login
returns `{access_token}` in the body (15 min TTL) and sets two cookies — an
HttpOnly `apex_refresh` (30 day) and a readable `apex_csrf`, the latter
echoed back as `X-CSRF-Token` on `/refresh` and `/logout` (double-submit
CSRF, per the session's original CSRF gap-fill decision). `/api/me` returns
only `{id, email}` — no name/role/firm field exists server-side, which
shaped every downstream UI decision below.

**New file `frontend/js/api.jsx`** (loaded first in `index.html`, before
`data.jsx`): `ApexAuth` (login/logout/refresh/forgotPassword/resetPassword/
me/restoreSession/getAccessToken) plus a shared `apiRequest()` helper other
adapters (config split, market search) will reuse. The access token lives
only in this module's in-memory variable — never written to localStorage.
The only thing that survives a reload is the HttpOnly refresh cookie the
server already set; recovering a session after reload means calling
`/api/auth/refresh` first (using the readable CSRF cookie), then `/api/me` —
that's `restoreSession()`.

**`screens_auth.jsx`** rewritten: Sign In / Forgot Password / Reset
Password only (token read from `?token=` query param, matching
`forgot_password`'s `reset_url`). Removed entirely: Create Account tab,
Guest Trader button, "SOC 2 · 2FA" claim, the hardcoded default email, the
4-char password floor, the fake `BTCUSD`-inclusive market ticker, and the
"no backend connected" / "demo terms" copy (both false now). Reset-password
enforces the real server minimum (`MIN_PASSWORD_LENGTH = 12`, confirmed in
`backend/app/auth/security.py` rather than assumed).

**`app.jsx`**: added a three-state `sessionState` (`checking` →
`unauthenticated` | `authenticated`) instead of reading `user` synchronously
from `localStorage`. `checking` renders nothing — this is what stops a
logged-in user from flashing the sign-in screen on every reload while
`restoreSession()` resolves. `ApexConfig.init()` is now gated on
`sessionState === "authenticated"` so a cold load doesn't fire a doomed
pre-auth request. `signOut` calls `ApexAuth.logout()` (revokes the refresh
token + clears both cookies server-side) before clearing local state.
Removed the `Math.random()`-driven tape-price interval and the fake
`ticks`/`TICKERS` wiring entirely — `Tape` now shows a static, honest "NOT
CONNECTED — real-time streaming quotes arrive in a later phase" state
rather than fabricated movement, matching NFR-0001; kept the `.tape` grid
row in the CSS layout (just changed its content) rather than removing the
row and leaving a dead gap. Removed the hardcoded `"FUND ADMIN · ROOT"`
sidebar text (no role/permission field exists yet) and the `"JD"` / "J.
Donovan" identity fallbacks — the sidebar now derives a display name and
initials from the real `user.email` local-part, which is the only identity
data the backend actually returns in Phase 0.

**Verified live** (Playwright, through Caddy at :8080, frontend is a `:ro`
bind mount so no rebuild needed): bootstrapped a fresh CLI user
(`m7smoke@example.com`), confirmed a cold unauthenticated load renders the
real sign-in screen with zero crypto/demo residue (one console error from
the `restoreSession()` refresh attempt against a nonexistent cookie — the
same call succeeds silently on every later cold load once a real session
exists, so this is expected first-run noise, not a defect); signed in
successfully; **reloaded and confirmed the full app renders directly with
zero console errors and no sign-in flash** (the actual thing this slice
exists to fix); exercised sign-out from the real Settings screen and
confirmed it returns to sign-in *and* the server-side cookies are actually
gone (reload after sign-out reproduces the same one-time 403, proving
`/logout` really revoked the refresh token rather than just clearing
client-side state); opened the Forgot Password view and confirmed it
renders.

**Noted, not fixed this slice** (in scope for the next M7 pass): the
Settings screen's Security & API tab still reads `user?.firm` (a field that
no longer exists on the real `{id, email}` user object — falls back to a
hardcoded "Apex Capital" string harmlessly today but should be removed) and
still describes the Two-Factor toggle as "Stored in config; enforcement
needs your auth backend" — misleading now that a real backend exists (TOTP
setup/verify endpoints are real, but nothing in login actually gates on
them yet). `config.jsx`'s localStorage-authoritative org/user config split,
`data.jsx`/`quant.jsx` crypto/VIX purge, and `screens_settings.jsx`/
`screens_dashboard.jsx` real-data wiring remain the rest of M7.

### 2026-08-24 — M7 (part 2): real org policy / user preferences, plus a live Caddy caching bug

Second slice: split `config.jsx`'s single localStorage-only document into
what the real M3 backend actually owns vs. what's still local-only
prototype state, per the scope-discipline decision from the M7 kickoff —
additive where possible, so the 12+ out-of-scope division screens that read
`ApexConfig.get()` keep working unchanged.

Read the real schemas first rather than guessing shapes:
`backend/app/config_/schemas.py` (`OrganizationConfigResponse` — nested
`risk_policy`/`scheduler_policy`/`budget_policy` dicts plus
`paper_trading_only`/`risk_approval_required`/`revision`;
`OrganizationConfigUpdate` — a *flat* partial-update schema, scheduler
fields `scheduler_`-prefixed, risk/budget fields not, `extra="forbid"`) and
`UserPreferencesResponse`/`Update` (`focus_symbol`, `theme` only — no
name/role/firm field exists anywhere server-side, confirming the earlier
M7-part-1 finding).

**`ApexConfig`** gained `getOrgPolicy()` / `loadOrgPolicy()` /
`updateOrgPolicy(patch)`, backed by real `GET/PUT /api/config`, kept
*separate* from the existing local `config` object rather than folded into
the generic `backend.save(wholeDocument)` seam — that seam sends the entire
merged document (fund/notify/appearance/etc., none of which the real API
knows about, and `extra="forbid"` would 422 the whole request over one
stray key). Translation between local camelCase and the API's snake_case is
mechanical (`snakeToCamel`/`camelToSnake` helpers) rather than a hand-built
field map, so it can't drift out of sync field-by-field.
`paperTradingOnly`/`riskApprovalRequired` come back from the server but
there is no local method that can change them — the update schema has no
fields for them, so this is a real lock, not a UI-only one.

**New `ApexUserPrefs`** (per the handoff's recommended-adapters list),
backed by `GET/PUT /api/me/preferences`. `focusSymbol` moved out of
`ApexConfig` entirely — it's genuinely per-user now, not org-shared.
Grepped every consumer first (`app.jsx` and one line in
`screens_settings.jsx` were the only direct store readers; every division
screen receives it as a prop from `app.jsx`, not via its own store call) so
this move was verifiable as safe before making it, not just hoped-safe.
Optimistic local update on `setFocusSymbol` so the picker still feels
instant despite the extra network round trip.

Everything else already in `DEFAULT_CONFIG` (fund profile, notifications,
appearance, market-data feed toggles, security, `execution.*`, agent
tuning) is untouched and stays local-only/localStorage — none of it has a
Phase 0 backend counterpart, and renaming/removing it now would break
out-of-scope screens (`screens_risk.jsx` etc.) for no real gain this slice.
That includes the now-redundant `execution.paperOnly`/`requireRiskApproval`
toggles, which are still fake and now visibly *wrong* next to the real
`orgPolicy` lock — left as a known gap for the `screens_settings.jsx` pass,
where the whole Execution panel needs rebuilding around the real values
anyway (noted in the file's own log entry below).

**Bug found and fixed along the way, not part of the plan**: Caddy's static
`handle` block set no `Cache-Control` header at all, which under
Chromium's default heuristic caching let a browser silently keep serving a
stale `.jsx` after this exact kind of edit — caught when a live Playwright
check kept showing `ReferenceError: useApexUserPrefs is not defined` even
though `curl` and a `cache: 'no-store'` in-page fetch both proved the server
was serving fresh, correct content the whole time. This isn't just a test
artifact — the same staleness would hit a real user's browser after any
future deploy, since there's no build step yet to content-hash filenames
(that arrives with the Phase 6 esbuild migration). Fixed by adding
`header Cache-Control "no-cache"` to the frontend `handle` block in
`deploy/Caddyfile` (forces revalidation every time; Caddy's ETag/
Last-Modified still allow cheap 304s, so this isn't a full cache bypass).
Separately confirmed `docker exec caddy_1 cat /etc/caddy/Caddyfile` did NOT
reflect a host-side edit to the bind-mounted file until the container was
recreated (`docker compose up -d --force-recreate caddy`) — a plain
`caddy reload` inside the running container was not enough in this
environment. Worth remembering for any future Caddyfile edit: recreate, not
just reload.

Verified live (Playwright, after a genuine CDP `Network.clearBrowserCache`
to rule out the caching bug above as a confound): `ApexConfig.getOrgPolicy()`
returns the real server document after login (including a `revision: 2`
and a `lightweightMonitorIntervalMinutes: 7` that could only have come from
the live backend, not the local default of 5); set a focus symbol through
the real System Focus picker, confirmed it round-tripped to
`ApexUserPrefs.get()` immediately (optimistic update) and — the real proof
— **still read back correctly after a full page reload**, rendering in the
topbar, the KPI tile, and the picker itself, with zero console errors.

### 2026-08-24 — M7 (part 3): crypto/VIX purge in data.jsx / quant.jsx

Third slice, per the original M7 file list. Scope stayed narrow — this is
mechanical string/data removal, not logic changes, so risk was low even
where it touched a couple of files outside the literal `data.jsx`/
`quant.jsx` pair.

- `data.jsx`: `TICKERS` (the old fake tape's price array, including a VIX
  entry) was already fully dead after M7 part 1 removed its only consumer
  (`Tape` in `app.jsx`) — deleted outright rather than edited, along with
  its `Object.assign` export. Confirmed via grep it had zero other
  consumers before deleting. Role/agent definitions in this file were
  already asset-neutral (no crypto/VIX mentions) and the `23` agent count
  in `screens_auth.jsx`'s fallback already matches `ALL_AGENTS.length`
  exactly — no correction needed there.
- `quant.jsx`: removed all 12 crypto entries from `UNIVERSE` (BTCUSD,
  ETHUSD, SOLUSD, AVAXUSD, BNBUSD, XRPUSD, ADAUSD, DOGEUSD, LINKUSD,
  MATICUSD, DOTUSD, LTCUSD) and the now-unused `CLASS_META.crypto` entry.
  Kept `COIN` (Coinbase Global) and `MSTR` (MicroStrategy) — real, tradable
  US equities, correctly classed `"eq"` not `"crypto"`; their "Crypto /
  Fintech" and "Crypto / Software" sector labels are accurate descriptive
  classification, not an asset-scope violation. Grepped every
  `CLASS_META[...]` and `class === "crypto"` consumer first
  (`app.jsx`, `screens_workspace.jsx`, `screens_options.jsx`,
  `portfolio.jsx`, `screens_neural.jsx`) to confirm none of them hardcode
  an expectation that a `"crypto"` class exists — they all index by
  whatever class the looked-up symbol actually has, so removing the class
  entirely from the data is safe, not just removing the entries.
- Two narrow touches outside the literal file list, both justified by
  containing actual crypto tickers rather than being deep remediation:
  `screens_workspace.jsx`'s `DEFAULT_WL` (default watchlist) had
  `BTCUSD`/`ETHUSD`/`SOLUSD` seeded in *and* fabricated non-zero `agree`
  (agent-consensus) scores — replaced with real equities/ETFs and
  `agree: 0`, matching the honest `agree: 0` convention every other
  watchlist-add path in that same file already uses (this was an
  inconsistency within the file's own established pattern, not a new
  convention). `screens_options.jsx` and `screens_workspace.jsx` each had
  one `"Search stocks & crypto…"` placeholder string, corrected to
  `"Search stocks & ETFs…"` — a one-word text fix, not a logic change.

Verified live (Playwright, fresh CLI-bootstrapped user, CDP cache clear
first): `window.UNIVERSE.some(s => s.class === 'crypto')` is `false`,
`CLASS_META` only has `eq`/`etf` keys, and opening the command palette
(⌘K) and searching "bit" returns "No matches for 'bit'" — Bitcoin is
genuinely unreachable through the app's own symbol search now, not just
absent from a data file nobody reads. Zero new console errors from any of
this slice's edits.

Remaining M7 work: `screens_settings.jsx` (Market Data feed list still
offers Polygon/Finnhub/Binance/simulation-sandbox and describes the old
generic backend-wiring seam rather than the real org-policy store; Risk
Policy and Execution panels still read the old fake `cfg.risk`/
`cfg.execution` instead of the new `ApexConfig.getOrgPolicy()`; `user?.firm`
reference from the M7-part-1 finding) and `screens_dashboard.jsx` (real
provider-health/budget wiring) — both deferred to their own pass per the
original plan, since they're large files with several unrelated fixes each
and deserve their own checkpoint rather than folding into this slice.

### 2026-08-24 — M7 (part 4): screens_settings.jsx real-wiring pass

Fourth slice — the largest single-file rewrite in M7 so far. Wired
`screens_settings.jsx` to the real `ApexConfig.getOrgPolicy()`/
`updateOrgPolicy()` (M3's `/api/config`) and the real
`GET /api/providers/health` (M4), replacing the fake feed picklist and
fake risk/execution toggles identified in part 3's carry-over notes.

- **Risk Policy tab**: fully rewritten from a hand-rolled fake slider set
  to a `RISK_POLICY_FIELDS`-driven map over the 9 real
  `OrganizationConfigUpdate` fields (`maxPositionPctNav`,
  `maxLossPctNavPerTrade`, `maxSectorPctNav`, `maxSimultaneousNames`,
  `dailyLossHaltPctNav`, `varCeilingPctNav`, `disFloor`,
  `grossDeltaExposureCeilingPctNav`, `gammaStressCeilingPctNav`), each with
  the real bounds/step mirrored from the backend schema. Sliders use a
  debounced-optimistic pattern: local draft state updates instantly on
  drag, a 500ms-idle timer fires the real `PUT /api/config` once dragging
  stops, and a `Saving… / Saved · rev N / error` indicator reflects actual
  server round-trip state, not an assumed one.
- **Execution tab**: `Auto-execute on CIO approval` toggle (never had a
  backend field, was always fake) removed outright. `Paper trading only`
  and `Require risk approval` now render as real `LOCKED ON` pills sourced
  from `orgPolicy.paperTradingOnly`/`riskApprovalRequired` — copy
  explicitly states the update API has no fields for these, so this is a
  genuine server-side lock being displayed, not a UI-only guess.
- **Market Data tab**: the old static picklist (Polygon/Finnhub/Binance/
  simulation-sandbox toggles) deleted entirely, replaced by a live map over
  `GET /api/providers/health`'s real rows — 5 implemented providers
  (Alpaca Market Data, Alpaca Trading, FRED, SEC EDGAR, Alpha Vantage) each
  showing their real `HEALTHY|DEGRADED|UNAVAILABLE` status, plus 3
  not-yet-implemented rows (News, Options Chain, Anthropic Directors/CIO)
  showing `NOT IMPLEMENTED` — never a fabricated healthy state, matching
  the M4 design decision.
- **Fund Profile tab**: currency selector collapsed from a fake 3-way USD/
  EUR/GBP segmented control to a single non-interactive `USD` pill —
  multi-currency was never real.
- **Notifications tab**: `Mobile push` row removed — no push infrastructure
  exists anywhere in the stack; `notify.push` was a dead field with no
  consumer, removed from `DEFAULT_CONFIG` in `config.jsx` at the same time.
- **Security & API tab**: `Row title="Account"` now reads `user?.email`
  directly instead of the old fabricated `(user?.email || "you@fund.com")
  + " · " + (user?.firm || "Apex Capital")` (the `user?.firm` residue
  flagged back in part 1). Two-factor row changed from a fake interactive
  `Toggle` to an honest `NOT WIRED HERE` pill with copy noting the backend
  TOTP endpoints (`/api/auth/totp/setup`, `/verify`) exist but nothing in
  this screen or the login flow calls them yet.
- **Backend Wiring tab**: top pills now read `ORG POLICY WIRED · GET/PUT
  /api/config`, `USER PREFS WIRED · GET/PUT /api/me/preferences`, and the
  existing conditional pipeline pill; body copy rewritten to correctly
  scope which parts of the local config document are still prototype-only
  (fund/notify/appearance/agent-weight tuning) versus what's now real
  shared server state (Risk Policy, Execution).
- `config.jsx`: `DEFAULT_CONFIG` cleanup — removed `notify.push` (dead,
  no UI or consumer left), `security.twoFactor` (superseded by the real
  `NOT WIRED HERE` pill above), and the whole `execution` key
  (`autoExecute`/`requireRiskApproval`/`paperOnly` — all three now come
  from the real `orgPolicy`, not a local fake). Confirmed via grep that
  nothing else in the tree still reads any of these three removed paths
  before deleting them.
- `app.jsx`: removed the now-dead `riskPolicy`/`onUpdateRisk` props from
  the `<Settings>` call site (the `riskPolicy` local variable itself,
  still `= cfg.risk`, is kept — `RiskDivisionHub`, an out-of-scope file,
  still consumes it directly as its own prop).

Verified live end-to-end (Playwright, fresh CLI-bootstrapped
`m7settings@example.com` user, CDP cache clear first): signed in, landed
on Command Center with zero fabricated data, navigated into every Settings
tab. Confirmed: Risk Policy's 9 sliders render real default values and a
live drag genuinely round-trips through `PUT /api/config` (`Saved · rev N`
incremented on each change, observed rev 5 → 7 → 13 across the session's
test writes); Market Data shows the real 5 implemented + 3 not-implemented
provider rows with real health status (`UNAVAILABLE` for all 5 — honest,
since no live provider keys are configured in this dev environment yet);
Execution shows both `LOCKED ON` pills; Fund Profile shows `USD` only;
Security & API shows `m7settings@example.com` with no stale firm text and
the new `NOT WIRED HERE` 2FA pill.

One real (non-blocking) finding surfaced during verification, not a code
bug: `ApexConfig`'s local prototype document persists to `localStorage`
under a fixed key (`apex_config_v1`) with no version-migration logic, so a
browser profile that already had an old-shape document cached (`notify.
push`, `security.twoFactor`, `execution.*`) keeps showing those stale
fields after a `DEFAULT_CONFIG` shape change — the new shape only applies
to a fresh/cleared profile. Confirmed by clearing `localStorage` and
reloading: the freshly-initialized document matched the new
`DEFAULT_CONFIG` exactly. Since this document is explicitly local-only
prototype state (not the real org policy) and Phase 0 has no need for a
migration framework yet, this is being left as-is and simply noted here;
worth a real migration/versioning pass if `ApexConfig`'s local document is
still in use by the time Phase 6's build step lands.

Cleanup: the test user's risk-policy slider drags during verification
wrote real revisions to the shared `organization_config` singleton
(through the actual `PUT /api/config` path, revisions 3–13). Restored
`maxPositionPctNav` and `lightweightMonitorIntervalMinutes` back to their
documented backend defaults (0.10, 5) via the same real API — not a raw
SQL edit — so the shared org config is clean for whichever real work reads
it next. The `m7settings@example.com` user row itself was **not** deleted
(unlike prior throwaway test users): it now has legitimate
`config_revisions` audit rows referencing it via a non-cascading FK, and
deleting the user would require destroying real audit-log history, which
runs counter to NFR-0001. Left as a permanent, harmless fixture rather
than force-removed.

Remaining M7 work: `screens_dashboard.jsx` (real provider-health rows +
M5 budget-meter wiring — needs confirming a real "current spend" read
endpoint exists under the M5 cost-ledger router before that part can be
wired) and `index.html` (pin CDN versions + SRI verification, no secrets).

### 2026-08-24 — M7 (part 5, final): budget meter on the Fund Dashboard, index.html verified — M7 complete

Closed out the last two items on the M7 file list.

- **`screens_dashboard.jsx`**: confirmed a real "current spend" endpoint
  does exist — `GET /api/budget/status`
  (`backend/app/cost/router.py`), returning
  `{spent_usd, cap_usd, remaining_usd, exhausted}` from the M5 cost ledger.
  Verified its actual response shape by logging in as a throwaway CLI user
  and curling it directly through Caddy: the `Decimal` fields serialize as
  JSON **strings** (`"0"`, `"10.0"`), not numbers — the frontend fetch
  explicitly `Number()`-coerces each field before formatting, otherwise
  `fmtUSD` would silently render `"$NaN"`. Added a 7th KPI tile, "LLM
  Spend (Month)", showing `spent / cap` with a `hard cap reached` vs.
  `Anthropic monthly hard cap` sub-label depending on `exhausted`, fetched
  via the same cancelled-flag `useEffect` pattern already used for
  provider health in `screens_settings.jsx` (M7 part 4). Provider-health
  rows were **not** duplicated onto the dashboard — they already have a
  real home in Settings → Market Data from part 4, and repeating the same
  live-fetched list on a second screen would be redundant rendering of the
  same state, not additional truthfulness. The rest of the file was
  reviewed line-by-line against handoff §8.11 and was already honest going
  into this slice (every metric without a real backend explicitly says
  "not connected"/"—", the "SIMULATED SANDBOX" pill is accurate — it
  labels the whole paper account, not market data) — no other changes were
  needed there.
- **`index.html`**: audit-only, no changes needed. Re-verified live rather
  than trusting the file's existing state: pulled all three pinned CDN
  URLs (`react@18.3.1`, `react-dom@18.3.1`,
  `@babel/standalone@7.29.0`) and computed their real SHA-384 digests —
  all three matched the `integrity` attributes already in the file
  exactly. Versions are pinned (no floating `@latest`), `crossorigin` is
  set, and no secrets/keys appear anywhere in the file. The CSP deviation
  (`unsafe-eval` needed for Babel-standalone until the Phase 6 esbuild
  migration) remains the one documented, intentional gap — not silently
  ignored.

Verified live end-to-end (Playwright, fresh CLI-bootstrapped
`m7dash@example.com` user, CDP cache clear + localStorage clear first):
signed in, opened Fund Dashboard, confirmed the new KPI tile renders
`$0.00 / $10.00` with `Anthropic monthly hard cap` — real state from the
real ledger, not a placeholder. Zero new console errors (the one 401 seen
is the expected first-load `restoreSession()` refresh attempt with no
prior session, the same pattern verified in every earlier M7 slice).

Cleanup: `m7dash@example.com` had zero `config_revisions` references (this
user never touched org config), so it was fully deleted along with its
`refresh_tokens`/`user_preferences` rows — unlike `m7settings@example.com`
from part 4, which stays as a permanent fixture for the reason logged
there. `.playwright-mcp/` artifacts and a scratch `/tmp/cookies.txt` (used
only for the one-off curl verification of `/api/budget/status`'s response
shape, never containing anything beyond a local dev session cookie) were
removed.

**M7 is now complete** — every file in the original M7 list
(`app.jsx`, `config.jsx`, `screens_auth.jsx`, `data.jsx`, `quant.jsx`,
`screens_settings.jsx`, `screens_dashboard.jsx`, `index.html`) has been
verified live against the running stack with zero fabricated data paths
remaining in any of them. Next per the plan: **M6 — Anti-fabrication
static test gate** (deferred here so it locks in the cleanup M7 just
finished, rather than being written against a tree that still had
crypto/VIX/fake-data residue), then **M8 — end-to-end Phase 0
exit-criterion verification**, then **M9 — Phase 0 summary**.

### 2026-08-24 — M6 grounding: real PRD §29.7/handoff §18 violations found and fixed, one legitimate exemption identified

Before writing the scanner itself, re-read PRD §29.7 and handoff §18
verbatim (rather than working from an earlier paraphrase) and swept
`frontend/js/*.jsx` for each named category. Findings:

- **`frontend/js/portfolio.jsx` line 126** (was 127 before this slice's
  cleanup): the sole production `Math.random()` call in the frontend tree.
  It drives a `setInterval`-based "live engine" that randomly walks
  simulated option-underlying spot prices every 1.5s and reprices all open
  paper positions via the file's real Black-Scholes pricer, feeding real
  displayed dollar figures (`netLiq()`, `openPnL()`) into the Fund
  Dashboard's "Portfolio Equity" hero panel and KPI strip. Verified the
  loop is guarded by `if (!state.positions.length) return;` — with the
  sandbox's correctly-empty starting position list (`seedPositions()`
  returns `[]`, per NFR-0001 — no pre-filled demo trades), the random walk
  never actually fires until a user opens a real paper position from the
  Options Desk. **Decision**: this is a genuine §29.7/handoff-§18 hit
  (`Math.random()` changing displayed "prices... finance state"), not a
  false positive, but full remediation means wiring the options-pricing
  engine to real market spot quotes — that's Phase 4 (options desk)
  territory per this plan's own phase-discipline notes, not Phase 0.
  Rather than either (a) silently exempting the whole file from the
  scanner (would defeat the gate's purpose) or (b) scope-creeping into a
  Phase 4 rewrite now, the scanner spec (`APEXTR-INFRA-003`) bakes in a
  narrow, line-and-content-pinned allowlist: exactly
  `(portfolio.jsx, line 126, "Math.random()")` with a recorded reason and
  a `Phase 4` pointer. It is deliberately **not** a whole-file or
  whole-function exemption — the spec's own test suite includes a
  baseline-integrity case that adds a *second* `Math.random()` call
  elsewhere in a copy of the same file and asserts the scanner still
  fails, so the allowlist can't silently swallow a future addition.
  `buildChain()`'s seeded-PRNG (`rng(hashBase(...))`) fabrication of
  option OI/IV/spreads is explicitly **out of scope** for this gate too,
  for the same phase-discipline reason — it isn't `Math.random()`, and
  generalizing the rule to catch all synthetic finance data would make
  this Phase-0 gate unsatisfiable without doing Phase 4 work.
- **`frontend/js/screens_agent.jsx`** (not in M7's file list, found via
  this sweep): a "Clone" and a "Shadow" button on the per-agent hero with
  no `onClick` at all — dead, fabricated-capability controls, directly
  matching handoff §18's named example ("No agent Rename/Clone" — Rename
  is genuinely wired here via a real `onRename` callback, only Clone was
  dead). **Fixed**: both buttons removed; "Send to CIO" (which is really
  wired) is the only button remaining in that row.
- **Dead `class === "crypto"` branches**: `portfolio.jsx` (`baseIV()` and
  the reprice-interval volatility calc) and `screens_neural.jsx` (a node-
  detail subtitle ternary) all still branched on a symbol class that no
  longer exists anywhere in `CLASS_META` (`{ eq, etf }` only) since M7
  part 3 removed crypto/VIX/forex from the universe. Not themselves a
  display-side fabrication (unreachable code can't mislead a user), but
  dead branches referencing a banned asset class are exactly the kind of
  residue this milestone exists to clean up. **Fixed**: all three
  simplified to drop the unreachable crypto case.
- **`frontend/js/screens_research.jsx` line 85**: an "Export" button whose
  only behavior is `toast("Nothing to export yet")`. Handoff §18 lists
  "toast-only prototype controls removed" as a violation category, but
  this one differs from a fabrication case in the relevant way: clicking
  it produces a defined, honest effect (an explicit "not available yet"
  disclosure), which is exactly the pattern the PRD wants for anything not
  yet wired — the alternative (silently removing the button) reveals less
  information to the user, not more. **Decision**: left as-is; recorded
  here rather than left ambiguous, per the standing instruction to note
  design decisions as they're made.

**Also this session (not part of M6, raised by the user directly)**: while
answering a question about why Settings' "Intelligence Agents" CIO-blend-
weight panel and the Topbar/Dashboard "Consensus"/"System Confidence"
figure only ever show News/Tech/Flow/Macro, traced the cause to
`app.jsx` line 254 — the top-level `agents` state is initialized from
`AGENTS` (the "core 4", weights summing to exactly 100%) and never
includes `EXTRA_ANALYSTS` (Fundamental, Sentiment, Technical Scanner — 3
more specialists that genuinely exist in `data.jsx` and do render
correctly everywhere else: the Analyst Division's own screen, Command
Center, and the auth screen's agent count all correctly use the full
`ANALYST_AGENTS`/`ALL_AGENTS` rosters). Checked the other three divisions
for the same class of bug: Risk (`screens_risk.jsx`) uses `RISK_AGENTS`
directly, Research and Trading (`screens_research.jsx`,
`screens_trading.jsx`) reference their agent constants directly rather
than the trimmed `agents` prop — none of them share this gap. **User
decision**: leave as a documented Phase 1 item rather than fix now (real
agent-output wiring, which is what would make the blend weights
meaningful, doesn't happen until Phase 1 anyway) — no code changed for
this finding.

### 2026-08-24 — M6 complete: scanner implemented, security-reviewed, all four findings fixed

Drove the scanner through the harness's governed `new-feature` workflow
(run 61) end to end: `assess_risk` classified the change "high" — purely
a false-positive keyword match on the literal word "crypto" in the
request description (this scanner checks for banned crypto/VIX/forex
*ticker strings*, there's no actual cryptography involved), but the
classifier is deterministic and rule-based, so the resulting
`review:security` gate was honored rather than argued with by rewording
the request to dodge the keyword.

**RED → GREEN, host-observed**: wrote `backend/tests/test_static_anti_fabrication.py`
first (3 tests: a synthetic fixture catching all four violation
categories, a clean-tree check against the real `frontend/js/` tree, and
a baseline-integrity check proving the `Math.random()` allowlist is
line-pinned — not a whole-file exemption — by adding a second
`Math.random()` call to a copy of `portfolio.jsx` and confirming the
scanner still flags it). Ran bare `pytest` (no pipe — a piped/grep'd
`pytest` call earlier in this same slice silently overwrote a genuine RED
with a false GREEN by having the gate record `grep`'s exit code instead
of pytest's, the exact "gate matches command by prefix" failure mode
flagged in standing project notes; caught it immediately from
`workflow_status` refusing to advance, and re-ran clean) — observed real
`ModuleNotFoundError` (exit 2) before `backend/app/quality/anti_fabrication.py`
existed, then real `199 passed` after implementing it.

**`security-reviewer` findings, all fixed** (each via its own fresh RED →
GREEN cycle, since editing an already-gated implementation file requires
a new host-observed failing run first):
- **CRITICAL** — a leaked Anthropic key matched by the scanner's own
  `anthropic_key_leak` rule was stored verbatim in the returned
  `Violation.text`, so a tool built to catch a leaked secret would itself
  re-emit that secret into test output/CI logs. Fixed: matched leak text
  is now redacted (`sk-ant-***REDACTED***` / `***REDACTED***`) before
  being returned. New regression test:
  `test_anthropic_key_leak_is_redacted_not_echoed_back`.
- **HIGH** (reviewer's severity; assessed as real but overstated —
  see below) — the Anthropic-key regex's `[^"']+` quantifier was
  unbounded. Bounded it to `{0,1024}` as cheap defensive hardening.
  Note for the record: this is *not* actually a ReDoS (no exponential
  blowup — a negated character class followed by a required closing
  quote backtracks at most once per position, i.e. linearly, and the
  input here is never attacker-controlled, only local repo source read
  in CI/dev), but the bound costs nothing and was applied anyway.
- **HIGH** — `scan_frontend` didn't handle a file becoming unreadable
  mid-scan (permissions, encoding); it would have silently produced a
  shorter-than-real violation list instead of surfacing that some files
  weren't actually checked — exactly the kind of silent under-reporting
  NFR-0001 exists to catch. Fixed: file reads are now wrapped, and any
  unreadable file raises `RuntimeError` naming every failed path rather
  than being skipped quietly.
- **MEDIUM** — `scan_frontend(root)` didn't validate `root` was a
  directory. Fixed: raises `ValueError` up front. New regression test:
  `test_scan_frontend_rejects_a_non_directory_root`.

**Also found along the way**: the Docker Compose stack was fully down
(zero containers) when the fix cycle's first `pytest` run showed dozens
of `ConnectionRefusedError`/`asyncpg` errors on the *existing* test
suite — unrelated to this change (it went down sometime between the
session's first `pytest` run, which showed 197/197 passing, and this
point). Brought it back up (`docker compose ... up -d`, all five
containers healthy) rather than working around the gap; re-ran and
confirmed the full suite (199 tests, including the two new regression
tests) passes clean against the live stack.

Final state: `backend/app/quality/anti_fabrication.py`,
`backend/app/quality/__init__.py`, `backend/tests/test_static_anti_fabrication.py`
— traced to spec `APEXTR-INFRA-003` via `trace_artifact`. The workflow's
closing decision (`workflow:new-feature:finalize`, decision id **1116**)
was recorded as **`pending_approval`**, not self-approved, per this
project's standing policy that critical/high-risk decisions get real
human sign-off — run `harness approve 1116` to approve it.

**M6 is now functionally complete** (scanner passes clean on the real
tree, all reviewer findings fixed, full suite green) — the only open
item is decision 1116's human approval. Next per the plan: **M8 —
end-to-end Phase 0 exit-criterion verification**, then **M9 — Phase 0
summary**.

### 2026-08-24 — M8: end-to-end Phase 0 exit-criterion verification

Bootstrapped a fresh dedicated user (`m8verify@example.com`, via the CLI
`--email` bootstrap command — `docker exec -i` with the password piped
twice over stdin, since `getpass` needs a real TTY that a non-interactive
`docker exec` doesn't have) and drove the actual PRD §31 Phase 0 exit
criterion end to end through Caddy on `localhost:8080` (not `:80` —
double-checked the real port mapping rather than assuming, since the
Caddyfile listens on container port 80 but compose republishes it on
`8080:80`), with the standard CDP-cache-clear + `localStorage.clear()`
pass before login.

**Findings, all pass**:
- **Sign-in**: real login against the M2 backend, lands on Command
  Center. All **23** agents render via `ALL_AGENTS` with honest
  `NOT CONNECTED` states (`0/23 ONLINE`) — no fabricated confidence or
  health anywhere.
- **Real market data / provider health**: `.env` confirmed empty for
  every provider key (`ALPACA_*`, `FRED_API_KEY`, `ALPHA_VANTAGE_API_KEY`,
  `ANTHROPIC_API_KEY`, `RESEND_API_KEY` — all 0 chars), consistent with
  the session's locked "scaffold now, keys later" decision. Settings →
  Market Data pulls real `GET /api/providers/health`: the 5 implemented
  providers (Alpaca Market Data, Alpaca Trading, FRED, SEC EDGAR, Alpha
  Vantage) correctly show `UNAVAILABLE`, and the 3 not-yet-implemented
  ones (News, Options Chain, Anthropic Directors/CIO) correctly show
  `NOT IMPLEMENTED` rather than a faked healthy state. This is the
  deviation from the exit criterion's literal "sees real stock/ETF data"
  wording that M4's log entry already flagged in advance — confirmed
  here rather than discovered for the first time.
- **Crypto/VIX rejection**: the client-side ⌘K palette correctly returns
  "No matches" for "BTC" (nothing crypto in the static `UNIVERSE`). The
  real server-side enforcement point (FR-1301, `backend/app/market/eligibility.py`)
  was checked directly: `evaluate_eligibility` **fails closed** — with no
  live Alpaca key, `asset_class`/`tradable` come back `None` for *every*
  symbol (including real ones like AAPL), so the crypto/VIX-specific
  denylist branch can't be distinguished live from the general
  provider-unavailable path in this environment. Verified via curl
  (Bearer token from `/api/auth/login`, not a cookie — this API is
  header-auth, matching the pattern already established for the M7
  budget-status check) that AAPL, BTCUSD, and VIX all return the same
  honest `{"eligible": false, "reason": "asset lookup provider
  unavailable"}` right now — which is the *correct* NFR-0001 fail-closed
  behavior, not a bug. The denylist logic itself (VIX/VIXY/UVXY/^VIX/vix
  case-insensitive, crypto/forex/index asset classes, all rejected even
  when marked tradable) is proven by the real, already-passing
  `backend/tests/test_asset_eligibility.py` (13 tests, mocking the
  provider as available so the eligibility rules — not just the
  fail-closed guard — actually get exercised).
- **Session persistence**: full page reload (not SPA navigation) kept
  the user signed in with zero re-login prompt — confirms the real
  httpOnly-cookie refresh-token flow from M2/M7 part 1, not
  `localStorage`-based auth.
- **Preference persistence**: changed System accent from Cyan to Violet
  in Settings → Appearance, reloaded, and confirmed via DOM inspection
  (comparing each swatch's `border` style — the selected one is
  `2px solid var(--tx-0)`, the rest `2px solid transparent`) that Violet
  was still selected after reload — a real round-trip through
  `GET/PUT /api/me/preferences`, not client-only state.
- **Budget**: Fund Dashboard's LLM Spend tile (added M7 part 5) reads
  `$0.00 / $10.00` — real ledger state from M5, not a placeholder.

**Also found and fixed along the way**: the Docker Compose stack was
still down from the M6 fix cycle (see that section above) — brought back
up before this milestone's walkthrough could even start.

**Cleanup**: `m8verify@example.com` had zero `config_revisions` rows (no
org-config writes during this walkthrough — the risk-policy sliders
weren't touched this time), so it was fully deleted along with its
`refresh_tokens`/`user_preferences` rows. `.playwright-mcp/` artifacts and
the scratch cookie file were removed.

**M8 is complete.** The one confirmed, pre-flagged deviation from the
exit criterion's literal text (real live provider data, blocked purely
by this environment having no API keys yet) is unchanged from M4's
original note — everything else in the Phase 0 exit criterion holds
against the real running stack. Next: **M9 — Phase 0 summary**.

### 2026-08-24 — M9: Phase 0 summary

Phase 0 (PRD §31) is complete: M0 through M8 all done, verified against
the real running stack rather than "code compiles." Full written summary
delivered to the user in chat per the standing instruction. Key points
for the record:

**Shipped**: repo scaffold + harness gate config (M0); Docker Compose
infra — Caddy, FastAPI, Postgres/Timescale+pgvector, Redis, Ollama — with
a real `/healthz` through Caddy (M1); auth — argon2 hashing, JWT access +
rotating HttpOnly refresh cookie, double-submit CSRF, CLI-only user
bootstrap (no public signup), optional TOTP, Resend password reset with
an honest degraded path (M2); org-config/user-preferences split with a
`config_revisions` audit trail (M3); real Alpaca/FRED/SEC EDGAR/Alpha
Vantage adapters, `provider_health` with 3-consecutive-success recovery,
fail-closed asset eligibility per FR-1301 (M4/M4c); the LLM cost ledger
and $10 hard cap, configurable pricing (M5); the Phase-0-scoped frontend
truthfulness pass across 8 files — crypto/VIX/demo/guest/SOC2 residue
removed, real backend wiring throughout (M7); the anti-fabrication static
scanner, security-reviewed and hardened, plus incidental dead-code
cleanup it surfaced (M6); and a full live end-to-end verification pass
against the exit criterion (M8).

**Deviations from spec, each decided and logged in place rather than
discovered here for the first time**: no strict CSP (`unsafe-eval`
required for Babel-standalone until the Phase 6 esbuild migration); no
`worker` container yet (nothing has real work until Phase 1's scheduler
exists, so an empty container was skipped rather than shipped
half-finished); News/Options Chain/Anthropic Directors show
`NOT IMPLEMENTED` on the health screen rather than a faked healthy state;
the exit criterion's literal "sees real stock/ETF data" can only be
demonstrated as the honest `UNAVAILABLE` path in this environment (no
live provider keys configured — the adapters are real and need no code
change once keys are added); deep indicator/options-chain correctness
work stayed out of scope for Phase 0 (Phase 4/6 territory per §31); and
`portfolio.jsx`'s one `Math.random()` (paper-trading spot-price
simulation) is a documented, line-pinned exception in the M6 scanner
rather than a Phase 0 fix, since a real fix means wiring live spot quotes
into options pricing — Phase 4 work.

**Still open going into Phase 1**: live provider API keys (a config-only
change whenever the user is ready — Anthropic's Sonnet 5 intro pricing
used in the M5 price table expires 2026-08-31, a date worth acting before
if Anthropic calls are wanted early in Phase 1); harness decision **1116**
awaiting `harness approve 1116`; the Settings/Command-Center analyst
blend-weight gap (4 of 7 analysts wired into the CIO blend/consensus
calc) explicitly deferred to Phase 1 by the user; and **all of this
Phase 0 work is currently uncommitted** (`git log` shows the last commit
as M4c — M5, M7, M6, and M8's file changes all sit as uncommitted
working-tree modifications/untracked files). Per this project's standing
git-commit policy, nothing gets committed without an explicit ask — that
decision is the user's to make going into Phase 1.

Final verification snapshot: **199/199 backend tests passing** against
the live Docker Compose stack; M8's live Playwright + curl walkthrough
passed every checked exit-criterion item.
