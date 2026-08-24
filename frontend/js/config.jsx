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
        ApexPipeline.backend = {
          runStage: async (stageKey, ctx) => ({ ok, detail, payload }),
        };
      ctx = { symbol, config, agentConfigs, results, stageIndex }.
      Stage keys come from FLOW_STAGES. Returning ok:false halts
      the run (e.g. Risk Approval veto) and the UI reflects it.
      Until this is set, the pipeline animates its stages without
      calling anything.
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
   ApexPipeline — the Analyst → Research → Risk → Trade → CIO run
   Global (not per-screen) so a run started anywhere is visible
   everywhere. Stages advance through the real backend seam when
   one is wired up; otherwise they advance on a timer.
   ============================================================ */
const ApexPipeline = (() => {
  const subs = new Set();
  let state = { running: false, symbol: null, stage: -1, done: -1, results: [], halted: null, startedAt: null };
  let timers = [];

  const emit = () => subs.forEach(f => { try { f(state); } catch {} });
  const setState = p => { state = { ...state, ...p }; emit(); };
  const clear = () => { timers.forEach(clearTimeout); timers = []; };

  const stages = () => (typeof FLOW_STAGES !== "undefined" ? FLOW_STAGES : []);

  const api = {
    backend: null,

    get: () => state,
    subscribe: (fn) => { subs.add(fn); return () => subs.delete(fn); },

    cancel: () => { clear(); setState({ running: false, stage: -1 }); },

    /** Run the 5-stage decision pipeline for `symbol`. */
    run: async (symbol, opts = {}) => {
      if (state.running) return;
      clear();
      const list = stages();
      setState({ running: true, symbol, stage: 0, done: -1, results: [], halted: null, startedAt: Date.now() });

      const hasBackend = api.backend && typeof api.backend.runStage === "function";

      for (let i = 0; i < list.length; i++) {
        setState({ stage: i });
        let result = { stage: list[i].k, ok: true, detail: null };
        if (hasBackend) {
          try {
            const ctx = { symbol, config: ApexConfig.get(), agentConfigs: ApexConfig.allAgents(), results: state.results, stageIndex: i };
            const r = await api.backend.runStage(list[i].k, ctx);
            result = { stage: list[i].k, ok: r?.ok !== false, detail: r?.detail ?? null, payload: r?.payload };
          } catch (e) {
            result = { stage: list[i].k, ok: false, detail: String(e?.message || e) };
          }
        } else {
          await new Promise(res => { timers.push(setTimeout(res, opts.stageMs || 700)); });
          result.detail = "No backend connected — stage not executed.";
        }
        setState({ results: [...state.results, result], done: i });
        if (!result.ok) {
          setState({ running: false, stage: -1, halted: { at: list[i].k, reason: result.detail } });
          return state;
        }
      }
      setState({ running: false, stage: -1 });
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
  ApexConfig, ApexPipeline, ApexUserPrefs,
  useApexConfig, useApexPipeline, useApexUserPrefs,
  DEFAULT_AGENT_CONFIG, DEFAULT_CONFIG, DEFAULT_ORG_POLICY, DEFAULT_USER_PREFS,
});
