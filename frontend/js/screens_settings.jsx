/* ============================================================
   ApexTrade — Settings
   Fund name/AUM/notifications/appearance write to the local,
   per-browser prototype config store (js/config.jsx's ApexConfig
   document) — no Phase 0 backend owns them yet. Risk Policy and
   Execution reflect the REAL, server-owned org policy
   (GET/PUT /api/config) — Risk Policy is genuinely editable and
   shared by every user; Execution's paper-trading/risk-approval
   locks are read-only here because the backend itself won't accept
   changes to them. Market Data shows the real provider health from
   GET /api/providers/health, not a picklist of vendors to enable.
   ============================================================ */

const SET_SECTIONS = [
  { id: "fund", name: "Fund Profile", ico: "command" },
  { id: "agents", name: "Intelligence Agents", ico: "agents" },
  { id: "risk", name: "Risk Policy", ico: "risk" },
  { id: "execution", name: "Execution", ico: "bolt" },
  { id: "data", name: "Market Data", ico: "market" },
  { id: "notify", name: "Notifications", ico: "alert" },
  { id: "appearance", name: "Appearance", ico: "layers" },
  { id: "security", name: "Security & API", ico: "shield" },
  { id: "backend", name: "Backend Wiring", ico: "copilot" },
];

function Row({ title, desc, children }) {
  return (
    <div className="row between" style={{ padding: "13px 0", borderBottom: "1px solid var(--line)", gap: 16, alignItems: "center" }}>
      <div style={{ minWidth: 0 }}>
        <div style={{ fontSize: 12.5, fontWeight: 500, color: "var(--tx-0)" }}>{title}</div>
        {desc && <div className="faint" style={{ fontSize: 11, marginTop: 2, lineHeight: 1.4 }}>{desc}</div>}
      </div>
      <div className="row gap8" style={{ flex: "none" }}>{children}</div>
    </div>
  );
}
function Toggle({ on, set }) { return <div className={"sw" + (on ? " on" : "")} onClick={set} />; }

// Real provider set — matches backend/app/market/router.py's
// IMPLEMENTED_PROVIDERS / NOT_YET_IMPLEMENTED_PROVIDERS exactly, so a
// provider added there without a label here still renders (falls back to
// its raw name) rather than silently disappearing.
const PROVIDER_LABELS = {
  alpaca_market_data: "Alpaca Market Data",
  alpaca_trading: "Alpaca Trading",
  fred: "FRED (Macro & Treasury)",
  sec_edgar: "SEC EDGAR (Fundamentals)",
  alpha_vantage: "Alpha Vantage (Earnings)",
  news: "News",
  options_chain: "Options Chain",
  anthropic_directors: "Anthropic Directors / CIO",
};
const PROVIDER_STATUS_TONE = { HEALTHY: "up", DEGRADED: "warn", UNAVAILABLE: "down", NOT_IMPLEMENTED: "" };

const pctFmt = v => (v * 100).toFixed(1) + "%";
const intFmt = v => String(v);
const xFmt = v => v.toFixed(2) + "×";

// Real org risk policy fields — mirrors backend/app/config_/schemas.py's
// OrganizationConfigUpdate exactly (key names, min/max bounds). Editing
// these writes to every user's shared org config, not local state.
const RISK_POLICY_FIELDS = [
  ["maxPositionPctNav", "Max position size", "% NAV in a single position", 0.01, 1, 0.01, pctFmt],
  ["maxLossPctNavPerTrade", "Max loss per trade", "% NAV stop-loss ceiling per trade", 0.01, 1, 0.01, pctFmt],
  ["maxSectorPctNav", "Max sector exposure", "% NAV in a single sector", 0.01, 1, 0.01, pctFmt],
  ["maxSimultaneousNames", "Max concurrent names", "Concentration ceiling — open positions", 1, 50, 1, intFmt],
  ["dailyLossHaltPctNav", "Daily loss halt", "% NAV drawdown that halts trading for the day", 0.01, 1, 0.01, pctFmt],
  ["varCeilingPctNav", "VaR ceiling", "% NAV value-at-risk ceiling", 0.01, 1, 0.01, pctFmt],
  ["disFloor", "DIS floor", "Minimum diversification/independence score", 0, 100, 1, intFmt],
  ["grossDeltaExposureCeilingPctNav", "Gross delta exposure ceiling", "Max gross delta as a multiple of NAV", 0.1, 3, 0.1, xFmt],
  ["gammaStressCeilingPctNav", "Gamma stress ceiling", "% NAV gamma-stress ceiling", 0.001, 1, 0.001, pctFmt],
];

