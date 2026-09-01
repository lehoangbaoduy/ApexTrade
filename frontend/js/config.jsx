/* ============================================================
   ApexTrade — configuration store + pipeline engine
   ------------------------------------------------------------
   Two backend-wired stores live here:

   - ApexConfig.getOrgPolicy() / updateOrgPolicy(patch) — the real
     organization-shared policy document (risk/scheduler/budget
     limits, paper-trading/risk-approval locks), backed by the real
     GET/PUT /api/config (see backend/app/config_/schemas.py — field
     names below are a direct camelCase mirror of that schema, so
     the translation is mechanical, not another source of drift).
     paperTradingOnly/riskApprovalRequired are server-locked: the
     update schema has no fields for them, so there is nothing here
     that can flip them either.

   - ApexUserPrefs — per-user preferences (focus symbol, theme),
     backed by the real GET/PUT /api/me/preferences. Every user gets
     their own, unlike org policy above.

   Everything else on ApexConfig.get() (fund profile, notifications,
   appearance, market-data feed toggles, security, agent tuning) has
   no backend counterpart yet in Phase 0 — it stays local-only,
   persisted to localStorage so it survives reload, exactly as
   before. Nothing here should be read as real server state.

   ---- PIPELINE EXECUTION ----
   ApexPipeline talks to the real backend (Phase 1 M3/M7/M8, Engineering
   Handoff §6.5): POST /api/pipeline/runs creates or joins a run,
   GET /api/pipeline/runs/{id} is polled until the run reaches a terminal
   status. There is no live WebSocket push this phase — the /ws/pipeline
   route exists (§7.2) but the run driver executes in a separate `worker`
   container/process (deploy/docker-compose.yml) with no cross-process
   event bus (no Redis pub/sub is instantiated anywhere in this codebase),
   so a WS connection held by the API process would have nothing to push
   and would only look connected. Per §7.2's own reconnect semantics ("GET
   .../runs/{run_id} remains authoritative"), REST polling is the honest
   mechanism here, not a supplemented WS stream — opening a socket that
   never emits would be the same class of fabrication as gating on the
   never-probed ProviderHealth table (see ondemand_gate.py's docstring).
   ============================================================ */

const CONFIG_KEY = "apex_config_v1";

const DEFAULT_AGENT_CONFIG = {
  status: "Active",          // Active | Shadow | Paused
  risk: "Moderate",          // Conservative | Moderate | Aggressive
  speed: "Medium",           // Slow | Medium | Fast
  contribution: null,        // % weight into the CIO blend (null = use the agent's own default)
  sensitivity: 70,           // signal sensitivity 0-100
  toggles: [],               // enabled modules / sources (labels)
  sliders: {},               // per-agent numeric params
  segs: {},                  // per-agent enum params
  log: [],                   // operator command history
};

const DEFAULT_CONFIG = {
  version: 1,
  fund: { name: "Apex Capital — Fund I", currency: "USD", buyingPower: null, tradingHours: "09:30-16:00 EST" },
  risk: { maxPos: 2.5, maxGamma: 0.15, dailyStop: 3.0, maxNames: 8, autoHedge: true, flatCPI: true },
  notify: { inApp: true, email: false, rules: {} },
  appearance: { accent: "#2fe6e6", density: "Comfortable", motion: true, glow: true },
  data: { feeds: { sim: true }, keys: {} },
  security: { sessionTimeout: "30m" },
  agents: {},                // agentId -> DEFAULT_AGENT_CONFIG shape
};

// Mirrors backend/app/config_/schemas.py's DEFAULT_RISK_POLICY /
// DEFAULT_SCHEDULER_POLICY / DEFAULT_BUDGET_POLICY (camelCased) so the
// local value before ApexConfig.loadOrgPolicy() resolves matches the
// server's own default rather than being an arbitrary placeholder.
const DEFAULT_ORG_POLICY = {
  riskPolicy: {
    maxPositionPctNav: 0.10,
    maxLossPctNavPerTrade: 0.01,
    maxSectorPctNav: 0.25,
    maxSimultaneousNames: 12,
    dailyLossHaltPctNav: 0.02,
    varCeilingPctNav: 0.025,
    disFloor: 45,
    grossDeltaExposureCeilingPctNav: 1.0,
    gammaStressCeilingPctNav: 0.005,
  },
  schedulerPolicy: {
    lightweightMonitorIntervalMinutes: 5,
    fullCommitteeEligibilityIntervalMinutes: 30,
  },
  budgetPolicy: { anthropicMonthlyBudgetUsdCap: 10.00 },
  paperTradingOnly: true,
  riskApprovalRequired: true,
  revision: 0,
};

