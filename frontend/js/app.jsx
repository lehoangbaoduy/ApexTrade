/* ============================================================
   ApexTrade — app shell + router + system-wide settings
   ============================================================ */

const NAV = [
  { g: "Operations", items: [
    { id: "command",   name: "Command Center", ico: "command" },
    { id: "dashboard", name: "Fund Dashboard", ico: "dashboard" },
    { id: "copilot",   name: "AI Copilot",     ico: "copilot" },
  ]},
  { g: "Analyst Division", items: [
    { id: "analyst", name: "Analyst Division", ico: "agents" },
  ]},
  { g: "Research Division", items: [
    { id: "research", name: "Research Division", ico: "war" },
  ]},
  { g: "Risk Division", items: [
    { id: "risk", name: "Risk Division", ico: "risk" },
  ]},
  { g: "Trading Division", items: [
    { id: "workspace", name: "Trading Workspace",  ico: "market" },
    { id: "trading",   name: "Trading Division",   ico: "flow" },
    { id: "options",   name: "Options Desk",        ico: "flow" },
  ]},
  { g: "Intelligence", items: [
    { id: "neural", name: "Neural Market Map", ico: "layers" },
    { id: "war",    name: "War Room",           ico: "war" },
  ]},
  { g: "System", items: [
    { id: "alerts",   name: "Alert Center", ico: "alert" },
    { id: "settings", name: "Settings",     ico: "settings" },
  ]},
];

function hexToRgba(hex, a) {
  const h = (hex || "#2fe6e6").replace("#", "");
  const n = h.length === 3 ? h.split("").map(c => c + c).join("") : h;
  const r = parseInt(n.slice(0, 2), 16), g = parseInt(n.slice(2, 4), 16), b = parseInt(n.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}

function Sidebar({ route, setRoute, agents, openAgent, onAgent, user, fundName }) {
  const localPart = (user?.email || "").split("@")[0];
  const displayName = localPart || user?.email || "Signed in";
  const initials = displayName.slice(0, 2).toUpperCase();
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">
          <svg viewBox="0 0 32 32" width="30" height="30">
            <defs><radialGradient id="bm"><stop offset="0" stopColor="var(--cyan)" /><stop offset="1" stopColor="#0a6f72" /></radialGradient></defs>
            <path d="M16 2 L28 9 V23 L16 30 L4 23 V9 Z" fill="none" stroke="url(#bm)" strokeWidth="1.4" />
            <path d="M16 9 L22 12.5 V19 L16 22.5 L10 19 V12.5 Z" fill="var(--cyan)" opacity="0.12" stroke="var(--cyan)" strokeWidth="1" />
            <circle cx="16" cy="16" r="2.4" fill="var(--cyan)" style={{ filter: "drop-shadow(0 0 4px var(--cyan))" }} />
          </svg>
        </div>
        <div style={{ minWidth: 0 }}>
          <div className="brand-name">Apex<b>Trade</b></div>
          <div className="brand-sub" style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }} title={fundName}>{fundName || "AI Fund OS · v2.4"}</div>
        </div>
      </div>
      <nav className="nav">
        {NAV.map(grp => (
          <div key={grp.g}>
            <div className="nav-group-label">{grp.g}</div>
            {grp.items.map(it => (
              <div key={it.id} className={"nav-item" + (route === it.id ? " active" : "")} onClick={() => setRoute(it.id)}>
                <Icon name={it.ico} className="ico" size={16} />
                <span>{it.name}</span>
                {it.badge && <span className={"badge " + (it.badgeCls || "")}>{it.badge}</span>}
              </div>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-foot">
        <div className="row gap10">
          <div className="avatar">{initials}</div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: 12, fontWeight: 500, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }} title={user?.email}>{displayName}</div>
          </div>
          <button className="iconbtn" style={{ marginLeft: "auto" }} title="Settings" onClick={() => setRoute("settings")}><Icon name="settings" size={15} /></button>
        </div>
      </div>
    </aside>
  );
}

function Tape() {
  return (
    <div className="tape">
      <span className="tape-badge mono">NOT CONNECTED</span>
      <div className="tape-lane">
        <span className="faint" style={{ fontSize: 11, paddingLeft: 4 }}>Live equity tape is not wired up yet — real-time streaming quotes arrive in a later phase.</span>
      </div>
    </div>
  );
}

function Topbar({ clock, consensus, nav, onOpen, setRoute, focusSymbol, setFocusSymbol }) {
  return (
    <header className="topbar">
      <div className="row gap8" style={{ minWidth: 150 }}>
        <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: "var(--tx-0)" }}>{nav}</span>
      </div>
      <label className="tb-search" onClick={onOpen} style={{ cursor: "pointer", maxWidth: 300 }}>
        <Icon name="search" size={14} />
        <input placeholder="Jump to a page, symbol or agent…" readOnly style={{ cursor: "pointer" }} onFocus={onOpen} />
        <span className="kbd">⌘K</span>
      </label>
      <div className="row gap8" title="Sets the symbol the whole system (agents, CIO, divisions) focuses on">
        <span className="mono faint" style={{ fontSize: 9.5, letterSpacing: "0.1em" }}>SYSTEM FOCUS</span>
        {focusSymbol
          ? <SymbolPicker sym={focusSymbol} setSym={setFocusSymbol} />
          : <SymbolPicker sym="" setSym={setFocusSymbol} placeholder="Set focus symbol" />}
      </div>
      <div className="tb-spacer" />
      <div className="tb-stat" title="Blended confidence across the 7 Analyst-division specialists only — Research/Risk/Trading confidence arrive in later phases (see docs/IMPLEMENTATION_PLAN.md Phase 1 M8)."><span className="l">Analyst Confidence</span><span className="v cyan-c">{consensus == null ? "—" : consensus + "%"}</span></div>
      <div className="tb-stat"><span className="l">Regime</span><span className="v faint">Not detected</span></div>
      <div className="tb-stat" style={{ alignItems: "flex-start" }}><span className="l">NYSE</span><span className="clock">{clock}</span></div>
      <div className="row gap6" style={{ paddingLeft: 6 }}>
        <button className="iconbtn" title="Alert Center" onClick={() => setRoute && setRoute("alerts")}><Icon name="bell" size={16} /></button>
      </div>
    </header>
  );
}

