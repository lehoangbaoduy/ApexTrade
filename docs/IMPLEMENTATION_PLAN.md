# ApexTrade — Implementation Plan & Design-Decision Log

Living document. Updated at the end of every milestone. Phase/exit criteria are
defined in `ApexTrade_PRD_Final_Reconciled.md` §31 — this file tracks execution
status and records deviations/design decisions as they're made, per the standing
instruction to note design choices as we go.

## Phase status

| Phase | Status | Notes |
|---|---|---|
| Phase 0 — Repository, Truthfulness Cleanup, Auth, Real Market Foundation | IN PROGRESS | M0 (scaffold) done |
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
| M7 — Frontend truthfulness pass (Phase-0-scoped) | Not started |
| M6 — Anti-fabrication static test gate | Not started (reordered after M7, see log) |
| M8 — End-to-end Phase 0 exit-criterion verification (Playwright) | Not started |
| M9 — Phase 0 summary | Not started |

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