const DEFAULT_USER_PREFS = { focusSymbol: null, theme: "dark" };

function snakeToCamel(s) { return s.replace(/_([a-z0-9])/g, (_, c) => c.toUpperCase()); }
function camelToSnake(s) { return s.replace(/[A-Z]/g, c => "_" + c.toLowerCase()); }
function mapObjKeys(obj, fn) { return Object.fromEntries(Object.entries(obj || {}).map(([k, v]) => [fn(k), v])); }

function orgConfigResponseToLocal(resp) {
  return {
    riskPolicy: mapObjKeys(resp.risk_policy, snakeToCamel),
    schedulerPolicy: mapObjKeys(resp.scheduler_policy, snakeToCamel),
    budgetPolicy: mapObjKeys(resp.budget_policy, snakeToCamel),
    paperTradingOnly: resp.paper_trading_only,
    riskApprovalRequired: resp.risk_approval_required,
    revision: resp.revision,
  };
}

// patch: partial { riskPolicy?, schedulerPolicy?, budgetPolicy? }, camelCase
// keys unprefixed within each group — matches OrganizationConfigUpdate's
// flat field names, which prefix scheduler fields with "scheduler_" but not
// risk/budget fields (see backend/app/config_/schemas.py).
function orgPolicyPatchToUpdate(patch) {
  return {
    ...mapObjKeys(patch.riskPolicy, camelToSnake),
    ...mapObjKeys(patch.schedulerPolicy, k => "scheduler_" + camelToSnake(k)),
    ...mapObjKeys(patch.budgetPolicy, camelToSnake),
  };
}

function deepMerge(base, patch) {
  if (patch === null || typeof patch !== "object" || Array.isArray(patch)) return patch;
  const out = { ...base };
  Object.keys(patch).forEach(k => {
    const bv = base ? base[k] : undefined;
    out[k] = (bv && typeof bv === "object" && !Array.isArray(bv)) ? deepMerge(bv, patch[k]) : patch[k];
  });
  return out;
}

const ApexConfig = (() => {
  let config = (() => {
    try {
      const raw = localStorage.getItem(CONFIG_KEY);
      return raw ? deepMerge(DEFAULT_CONFIG, JSON.parse(raw)) : { ...DEFAULT_CONFIG };
    } catch { return { ...DEFAULT_CONFIG }; }
  })();
  let orgPolicy = { ...DEFAULT_ORG_POLICY };
  const subs = new Set();

  const persist = () => {
    try { localStorage.setItem(CONFIG_KEY, JSON.stringify(config)); } catch {}
  };
  const emit = () => { persist(); subs.forEach(f => { try { f(config); } catch {} }); };

  const api = {
    get: () => config,

    /** The real, server-locked org policy document — see the file header. */
    getOrgPolicy: () => orgPolicy,

    /** Pull the real org policy from the backend. Called once on boot. */
    loadOrgPolicy: async () => {
      try {
        const res = await apiRequest("/api/config");
        if (res.ok) { orgPolicy = orgConfigResponseToLocal(await res.json()); emit(); }
      } catch (e) { console.warn("org config load failed", e); }
      return orgPolicy;
    },

    /** Push a partial { riskPolicy?, schedulerPolicy?, budgetPolicy? } patch. */
    updateOrgPolicy: async (patch) => {
      try {
        const res = await apiRequest("/api/config", {
          method: "PUT",
          body: JSON.stringify(orgPolicyPatchToUpdate(patch)),
        });
        if (res.ok) { orgPolicy = orgConfigResponseToLocal(await res.json()); emit(); return { ok: true, orgPolicy }; }
        let detail = "Could not save org policy.";
        try { const body = await res.json(); if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail); } catch {}
        return { ok: false, error: detail };
      } catch (e) { return { ok: false, error: String(e?.message || e) }; }
    },
    subscribe: (fn) => { subs.add(fn); return () => subs.delete(fn); },

    /** Merge a partial config document. `update({risk:{maxPos:3}})` */
    update: (patch) => { config = deepMerge(config, patch); emit(); return config; },

    /** Replace the whole document (e.g. after backend.load()). */
    replace: (next) => { config = deepMerge(DEFAULT_CONFIG, next || {}); emit(); return config; },

    /** Per-agent config, always a complete object. */
    agent: (id) => deepMerge(DEFAULT_AGENT_CONFIG, config.agents[id] || {}),
    setAgent: (id, patch) => {
      config = { ...config, agents: { ...config.agents, [id]: deepMerge(api.agent(id), patch) } };
      emit();
      return api.agent(id);
    },
    /** Every agent's effective config — what a backend would POST. */
    allAgents: () => {
      const ids = (typeof ALL_AGENTS !== "undefined" ? ALL_AGENTS : []).map(a => a.id);
      return Object.fromEntries(ids.map(id => [id, api.agent(id)]));
    },

    reset: () => { config = { ...DEFAULT_CONFIG, agents: {} }; emit(); },

    /** Documentation of the config document, for backend implementers. */
    schema: () => DEFAULT_CONFIG,

    /** Full payload a backend would receive. */
    export: () => ({ ...api.get(), agents: api.allAgents() }),

    /** Boot: pull the real org policy from the backend. */
    init: async () => { await api.loadOrgPolicy(); return config; },
  };
  return api;
})();

