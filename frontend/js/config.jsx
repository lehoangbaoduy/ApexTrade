/* ============================================================
   ApexTrade — configuration store + pipeline engine
   ------------------------------------------------------------
   SINGLE SOURCE OF TRUTH for everything the user can change.
   Every toggle / slider / segmented control in the app writes
   here; nothing is component-local UI state. State persists to
   localStorage so it survives reload.

   ---- WIRING UP A BACKEND ----
   There are exactly two seams to implement. Neither requires
   touching any screen file:

   1) CONFIG PERSISTENCE
        ApexConfig.backend = {
          load:  async ()        => serverConfig,   // called once on boot
          save:  async (config)  => {},             // called (debounced) on every change
        };
      `config` is the full JSON document — see ApexConfig.schema()
      for its shape. Agent tunings live at config.agents[<agentId>].

   2) PIPELINE EXECUTION
        ApexPipeline.backend = {
          runStage: async (stageKey, ctx) => ({ ok, detail, payload }),
        };
      ctx = { symbol, config, agentConfigs, results, stageIndex }.
      Stage keys come from FLOW_STAGES. Returning ok:false halts
      the run (e.g. Risk Approval veto) and the UI reflects it.

   Until those are set, config changes are stored locally and the
   pipeline animates its stages without calling anything.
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
  focusSymbol: null,         // system-wide symbol every division analyses
  fund: { name: "Apex Capital — Fund I", currency: "USD", buyingPower: null, tradingHours: "09:30-16:00 EST" },
  risk: { maxPos: 2.5, maxGamma: 0.15, dailyStop: 3.0, maxNames: 8, autoHedge: true, flatCPI: true },
  notify: { inApp: true, email: false, push: false, rules: {} },
  appearance: { accent: "#2fe6e6", density: "Comfortable", motion: true, glow: true },
  data: { feeds: { sim: true }, keys: {} },
  security: { twoFactor: false, sessionTimeout: "30m" },
  execution: { autoExecute: false, requireRiskApproval: true, paperOnly: true },
  agents: {},                // agentId -> DEFAULT_AGENT_CONFIG shape
};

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
  const subs = new Set();
  let saveTimer = null;

  const persist = () => {
    try { localStorage.setItem(CONFIG_KEY, JSON.stringify(config)); } catch {}
    // debounced push to the (not yet wired) backend
    if (api.backend && typeof api.backend.save === "function") {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(() => { try { api.backend.save(api.get()); } catch (e) { console.warn("config save failed", e); } }, 400);
    }
  };
  const emit = () => { persist(); subs.forEach(f => { try { f(config); } catch {} }); };

  const api = {
    backend: null,

    get: () => config,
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

    setFocusSymbol: (sym) => api.update({ focusSymbol: sym || null }),

    reset: () => { config = { ...DEFAULT_CONFIG, agents: {} }; emit(); },

    /** Documentation of the config document, for backend implementers. */
    schema: () => DEFAULT_CONFIG,

    /** Full payload a backend would receive. */
    export: () => ({ ...api.get(), agents: api.allAgents() }),

    /** Boot: pull server config if a backend is wired up. */
    init: async () => {
      if (api.backend && typeof api.backend.load === "function") {
        try { const remote = await api.backend.load(); if (remote) api.replace(remote); } catch (e) { console.warn("config load failed", e); }
      }
      return config;
    },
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

Object.assign(window, { ApexConfig, ApexPipeline, useApexConfig, useApexPipeline, DEFAULT_AGENT_CONFIG, DEFAULT_CONFIG });