function Settings({ agents, onTune, toast, user, onSignOut,
  fundProfile, onUpdateFund, notify, onUpdateNotify, appearance, onUpdateAppearance }) {
  const pf = usePortfolio();
  const cfgApi = useApexConfig();
  const cfg = cfgApi.get();
  const orgPolicy = cfgApi.getOrgPolicy();
  const userPrefs = useApexUserPrefs().get();
  const [sec, setSec] = useState("fund");
  const [weights, setWeights] = useState(Object.fromEntries(agents.map(a => [a.id, ApexConfig.agent(a.id).contribution ?? a.contribution])));
  const wsum = Object.values(weights).reduce((s, v) => s + v, 0);
  const [aumInput, setAumInput] = useState(String(pf.get().cash));

  const [providerHealth, setProviderHealth] = useState(null); // null = loading
  const [providerHealthError, setProviderHealthError] = useState("");
  useEffect(() => {
    let cancelled = false;
    apiRequest("/api/providers/health")
      .then(async res => {
        if (cancelled) return;
        if (res.ok) setProviderHealth((await res.json()).providers);
        else setProviderHealthError("Could not load provider health.");
      })
      .catch(() => { if (!cancelled) setProviderHealthError("Could not load provider health."); });
    return () => { cancelled = true; };
  }, []);

  // Optimistic local draft so a slider drag feels instant; the actual
  // PUT /api/config only fires 500ms after the last change (debounced —
  // one write per pause, not one per pixel of drag).
  const [riskDraft, setRiskDraft] = useState(null);
  const [riskSaveState, setRiskSaveState] = useState("idle"); // idle | saving | saved | error
  const [riskSaveError, setRiskSaveError] = useState("");
  const riskSaveTimer = useRef(null);
  const riskPolicyLive = riskDraft || orgPolicy.riskPolicy;
  const queueRiskPolicyUpdate = (key, value) => {
    setRiskDraft({ ...riskPolicyLive, [key]: value });
    setRiskSaveState("saving");
    clearTimeout(riskSaveTimer.current);
    riskSaveTimer.current = setTimeout(async () => {
      const res = await ApexConfig.updateOrgPolicy({ riskPolicy: { [key]: value } });
      if (res.ok) { setRiskSaveState("saved"); setRiskDraft(null); }
      else { setRiskSaveState("error"); setRiskSaveError(res.error); }
    }, 500);
  };

  const ACCENTS = [["#2fe6e6", "Cyan"], ["#5aa0ff", "Azure"], ["#b07cff", "Violet"], ["#33d98e", "Emerald"], ["#f0a830", "Amber"]];

  const applyAum = () => {
    const v = pf.setCash(aumInput);
    setAumInput(String(v));
    ApexConfig.update({ fund: { buyingPower: v } });
    toast && toast(`Buying power set to ${fmtUSD(v, 0)} — reflected on Fund Dashboard and Options Desk`);
  };

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14, height: "100%", boxSizing: "border-box" }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx"><div className="crumb">System / Configuration</div><h1>Settings</h1></div>
        <span className="faint mono" style={{ fontSize: 10 }}>Every control here saves as you change it — nothing to submit</span>
      </div>

      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "212px 1fr", gap: 14, minHeight: 0 }}>
        {/* section nav */}
        <Panel className="solid" noBody style={{ padding: 8, overflowY: "auto" }}>
          {SET_SECTIONS.map(s => (
            <div key={s.id} className={"nav-item" + (sec === s.id ? " active" : "")} onClick={() => setSec(s.id)} style={{ marginBottom: 2 }}>
              <Icon name={s.ico} className="ico" size={15} /><span style={{ fontSize: 12 }}>{s.name}</span>
            </div>
          ))}
        </Panel>

        {/* content */}
        <div style={{ overflowY: "auto", minHeight: 0 }}>
          {sec === "fund" && (
            <Panel className="solid" title="Fund Profile" sub="Identity & mandate">
              <Row title="Fund name" desc="Shown in the sidebar across the whole app.">
                <input value={fundProfile.name} onChange={e => onUpdateFund({ name: e.target.value })}
                  style={{ width: 240, background: "var(--bg-2)", border: "1px solid var(--line)", borderRadius: 6, color: "var(--tx-0)", fontFamily: "var(--sans)", fontSize: 12, padding: "6px 9px" }} />
              </Row>
              <Row title="Base currency" desc="Reporting and P&L denomination — USD only.">
                <div className="seg"><button className="on">USD</button></div>
              </Row>
              <Row title="Buying power (simulated)" desc="Sets the sandbox cash balance used on the Fund Dashboard and Options Desk.">
                <input value={aumInput} onChange={e => setAumInput(e.target.value.replace(/[^0-9]/g, ""))} onKeyDown={e => e.key === "Enter" && applyAum()}
                  style={{ width: 130, background: "var(--bg-2)", border: "1px solid var(--line)", borderRadius: 6, color: "var(--tx-0)", fontFamily: "var(--mono)", fontSize: 12, padding: "6px 9px", textAlign: "right" }} />
                <button className="btn sm ghost" onClick={applyAum}>Apply</button>
              </Row>
              <Row title="Trading hours" desc="Auto-flatten outside the window.">
                <span className="mono faint" style={{ fontSize: 11.5 }}>{cfg.fund.tradingHours}</span>
              </Row>
            </Panel>
          )}

          {sec === "agents" && (
            <Panel className="solid" title="Intelligence Agents" sub="CIO blend weights" right={<span className="mono" style={{ fontSize: 11, color: wsum === 100 ? "var(--up)" : "var(--warn)" }}>{wsum}% allocated</span>}>
              <p className="muted" style={{ fontSize: 11.5, margin: "0 0 8px", lineHeight: 1.5 }}>Sets how much each specialist is configured to contribute to the Apex CIO's blend once agents are connected. Changing a weight here — or in an agent's Command Center console — updates the same value everywhere it's shown (agent header, this panel).</p>
              {agents.map(a => (
                <div key={a.id} style={{ padding: "12px 0", borderBottom: "1px solid var(--line)" }}>
                  <div className="row between" style={{ marginBottom: 8 }}>
                    <span className="row gap8"><span style={{ color: a.hex, fontFamily: "monospace", fontSize: 14 }}>{a.glyph}</span><span style={{ fontSize: 12.5, fontWeight: 500 }}>{a.name}</span><span className="faint" style={{ fontSize: 10.5 }}>{a.role}</span></span>
                    <span className="mono" style={{ fontSize: 13, color: a.hex }}>{weights[a.id]}%</span>
                  </div>
                  <input type="range" className="rng" min="0" max="50" value={weights[a.id]}
                    onChange={e => { const v = +e.target.value; setWeights(w => ({ ...w, [a.id]: v })); onTune && onTune(a.id, { contribution: v }); }}
                    style={{ accentColor: a.hex }} />
                </div>
              ))}
              <div className="row gap8" style={{ marginTop: 12 }}>
                <button className="btn ghost sm" onClick={() => { const e = { news: 15, tech: 22, flow: 20, macro: 13, fundamental: 10, sentiment: 8, tech_scanner: 12 }; setWeights(e); agents.forEach(a => onTune && onTune(a.id, { contribution: e[a.id] || 0 })); toast && toast("Reset to CIO defaults"); }}>Reset defaults</button>
              </div>
            </Panel>
          )}

          {sec === "risk" && (
            <Panel className="solid" title="Risk Policy" sub="Real organization config — GET/PUT /api/config, shared by every user"
              right={
                riskSaveState === "saving" ? <span className="faint" style={{ fontSize: 10.5 }}>Saving…</span>
                : riskSaveState === "saved" ? <span className="up-c" style={{ fontSize: 10.5 }}>Saved · rev {orgPolicy.revision}</span>
                : riskSaveState === "error" ? <span className="down-c" style={{ fontSize: 10.5 }}>{riskSaveError}</span>
                : null
              }>
              <p className="muted" style={{ fontSize: 11.5, margin: "0 0 8px", lineHeight: 1.5 }}>These are the actual limits the Risk Division will enforce once wired to the pipeline (Phase 1+). Each change saves to the shared org config a moment after you stop dragging.</p>
              {RISK_POLICY_FIELDS.map(([k, t, d, mn, mx, st, fmt]) => (
                <Row key={k} title={t} desc={d}>
                  <input type="range" className="rng" style={{ width: 150 }} min={mn} max={mx} step={st} value={riskPolicyLive[k]} onChange={e => queueRiskPolicyUpdate(k, +e.target.value)} />
                  <span className="mono" style={{ fontSize: 12, color: "var(--cyan-2)", width: 60, textAlign: "right" }}>{fmt(riskPolicyLive[k])}</span>
                </Row>
              ))}
            </Panel>
          )}

          {sec === "data" && (
            <Panel className="solid" title="Market Data" sub="Real provider health — GET /api/providers/health">
              <p className="muted" style={{ fontSize: 11.5, margin: "0 0 12px", lineHeight: 1.5 }}>These are the actual configured data providers for this build (PRD §31) and their live health — not a picklist of vendors to enable, there's nothing to toggle here.</p>
              {providerHealthError && <EmptyState sm text={providerHealthError} />}
              {!providerHealth && !providerHealthError && <EmptyState sm text="Loading provider health…" />}
              {providerHealth && providerHealth.map(p => (
                <div key={p.provider_name} className="row between" style={{ padding: "12px 0", borderBottom: "1px solid var(--line)", gap: 14 }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 12.5, fontWeight: 500 }}>{PROVIDER_LABELS[p.provider_name] || p.provider_name}</div>
                    {p.last_error
                      ? <div className="faint down-c" style={{ fontSize: 11, marginTop: 2 }}>{p.last_error}</div>
                      : <div className="faint" style={{ fontSize: 11, marginTop: 2 }}>{p.last_checked_at ? "Last checked " + new Date(p.last_checked_at).toLocaleString() : "Not yet probed"}</div>}
                  </div>
                  <Pill tone={PROVIDER_STATUS_TONE[p.status] || ""}>{p.status.replace(/_/g, " ")}</Pill>
                </div>
              ))}
            </Panel>
          )}

          {sec === "notify" && (
            <Panel className="solid" title="Notifications" sub="Delivery channels">
              <Row title="In-app alerts" desc="Gates every toast in this app — turn off and actions like &quot;Send to CIO&quot; go silent."><Toggle on={notify.inApp} set={() => onUpdateNotify({ inApp: !notify.inApp })} /></Row>
              <Row title="Email digests" desc="Critical alerts + end-of-day summary. Requires a connected mail sender — inert until then."><Toggle on={notify.email} set={() => onUpdateNotify({ email: !notify.email })} /></Row>
            </Panel>
          )}

          {sec === "appearance" && (
            <Panel className="solid" title="Appearance" sub="Theme & motion — applies live across the app">
              <Row title="System accent" desc="Primary highlight color across the OS.">
                <div className="row gap6">{ACCENTS.map(([c, n]) => <button key={c} title={n} onClick={() => onUpdateAppearance({ accent: c })} style={{ width: 24, height: 24, borderRadius: 6, background: c, border: appearance.accent === c ? "2px solid var(--tx-0)" : "2px solid transparent", cursor: "pointer" }} />)}</div>
              </Row>
              <Row title="Density" desc="Spacing of panels and pages.">
                <div className="seg">{["Compact", "Comfortable"].map(d => <button key={d} className={appearance.density === d ? "on" : ""} onClick={() => onUpdateAppearance({ density: d })}>{d}</button>)}</div>
              </Row>
              <Row title="Motion & animations" desc="Entrance transitions and live pulses."><Toggle on={appearance.motion} set={() => onUpdateAppearance({ motion: !appearance.motion })} /></Row>
              <Row title="Neon glow" desc="Glow on accents, gauges and signals."><Toggle on={appearance.glow} set={() => onUpdateAppearance({ glow: !appearance.glow })} /></Row>
              <div style={{ marginTop: 14, padding: 14, borderRadius: 10, background: "var(--bg-2)", border: "1px solid var(--line)" }}>
                <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 8 }}>PREVIEW</div>
                <div className="row gap10">
                  <button className="btn primary sm">Primary</button>
                  <span className="pill live"><i className="led" />LIVE</span>
                </div>
              </div>
            </Panel>
          )}

          {sec === "execution" && (
            <Panel className="solid" title="Execution" sub="Server-enforced constraints — not editable here">
              <p className="muted" style={{ fontSize: 11.5, margin: "0 0 8px", lineHeight: 1.5 }}>These come from the real org config and are genuinely locked by the backend for this build — the update API has no fields for them, so there is no way to turn either off from this app, not just a hidden toggle.</p>
              <Row title="Paper trading only" desc="Blocks any real order routing.">
                <Pill tone={orgPolicy.paperTradingOnly ? "up" : "down"}>{orgPolicy.paperTradingOnly ? "LOCKED ON" : "OFF"}</Pill>
              </Row>
              <Row title="Require risk approval" desc="Halts the pipeline if the Risk Division vetoes.">
                <Pill tone={orgPolicy.riskApprovalRequired ? "up" : "down"}>{orgPolicy.riskApprovalRequired ? "LOCKED ON" : "OFF"}</Pill>
              </Row>
              <Row title="System focus symbol" desc="The symbol every division analyses. Also settable from any page's focus bar.">
                <span className="mono" style={{ fontSize: 13, color: userPrefs.focusSymbol ? "var(--cyan-2)" : "var(--tx-3)" }}>{userPrefs.focusSymbol || "None set"}</span>
              </Row>
            </Panel>
          )}

          {sec === "backend" && (
            <div className="col" style={{ gap: 14 }}>
              <Panel className="solid" title="Backend Wiring" sub="What's real vs. what's still local-only">
                <div className="row gap8" style={{ marginBottom: 12, flexWrap: "wrap" }}>
                  <Pill tone="up">ORG POLICY WIRED · GET/PUT /api/config</Pill>
                  <Pill tone="up">USER PREFS WIRED · GET/PUT /api/me/preferences</Pill>
                  <Pill tone="up">PIPELINE WIRED · POST/GET /api/pipeline/runs</Pill>
                </div>
                <p className="muted" style={{ fontSize: 11.5, margin: "0 0 12px", lineHeight: 1.6 }}>
                  Risk Policy and Execution (this screen) are real, shared, server-owned state as of Phase 0. Fund profile, notifications, appearance, and agent-weight tuning below are still a local-only prototype document (<span className="mono">ApexConfig.get()</span>, per-browser via localStorage) — there is no backend for them yet. The decision pipeline (Phase 1) is real as of M3/M7:
                </p>
                <div style={{ padding: "11px 13px", borderRadius: 8, background: "var(--bg-2)", border: "1px solid var(--line)" }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: "var(--cyan-2)", marginBottom: 6 }}>Pipeline execution</div>
                  <div className="faint" style={{ fontSize: 10.5, lineHeight: 1.6 }}>
                    "Run Committee" calls <span className="mono">POST /api/pipeline/runs</span>, which creates or joins a run
                    (§15.4 coalescing) after checking the on-demand rate limit, budget cap, and market-data freshness
                    (§15.3/§15.5/§15.7). The frontend then polls <span className="mono">GET /api/pipeline/runs/{"{"}id{"}"}</span> until
                    the run finishes — there is no live push (the run driver executes in a separate worker process with no
                    event bus wired between it and the API yet), so status updates every few seconds rather than instantly.
                    Only the Analysis and CIO Review stages do real work this phase; Research Debate, Risk Approval, and
                    Trade Construction report <span className="mono">NOT_IMPLEMENTED</span> honestly until Phases 2–4.
                  </div>
                </div>
              </Panel>
              <Panel className="solid" title="Live Local Config Document" sub="The prototype-only store — fund/notify/appearance/agents, NOT risk policy or execution (those are real, see the Risk Policy and Execution tabs)"
                right={<button className="btn ghost sm" onClick={() => { try { navigator.clipboard.writeText(JSON.stringify(ApexConfig.export(), null, 2)); toast && toast("Config JSON copied"); } catch { toast && toast("Copy failed"); } }}><Icon name="layers" size={12} />Copy JSON</button>}>
                <pre className="mono" style={{ margin: 0, fontSize: 9.5, lineHeight: 1.5, color: "var(--tx-1)", maxHeight: 300, overflow: "auto", whiteSpace: "pre-wrap" }}>{JSON.stringify(ApexConfig.export(), null, 2)}</pre>
                <div className="row gap8" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--line)" }}>
                  <button className="btn ghost sm" onClick={() => { ApexConfig.reset(); setWeights(Object.fromEntries(agents.map(a => [a.id, a.contribution]))); toast && toast("Local config reset to defaults"); }}>Reset local settings</button>
                </div>
              </Panel>
            </div>
          )}

          {sec === "security" && (
            <Panel className="solid" title="Security & API" sub="Access & keys">
              <Row title="Account" desc={user?.email || "—"}>
                <button className="btn ghost sm" onClick={() => onSignOut && onSignOut()}><Icon name="x" size={12} />Sign out</button>
              </Row>
              <Row title="Two-factor authentication" desc="TOTP setup exists on the backend (/api/auth/totp/setup, /verify) but isn't wired into this screen yet, and nothing currently gates login on it.">
                <Pill>NOT WIRED HERE</Pill>
              </Row>
              <Row title="Session timeout" desc="Auto-lock after inactivity.">
                <div className="seg">{["15m", "30m", "1h"].map(t => <button key={t} className={cfg.security.sessionTimeout === t ? "on" : ""} onClick={() => ApexConfig.update({ security: { sessionTimeout: t } })}>{t}</button>)}</div>
              </Row>
              <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", margin: "16px 0 8px" }}>API KEYS</div>
              <EmptyState sm text="No API keys configured — connect a backend to generate keys." />
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { Settings });