/* ---- React hook: re-renders on any config change ---- */
function useApexConfig() {
  const [, force] = React.useState(0);
  React.useEffect(() => ApexConfig.subscribe(() => force(n => n + 1)), []);
  return ApexConfig;
}

/* ============================================================
   ApexUserPrefs — per-user preferences (focus symbol, theme).
   Backed by the real GET/PUT /api/me/preferences — unlike
   ApexConfig's org policy, this is genuinely per-user, not shared.
   ============================================================ */
const ApexUserPrefs = (() => {
  let prefs = { ...DEFAULT_USER_PREFS };
  const subs = new Set();
  const emit = () => subs.forEach(f => { try { f(prefs); } catch {} });

  const api = {
    get: () => prefs,
    subscribe: (fn) => { subs.add(fn); return () => subs.delete(fn); },

    /** Boot: pull the real preferences from the backend. */
    init: async () => {
      try {
        const res = await apiRequest("/api/me/preferences");
        if (res.ok) {
          const body = await res.json();
          prefs = { focusSymbol: body.focus_symbol, theme: body.theme };
          emit();
        }
      } catch (e) { console.warn("user prefs load failed", e); }
      return prefs;
    },

    setFocusSymbol: async (sym) => {
      const next = sym || null;
      prefs = { ...prefs, focusSymbol: next }; // optimistic — the picker should feel instant
      emit();
      try {
        const res = await apiRequest("/api/me/preferences", {
          method: "PUT",
          body: JSON.stringify({ focus_symbol: next }),
        });
        if (res.ok) {
          const body = await res.json();
          prefs = { focusSymbol: body.focus_symbol, theme: body.theme };
          emit();
        }
      } catch (e) { console.warn("user prefs save failed", e); }
    },
  };
  return api;
})();

function useApexUserPrefs() {
  const [, force] = React.useState(0);
  React.useEffect(() => ApexUserPrefs.subscribe(() => force(n => n + 1)), []);
  return ApexUserPrefs;
}

/* ============================================================
   useCircuitBreakerStatus — real global Circuit Breaker state,
   GET /api/risk/circuit-breaker (APEXTR-INFRA-043/046). A plain
   per-mount fetch hook (mirrors Dashboard's existing /api/budget/status
   pattern), shared because three real screens (Risk Division, Command
   Center, Fund Dashboard) all need the exact same real status rather
   than three divergent implementations of the same fetch.
   ============================================================ */
function useCircuitBreakerStatus() {
  const [breaker, setBreaker] = React.useState(null); // null = loading/unknown
  const [error, setError] = React.useState("");
  const [refreshToken, setRefreshToken] = React.useState(0);

  React.useEffect(() => {
    let cancelled = false;
    apiRequest("/api/risk/circuit-breaker")
      .then(async res => {
        if (cancelled) return;
        if (res.ok) { setBreaker(await res.json()); setError(""); }
        else setError("Could not load circuit breaker status.");
      })
      .catch(() => { if (!cancelled) setError("Lost connection to the risk service."); });
    return () => { cancelled = true; };
  }, [refreshToken]);

  // Stable identity across renders (React.useCallback, empty deps) — a
  // fresh function on every render here would make any caller's effect
  // that lists it as a dependency re-fire every render, since setState
  // setters/refresh callbacks are expected to be referentially stable.
  const refresh = React.useCallback(() => setRefreshToken(t => t + 1), []);
  return { breaker, error, refresh };
}