function Placeholder({ name }) {
  return (
    <div className="page enter" style={{ height: "100%", display: "grid", placeItems: "center" }}>
      <div style={{ textAlign: "center", maxWidth: 380 }}>
        <div style={{ width: 64, height: 64, margin: "0 auto 16px", borderRadius: 16, display: "grid", placeItems: "center",
          background: "var(--bg-2)", border: "1px solid var(--line-cyan)", color: "var(--cyan-2)" }}>
          <Icon name="bolt" size={26} />
        </div>
        <h2 style={{ margin: "0 0 6px", fontSize: 17 }}>{name}</h2>
        <p className="muted" style={{ fontSize: 12.5, margin: 0 }}>This module is part of the ApexTrade architecture.</p>
      </div>
    </div>
  );
}

// ---- Command palette (⌘K): jump to pages, symbols, agents ----
function CommandPalette({ open, onClose, setRoute, goAgent, onSymbol, agents }) {
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const inputRef = useRef(null);
  useEffect(() => { if (open) { setQ(""); setIdx(0); setTimeout(() => inputRef.current && inputRef.current.focus(), 30); } }, [open]);

  const pages = NAV.flatMap(g => g.items).filter(i => i.id).map(i => ({ kind: "page", id: i.id, name: i.name, ico: i.ico, group: "Go to" }));
  const syms = UNIVERSE.map(s => ({ kind: "symbol", id: s.sym, name: s.sym, sub: s.name, cls: s.class, group: "Symbols" }));
  const ags = agents.map(a => ({ kind: "agent", id: a.id, name: a.name, sub: a.role, hex: a.hex, glyph: a.glyph, group: "Agents" }));
  const all = [...pages, ...syms, ...ags];
  const ql = q.trim().toLowerCase();
  const results = (ql ? all.filter(r => (r.name + " " + (r.sub || "")).toLowerCase().includes(ql)) : [...pages, ...syms.slice(0, 6), ...ags]).slice(0, 24);

  const run = (r) => {
    if (!r) return;
    if (r.kind === "page") setRoute(r.id);
    else if (r.kind === "agent") goAgent(r.id);
    else if (r.kind === "symbol") onSymbol(r.id);
    onClose();
  };
  const onKey = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setIdx(i => Math.min(results.length - 1, i + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setIdx(i => Math.max(0, i - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); run(results[idx]); }
    else if (e.key === "Escape") onClose();
  };
  if (!open) return null;
  return (
    <div className="modal-backdrop" style={{ alignItems: "flex-start", paddingTop: "12vh", animation: "none", opacity: 1 }} onClick={onClose}>
      <div className="modal" style={{ width: 560, maxWidth: "92vw", animation: "none" }} onClick={e => e.stopPropagation()}>
        <label className="row gap10" style={{ padding: "13px 16px", borderBottom: "1px solid var(--line)" }}>
          <Icon name="search" size={16} className="cyan-c" />
          <input ref={inputRef} value={q} onChange={e => { setQ(e.target.value); setIdx(0); }} onKeyDown={onKey}
            placeholder="Jump to a page, symbol or agent…" style={{ flex: 1, background: "none", border: "none", outline: "none", color: "var(--tx-0)", fontFamily: "var(--sans)", fontSize: 14 }} />
          <span className="kbd" style={{ fontFamily: "var(--mono)", fontSize: 10, color: "var(--tx-3)", border: "1px solid var(--line-2)", borderRadius: 4, padding: "1px 5px" }}>ESC</span>
        </label>
        <div style={{ maxHeight: 380, overflowY: "auto", padding: 6 }}>
          {results.map((r, i) => {
            const cm = r.cls ? CLASS_META[r.cls] : null;
            return (
              <div key={r.kind + r.id} onMouseEnter={() => setIdx(i)} onClick={() => run(r)}
                className="row gap10" style={{ padding: "9px 11px", borderRadius: 8, cursor: "pointer", background: idx === i ? "var(--cyan-soft)" : "transparent" }}>
                <span style={{ width: 22, display: "grid", placeItems: "center", color: r.hex || "var(--cyan-2)" }}>
                  {r.kind === "agent" ? <span style={{ fontFamily: "monospace", fontSize: 13 }}>{r.glyph}</span> : r.kind === "symbol" ? <i style={{ width: 7, height: 7, borderRadius: 7, background: cm ? cm.color : "var(--cyan)" }} /> : <Icon name={r.ico} size={15} />}
                </span>
                <span className="mono" style={{ fontSize: 12.5, color: "var(--tx-0)", fontWeight: r.kind === "symbol" ? 600 : 500 }}>{r.name}</span>
                {r.sub && <span className="faint" style={{ fontSize: 11, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.sub}</span>}
                <span className="tag" style={{ marginLeft: "auto", fontSize: 8.5, color: idx === i ? "var(--cyan-2)" : "var(--tx-2)" }}>{r.group}</span>
              </div>
            );
          })}
          {!results.length && <div className="muted" style={{ padding: 24, textAlign: "center", fontSize: 12 }}>No matches for “{q}”.</div>}
        </div>
      </div>
    </div>
  );
}

/* ---- Global pipeline strip: visible on every page while a run is active ---- */
function PipelineBar({ pipeline, onDismiss }) {
  const halted = pipeline.halted;
  const byBackendKey = Object.fromEntries((pipeline.stages || []).map(s => [s.stage, s]));
  return (
    <div className="pipeline-bar">
      <div className="row gap10" style={{ alignItems: "center", flex: "none" }}>
        <Icon name={halted ? "alert" : "bolt"} size={15} style={{ color: halted ? "var(--down)" : "var(--cyan-2)" }} />
        <div>
          <div style={{ fontSize: 11.5, fontWeight: 600, color: halted ? "var(--down)" : "var(--cyan-2)" }}>
            {halted ? "Pipeline halted at " + halted.at : "Decision pipeline running"}
          </div>
          <div className="mono faint" style={{ fontSize: 9 }}>{pipeline.symbol}</div>
        </div>
      </div>
      <div className="row" style={{ gap: 0, flex: 1, alignItems: "center", minWidth: 0, overflowX: "auto" }}>
        {FLOW_STAGES.map((s, i) => {
          // Real per-stage status from the backend, never a fabricated
          // progress index — three of these five stages are permanently
          // NOT_IMPLEMENTED this phase and must read as "not built yet",
          // not as "pending" (which would imply they're coming up next).
          const real = byBackendKey[s.backendKey];
          const st = real ? real.status : "QUEUED";
          const notBuilt = st === "NOT_IMPLEMENTED";
          const col = st === "FAILED" ? "var(--down)" : st === "COMPLETED" ? "var(--up)"
            : st === "RUNNING" ? "var(--cyan-2)" : "var(--tx-3)";
          return (
            <React.Fragment key={s.k}>
              <div className="row gap6" style={{ flex: "none", alignItems: "center", opacity: notBuilt ? 0.5 : 1 }}>
                <i style={{ width: 8, height: 8, borderRadius: 8, background: col, flex: "none",
                  border: notBuilt ? "1px dashed var(--tx-3)" : "none",
                  boxShadow: st === "RUNNING" ? "0 0 8px var(--cyan)" : "none", transition: "background .2s" }} />
                <span className="mono" style={{ fontSize: 9.5, color: col, whiteSpace: "nowrap" }}>
                  {s.k}{notBuilt ? " · not built" : ""}
                </span>
              </div>
              {i < FLOW_STAGES.length - 1 && <div style={{ flex: 1, minWidth: 14, height: 1, margin: "0 7px", background: st === "COMPLETED" ? "rgba(43,217,142,0.4)" : "var(--line)" }} />}
            </React.Fragment>
          );
        })}
      </div>
      <button className="btn ghost sm" style={{ flex: "none" }} onClick={onDismiss}>{halted ? "Dismiss" : "Cancel"}</button>
    </div>
  );
}

let _toastId = 0;
function App() {
  const cfgApi = useApexConfig();          // re-renders on any config change
  const cfg = cfgApi.get();                // the persisted config document
  const userPrefsApi = useApexUserPrefs(); // re-renders on any pref change
  const pipeline = useApexPipeline();      // global pipeline run state

  // "checking" | "unauthenticated" | "authenticated" — the access token
  // lives only in api.jsx's memory, so a reload always starts "checking"
  // and recovers the session (if any) from the HttpOnly refresh cookie
  // via ApexAuth.restoreSession(), never from localStorage (CONST-SEC-004).
  const [sessionState, setSessionState] = useState("checking");
  const [user, setUser] = useState(null);
  const [route, setRoute] = useState("command");
  const [agents, setAgents] = useState(() => ANALYST_AGENTS.map(a => ({ ...a, tune: ApexConfig.agent(a.id), contribution: ApexConfig.agent(a.id).contribution ?? a.contribution })));
  const [openAgent, setOpenAgent] = useState("flow");
  const [clock, setClock] = useState("");
  const [toasts, setToasts] = useState([]);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [focus, setFocus] = useState(null);

  // Everything below is READ FROM the persisted config store — never local UI state.
  // focusSymbol is per-user (real /api/me/preferences), not org-shared config.
  const focusSymbol = userPrefsApi.get().focusSymbol;
  const setFocusSymbol = (s) => ApexUserPrefs.setFocusSymbol(s);
  const fundProfile = cfg.fund;
  const riskPolicy = cfg.risk;
  const notify = cfg.notify;
  const appearance = cfg.appearance;

  useEffect(() => {
    let cancelled = false;
    ApexAuth.restoreSession().then(restoredUser => {
      if (cancelled) return;
      setUser(restoredUser);
      setSessionState(restoredUser ? "authenticated" : "unauthenticated");
    });
    return () => { cancelled = true; };
  }, []);

  // Org config + user prefs both depend on an authenticated session — wait
  // for the restoreSession() check above to resolve one way or the other
  // before calling them, otherwise a cold load fires doomed pre-auth requests.
  useEffect(() => {
    if (sessionState !== "authenticated") return;
    ApexConfig.init();
    ApexUserPrefs.init();
    ApexPipeline.reconnect();
    // Real per-agent status (APEXTR-API-001) — an agent with no real run
    // history yet correctly keeps its "Not Connected" default below.
    ApexAgentHealth.init().then((byAgentId) => {
      setAgents(prev => prev.map(a => (
        byAgentId[a.id] ? { ...a, health: { ...a.health, status: ApexAgentHealth.displayStatus(a.id) } } : a
      )));
    });
  }, [sessionState]);

  const toast = (msg) => {
    if (!ApexConfig.get().notify.inApp) return; // Notifications → In-app alerts really gates this
    const id = ++_toastId;
    setToasts(t => [...t, { id, msg }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 3200);
  };
  // Agent tuning writes to the persisted store AND the live agent list.
  const updateAgent = (id, patch) => {
    if (patch.tune) ApexConfig.setAgent(id, patch.tune);
    else if (typeof patch.contribution === "number") ApexConfig.setAgent(id, { contribution: patch.contribution });
    setAgents(prev => prev.map(a => a.id === id ? { ...a, ...patch, health: patch.health ? { ...a.health, ...patch.health } : a.health } : a));
  };
  const runPipeline = async (sym) => {
    const s = sym || ApexConfig.get().focusSymbol;
    if (!s) { toast("Set a System Focus symbol first"); return; }
    const result = await ApexPipeline.run(s);
    // A gate rejection (rate limit, budget, data freshness — §15.3/§15.5/§15.7)
    // or a network failure never got a run to show progress for — surface
    // the real reason instead of silently doing nothing.
    if (result.error) toast(result.error);
  };

  useEffect(() => {
    const tick = () => {
      const d = new Date();
      setClock(d.toLocaleTimeString("en-US", { hour12: false }) + " EST");
    };
    tick(); const id = setInterval(tick, 1000); return () => clearInterval(id);
  }, []);

  useEffect(() => {
    const h = (e) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPaletteOpen(o => !o); } };
    window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h);
  }, []);

  // ---- Appearance settings apply live to the whole app (real effect, not decorative) ----
  useEffect(() => {
    const root = document.documentElement;
    root.style.setProperty("--cyan", appearance.accent);
    root.style.setProperty("--cyan-2", appearance.accent);
    root.style.setProperty("--cyan-dim", appearance.accent);
    root.style.setProperty("--cio", appearance.accent);
    root.style.setProperty("--cyan-glow", hexToRgba(appearance.accent, 0.4));
    root.style.setProperty("--cyan-soft", hexToRgba(appearance.accent, 0.10));
    root.style.setProperty("--line-cyan", hexToRgba(appearance.accent, 0.22));
  }, [appearance.accent]);
  useEffect(() => {
    document.body.classList.toggle("no-motion", !appearance.motion);
    document.body.classList.toggle("no-glow", !appearance.glow);
    document.body.classList.toggle("density-compact", appearance.density === "Compact");
  }, [appearance.motion, appearance.glow, appearance.density]);

  const renameAgent = (id, name) => setAgents(prev => prev.map(a => a.id === id ? { ...a, name } : a));
  const haveConf = agents.some(a => typeof a.confidence === "number");
  const consensus = haveConf ? Math.round(agents.reduce((s, a) => s + (a.confidence || 0) * a.contribution, 0) / agents.reduce((s, a) => s + a.contribution, 0)) : null;
  const navName = route === "agents" ? (agents.find(a => a.id === openAgent)?.name || "Agent") + " Workspace" : (NAV.flatMap(g => g.items).find(i => i.id === route)?.name || "ApexTrade");

  const goAgent = id => { setOpenAgent(id); setRoute("analyst"); };
  const goSymbol = (s, dest) => { setFocus({ sym: s, t: Date.now() }); setRoute(dest || "workspace"); };
  const signOut = () => { ApexAuth.logout().finally(() => { ApexPipeline.clearPersistedRun(); setUser(null); setSessionState("unauthenticated"); setRoute("command"); }); };

  if (sessionState === "checking") return null;
  if (sessionState === "unauthenticated") {
    return <AuthScreen onAuth={u => { setUser(u); setSessionState("authenticated"); setRoute("command"); }} />;
  }

  const commonDivisionProps = { focusSymbol, setFocusSymbol, pipeline, runPipeline, toast };

  let screen;
  if (route === "command") screen = <CommandCenter agents={agents} onRename={renameAgent} onOpenAgent={goAgent} goWorkspace={() => setRoute("workspace")} onTune={updateAgent} {...commonDivisionProps} />;
  else if (route === "dashboard") screen = <Dashboard agents={agents} consensus={consensus} setRoute={setRoute} goSymbol={goSymbol} {...commonDivisionProps} />;
  else if (route === "workspace") screen = <Workspace agents={agents} onOpenAgent={goAgent} focus={focus} goOptions={s => goSymbol(s, "options")} goDiv={setRoute} {...commonDivisionProps} />;
  else if (route === "options") screen = <OptionsDesk focus={focus} goWorkspace={s => goSymbol(s, "workspace")} {...commonDivisionProps} />;
  else if (route === "agents") screen = <AgentDetail agents={agents} openId={openAgent} setOpenId={setOpenAgent} onRename={renameAgent} goWorkspace={() => setRoute("workspace")} />;
  else if (route === "analyst") screen = <AnalystDivision key={openAgent} agents={agents} onRename={renameAgent} goWorkspace={() => setRoute("workspace")} initialTab={openAgent} {...commonDivisionProps} />;
  else if (route === "risk") screen = <RiskDivisionHub agents={agents} toast={toast} riskPolicy={riskPolicy} {...commonDivisionProps} />;
  else if (route === "alerts") screen = <AlertCenter agents={agents} toast={toast} notify={notify} />;
  else if (route === "research") screen = <ResearchDivision agents={agents} toast={toast} goWorkspace={() => setRoute("workspace")} {...commonDivisionProps} />;
  else if (route === "strategy") screen = <StrategyArchitect toast={toast} goWorkspace={() => setRoute("workspace")} {...commonDivisionProps} />;
  else if (route === "trading")  screen = <TradingDivisionHub toast={toast} goWorkspace={() => setRoute("workspace")} {...commonDivisionProps} />;
  else if (route === "war") screen = <WarRoom agents={agents} goWorkspace={() => setRoute("workspace")} {...commonDivisionProps} />;
  else if (route === "audit") screen = <PostTradeAuditor agents={agents} {...commonDivisionProps} />;
  else if (route === "neural") screen = <NeuralMarketMap agents={agents} goWorkspace={() => setRoute("workspace")} {...commonDivisionProps} />;
  else if (route === "copilot") screen = <AICopilot agents={agents} setRoute={setRoute} {...commonDivisionProps} />;
  else if (route === "settings") screen = <Settings agents={agents} onTune={updateAgent} toast={toast} user={user} onSignOut={signOut}
    fundProfile={fundProfile} onUpdateFund={p => ApexConfig.update({ fund: p })}
    notify={notify} onUpdateNotify={p => ApexConfig.update({ notify: p })}
    appearance={appearance} onUpdateAppearance={p => ApexConfig.update({ appearance: p })} />;
  else screen = <Placeholder name={navName} />;

  return (
    <>
      <div className="app-bg" />
      <div className="shell">
        <Sidebar route={route} setRoute={setRoute} agents={agents} openAgent={openAgent} onAgent={goAgent} user={user} fundName={fundProfile.name} />
        <Topbar clock={clock} consensus={consensus} nav={navName} onOpen={() => setPaletteOpen(true)} setRoute={setRoute} focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} />
        <Tape />
        <main className="main" key={route}>{screen}</main>
        {(pipeline.running || pipeline.halted) && <PipelineBar pipeline={pipeline} onDismiss={() => ApexPipeline.cancel()} />}
      </div>
      {toasts.length > 0 && (
        <div className="toast-wrap">
          {toasts.map(t => <div key={t.id} className="toast"><Icon name="check" size={13} className="cyan-c" />{t.msg}</div>)}
        </div>
      )}
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} setRoute={setRoute} goAgent={goAgent}
        onSymbol={(s) => { setFocus({ sym: s, t: Date.now() }); setRoute("workspace"); }} agents={agents} />
    </>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