/* ============================================================
   ApexAgentHealth — real per-agent status from GET /api/agents/health
   (APEXTR-API-001). Generic across every division: an agent_id with no
   real AgentRun/DirectorSynthesis history yet correctly stays
   NOT_CONNECTED, never a fabricated "Online".
   ============================================================ */
// Maps the backend's ACTIVE/DEGRADED/NOT_CONNECTED enum onto the existing
// "Online"/"Not Connected" display vocabulary every screen's
// `health?.status === "Online"` check already expects (screens_bridge.jsx,
// screens_agent.jsx, screens_risk.jsx, etc.) — "Degraded" is new but falls
// through those same checks as correctly not-Online.
const AGENT_HEALTH_DISPLAY = { ACTIVE: "Online", DEGRADED: "Degraded", NOT_CONNECTED: "Not Connected" };

const ApexAgentHealth = (() => {
  let byAgentId = {};

  const api = {
    get: (id) => byAgentId[id] || null,

    /** Human-readable status for any agent_id/director_id, present or not
     * — an id this session has never fetched (or the backend has never
     * seen a real run for) correctly reads "Not Connected", never
     * fabricated. Safe to call synchronously during render, mirroring
     * ApexConfig.agent(id)'s always-a-complete-object contract. */
    displayStatus: (id) => AGENT_HEALTH_DISPLAY[byAgentId[id]?.status] || "Not Connected",

    /** Boot: pull real status for every currently-known agent. Silent on
     * failure — a health fetch that fails just leaves agents showing their
     * existing "Not Connected" default, not an error banner. */
    init: async () => {
      try {
        const res = await apiRequest("/api/agents/health");
        if (res.ok) { byAgentId = (await res.json()).agents || {}; }
      } catch (e) { console.warn("agent health load failed", e); }
      return byAgentId;
    },
  };
  return api;
})();

// A run is done changing on its own once it reaches one of these — polling
// stops and the state shown is final until the next run() call.
const PIPELINE_TERMINAL_STATUSES = new Set(["COMPLETED", "FAILED", "CANCELED", "NO_TRADE"]);
const PIPELINE_POLL_INTERVAL_MS = 3000;
// Not a secret — just a run UUID, so plain localStorage is fine (unlike the
// access token, which CONST-SEC-004 keeps out of localStorage entirely).
// Lets a reload mid-run re-fetch real state instead of losing all trace of
// an in-flight run (Phase 1 exit criterion, Engineering Handoff §7.2: WS
// reconnect must re-fetch authoritative state, never trust anything cached).
const PIPELINE_RECONNECT_STORAGE_KEY = "apextrade_pipeline_active_run_id";
// ~10 minutes at the interval above — an honest cutoff (surfaces a message
// and stops polling) rather than an indefinite hang if a run is stuck.
const PIPELINE_MAX_POLLS = 200;

/** FLOW_STAGES' human label for a backend stage key (data.jsx), or the key itself if unmapped. */
function pipelineStageLabel(backendKey) {
  const match = (typeof FLOW_STAGES !== "undefined" ? FLOW_STAGES : []).find(s => s.backendKey === backendKey);
  return match ? match.k : backendKey;
}

/* ============================================================
   ApexPipeline — the Analyst → Research → Risk → Trade → CIO run
   Global (not per-screen) so a run started anywhere is visible
   everywhere. See the module docstring above for why this polls
   GET /api/pipeline/runs/{id} rather than opening a WebSocket.
   ============================================================ */
const ApexPipeline = (() => {
  const subs = new Set();
  const INITIAL_STATE = {
    running: false, symbol: null, runId: null, status: null,
    stages: [], recommendation: null, halted: null, error: null, startedAt: null,
    // APEXTR-INFRA-036: every specialist/Director row produced so far for
    // this run — empty until the API actually returns rows, never fabricated.
    agentRuns: [], directorSyntheses: [],
  };
  let state = { ...INITIAL_STATE };
  let pollTimer = null;
  let pollCount = 0;
  // A run UUID from the backend's own JSON response — see the reconnect()
  // guard below for why this matters despite that provenance.
  const RUN_ID_SHAPE = /^[0-9a-f-]{36}$/i;
  // Code review (reconnect fix): reconnect() and run() are both async and
  // can overlap (e.g. reconnect()'s GET is still in flight when the user
  // clicks "Run Committee"). Whichever call is currently "the" one bumps
  // this before awaiting anything; every await-boundary in poll/reconnect/
  // run rechecks its own captured epoch against the live one and bails as a
  // no-op if a newer call has since taken over — otherwise a stale response
  // could win the race and overwrite newer state (and persist a stale run
  // id to localStorage for the next reload to pick up).
  let epoch = 0;

  const emit = () => subs.forEach(f => { try { f(state); } catch {} });
  const setState = p => { state = { ...state, ...p }; emit(); };
  const stopPolling = () => { if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; } };

  const persistActiveRunId = (runId) => {
    try {
      if (runId) localStorage.setItem(PIPELINE_RECONNECT_STORAGE_KEY, runId);
      else localStorage.removeItem(PIPELINE_RECONNECT_STORAGE_KEY);
    } catch {}
  };

  const deriveHalted = (run) => {
    if (run.status !== "FAILED" && run.status !== "CANCELED") return null;
    const failedStage = run.stages.find(s => s.status === "FAILED");
    return {
      at: failedStage ? pipelineStageLabel(failedStage.stage) : run.status,
      reason: (failedStage && failedStage.detail) || (run.status === "CANCELED" ? "Run was canceled." : "Run failed."),
    };
  };

  const applyRun = (run) => {
    const active = !PIPELINE_TERMINAL_STATUSES.has(run.status);
    persistActiveRunId(active ? run.id : null);
    setState({
      running: active,
      runId: run.id, symbol: run.symbol, status: run.status,
      stages: run.stages, recommendation: run.cio_recommendation || null,
      agentRuns: run.agent_runs || [], directorSyntheses: run.director_syntheses || [],
      halted: deriveHalted(run), error: null,
    });
  };

  // Shared by poll/run/reconnect: a JOINED run (PRD §15.4 coalescing) never
  // advances on its own — the run it joined is the one actually doing the
  // work, so follow it. joined_run_id is always populated when status is
  // JOINED per pipeline/service.py's create_or_join_run, but code review
  // flagged that a malformed/corrupted row without one would otherwise fall
  // through to applyRun and poll forever showing a fabricated "still
  // running" — an honest error is correct here instead.
  const followJoinedOrApply = async (run, myEpoch) => {
    // Every caller already checks its epoch right before calling this, but
    // that check happens BEFORE this function's own setState calls below —
    // a concurrent cancel()/clearPersistedRun()/newer run() can still bump
    // epoch in between (e.g. a logout firing while this is on the stack).
    // Re-check here so this function's own state writes can't land stale.
    if (myEpoch !== epoch) return;
    if (run.status === "JOINED") {
      if (!run.joined_run_id) {
        setState({ running: false, error: "Invalid pipeline run state: JOINED run has no target." });
        return;
      }
      await poll(run.joined_run_id, myEpoch);
      return;
    }
    applyRun(run);
    if (!PIPELINE_TERMINAL_STATUSES.has(run.status)) {
      pollTimer = setTimeout(() => poll(run.id, myEpoch), PIPELINE_POLL_INTERVAL_MS);
    }
  };

  const poll = async (runId, myEpoch) => {
    if (myEpoch !== epoch) return; // superseded by a newer run()/reconnect()/cancel() — bail before touching the shared timer
    stopPolling();
    if (++pollCount > PIPELINE_MAX_POLLS) {
      setState({ running: false, error: "Still running after several minutes — check back later or refresh." });
      return;
    }
    let res;
    try {
      res = await apiRequest(`/api/pipeline/runs/${runId}`);
    } catch {
      if (myEpoch !== epoch) return;
      setState({ running: false, error: "Lost connection to the pipeline service." });
      return;
    }
    if (myEpoch !== epoch) return;
    if (!res.ok) {
      setState({ running: false, error: "Lost connection to the pipeline run." });
      return;
    }
    const run = await res.json();
    if (myEpoch !== epoch) return;
    await followJoinedOrApply(run, myEpoch);
  };

  const api = {
    get: () => state,
    subscribe: (fn) => { subs.add(fn); return () => subs.delete(fn); },

    cancel: async () => {
      ++epoch;
      stopPolling();
      const runId = state.runId;
      persistActiveRunId(null);
      setState({ running: false });
      if (runId) { try { await apiRequest(`/api/pipeline/runs/${runId}/cancel`, { method: "POST" }); } catch {} }
    },

    /** Clears the persisted run id (and any stale in-memory pipeline state)
     * without canceling the underlying run — call on logout so the next
     * login on the same browser (a different user, on a shared machine)
     * doesn't reconnect to state that isn't theirs. */
    clearPersistedRun: () => {
      ++epoch; // bump first so any in-flight chain bails at its next epoch check
      stopPolling();
      persistActiveRunId(null);
      setState({ ...INITIAL_STATE }); // ...before this reset can be overwritten by a stale write
    },

    /** Best-effort, silent re-sync of a run that may have been in flight
     * before a page reload. Called once after session restore (see app.jsx)
     * — never surfaces an error banner on failure, since a stale/missing
     * stored run on a page that hasn't made any request yet isn't a real
     * "lost connection," just nothing to reconnect to. */
    reconnect: async () => {
      let storedRunId;
      try { storedRunId = localStorage.getItem(PIPELINE_RECONNECT_STORAGE_KEY); } catch { storedRunId = null; }
      // Security review: don't just note that this value "came from the
      // backend" — verify the shape before trusting it in a request, same
      // discipline as any other value crossing a storage boundary.
      if (!storedRunId || !RUN_ID_SHAPE.test(storedRunId)) { persistActiveRunId(null); return; }

      const myEpoch = ++epoch;
      stopPolling();
      pollCount = 0;
      let res;
      try {
        res = await apiRequest(`/api/pipeline/runs/${storedRunId}`);
      } catch {
        if (myEpoch === epoch) persistActiveRunId(null);
        return;
      }
      if (myEpoch !== epoch) return; // a run()/cancel() took over while this GET was in flight
      if (!res.ok) { persistActiveRunId(null); return; }
      const run = await res.json();
      if (myEpoch !== epoch) return;
      await followJoinedOrApply(run, myEpoch);
    },

    /** Kicks off (or joins, per §15.4) a real Committee run for `symbol`. */
    run: async (symbol) => {
      if (state.running) return state;
      const myEpoch = ++epoch;
      stopPolling();
      pollCount = 0;
      setState({
        running: true, symbol, runId: null, status: "QUEUED", stages: [],
        recommendation: null, agentRuns: [], directorSyntheses: [],
        halted: null, error: null, startedAt: Date.now(),
      });

      let res;
      try {
        res = await apiRequest("/api/pipeline/runs", { method: "POST", body: JSON.stringify({ symbol }) });
      } catch {
        if (myEpoch === epoch) setState({ running: false, error: "Could not reach the pipeline service." });
        return state;
      }
      if (myEpoch !== epoch) return state; // a newer run()/reconnect()/cancel() took over meanwhile
      if (!res.ok) {
        // Gate rejection (429 rate limit, 503 budget/data-freshness — §15.3/§15.5/§15.7)
        // or a real server error: either way, the reason string is real, not fabricated.
        const detail = await _parseErrorDetail(res, `Request rejected (${res.status}).`);
        setState({ running: false, error: detail });
        return state;
      }
      const run = await res.json();
      if (myEpoch !== epoch) return state;
      await followJoinedOrApply(run, myEpoch);
      return state;
    },
  };
  return api;
})();

function useApexPipeline() {
  const [p, setP] = React.useState(ApexPipeline.get());
  React.useEffect(() => ApexPipeline.subscribe(setP), []);
  return p;
}

Object.assign(window, {
  ApexConfig, ApexPipeline, ApexUserPrefs, ApexAgentHealth,
  useApexConfig, useApexPipeline, useApexUserPrefs, useCircuitBreakerStatus,
  DEFAULT_AGENT_CONFIG, DEFAULT_CONFIG, DEFAULT_ORG_POLICY, DEFAULT_USER_PREFS,
});
