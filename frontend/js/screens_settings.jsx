/* ============================================================
   ApexTrade — Settings
   Every control here is wired to real, visible app state:
   fund name → sidebar brand, AUM → portfolio cash, risk policy →
   Risk Division configured limits, notifications → whether toast()
   fires, appearance → live theme (accent/motion/glow/density).
   Market Data connectors and API keys remain inert until a real
   backend/API key is wired up — that part genuinely can't work yet.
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

const DATA_FEEDS = [
  { id: "sim", name: "ApexTrade Simulation Sandbox", desc: "Synthetic candles for charting/testing only — not real market data. Always on until a live feed is connected.", status: "active", latency: "n/a" },
  { id: "polygon", name: "Polygon.io", desc: "US equities & options, real-time aggregates and trades.", status: "available" },
  { id: "finnhub", name: "Finnhub", desc: "Global equities, crypto, FX and fundamentals.", status: "available" },
  { id: "binance", name: "Binance", desc: "Spot & perp crypto market data (BTC, ETH, SOL, AVAX…).", status: "available" },
  { id: "tv", name: "TradingView Charting Library", desc: "Licensed widget — no public market-data REST API; used for charting only.", status: "licensed" },
];

function Settings({ agents, onTune, toast, user, onSignOut,
  fundProfile, onUpdateFund, riskPolicy, onUpdateRisk, notify, onUpdateNotify, appearance, onUpdateAppearance }) {
  const pf = usePortfolio();
  const cfgApi = useApexConfig();
  const cfg = cfgApi.get();
  const [sec, setSec] = useState("fund");
  const feeds = cfg.data.feeds || {};
  const setFeed = (id, on) => ApexConfig.update({ data: { feeds: { ...feeds, [id]: on } } });
  const [weights, setWeights] = useState(Object.fromEntries(agents.map(a => [a.id, ApexConfig.agent(a.id).contribution ?? a.contribution])));
  const wsum = Object.values(weights).reduce((s, v) => s + v, 0);
  const [aumInput, setAumInput] = useState(String(pf.get().cash));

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
        <button className="btn primary sm" onClick={() => toast && toast("Settings saved")}><Icon name="check" size={13} />Save Changes</button>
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
              <Row title="Base currency" desc="Reporting and P&L denomination.">
                <div className="seg">{["USD", "EUR", "GBP"].map(c => <button key={c} className={fundProfile.currency === c ? "on" : ""} onClick={() => onUpdateFund({ currency: c })}>{c}</button>)}</div>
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
                <button className="btn ghost sm" onClick={() => { const e = { news: 22, tech: 31, flow: 29, macro: 18 }; setWeights(e); agents.forEach(a => onTune && onTune(a.id, { contribution: e[a.id] || 0 })); toast && toast("Reset to CIO defaults"); }}>Reset defaults</button>
              </div>
            </Panel>
          )}

          {sec === "risk" && (
            <Panel className="solid" title="Risk Policy" sub="Hard limits & automation — shown as configured limits on Risk Division pages">
              {[["maxPos", "Max position size", "% NAV per single trade", 0.5, 5, 0.1, "%"], ["maxGamma", "Net gamma band", "Portfolio gamma limit before alert", 0.05, 0.4, 0.01, ""], ["dailyStop", "Daily loss stop", "Auto-flatten the book at this drawdown", 1, 8, 0.5, "%"], ["maxNames", "Max concurrent names", "Concentration ceiling", 3, 16, 1, ""]].map(([k, t, d, mn, mx, st, u]) => (
                <Row key={k} title={t} desc={d}>
                  <input type="range" className="rng" style={{ width: 150 }} min={mn} max={mx} step={st} value={riskPolicy[k]} onChange={e => onUpdateRisk({ [k]: +e.target.value })} />
                  <span className="mono" style={{ fontSize: 12, color: "var(--cyan-2)", width: 52, textAlign: "right" }}>{riskPolicy[k]}{u}</span>
                </Row>
              ))}
              <Row title="Auto-hedge on breach" desc="Open an index hedge when a limit is crossed."><Toggle on={riskPolicy.autoHedge} set={() => onUpdateRisk({ autoHedge: !riskPolicy.autoHedge })} /></Row>
              <Row title="Flatten before CPI / FOMC" desc="Reduce exposure 30m ahead of tier-1 macro prints."><Toggle on={riskPolicy.flatCPI} set={() => onUpdateRisk({ flatCPI: !riskPolicy.flatCPI })} /></Row>
            </Panel>
          )}

          {sec === "data" && (
            <Panel className="solid" title="Market Data" sub="Feeds & connectors">
              <p className="muted" style={{ fontSize: 11.5, margin: "0 0 12px", lineHeight: 1.5 }}>These connectors need a real API key and backend before they can do anything — toggling "Connect" here changes this list's own state, but nothing downstream lights up yet.</p>
              {DATA_FEEDS.map(f => (
                <div key={f.id} className="row between" style={{ padding: "12px 0", borderBottom: "1px solid var(--line)", gap: 14 }}>
                  <div className="row gap10" style={{ minWidth: 0 }}>
                    <div style={{ width: 32, height: 32, borderRadius: 8, flex: "none", display: "grid", placeItems: "center", background: feeds[f.id] ? "var(--cyan-soft)" : "var(--bg-3)", border: "1px solid " + (feeds[f.id] ? "var(--line-cyan)" : "var(--line)"), color: feeds[f.id] ? "var(--cyan-2)" : "var(--tx-2)" }}><Icon name="market" size={15} /></div>
                    <div style={{ minWidth: 0 }}>
                      <div className="row gap6"><span style={{ fontSize: 12.5, fontWeight: 500 }}>{f.name}</span>
                        {f.status === "active" && <Pill>SANDBOX ONLY</Pill>}
                        {f.status === "licensed" && <span className="tag" style={{ fontSize: 8.5 }}>CHART ONLY</span>}
                      </div>
                      <div className="faint" style={{ fontSize: 11, marginTop: 2, lineHeight: 1.4 }}>{f.desc}</div>
                    </div>
                  </div>
                  {f.status === "active"
                    ? <Toggle on set={() => toast && toast("Simulation sandbox is always on")} />
                    : <button className={"btn sm " + (feeds[f.id] ? "ghost" : "primary")} style={{ flex: "none" }} onClick={() => { const next = !feeds[f.id]; setFeed(f.id, next); toast && toast(next ? `${f.name} enabled in config — add an API key and backend to actually connect` : `${f.name} disabled`); }}>{feeds[f.id] ? "Enabled" : "Enable"}</button>}
                </div>
              ))}
            </Panel>
          )}

          {sec === "notify" && (
            <Panel className="solid" title="Notifications" sub="Delivery channels">
              <Row title="In-app alerts" desc="Gates every toast in this app — turn off and actions like &quot;Send to CIO&quot; go silent."><Toggle on={notify.inApp} set={() => onUpdateNotify({ inApp: !notify.inApp })} /></Row>
              <Row title="Email digests" desc="Critical alerts + end-of-day summary. Requires a connected mail sender — inert until then."><Toggle on={notify.email} set={() => onUpdateNotify({ email: !notify.email })} /></Row>
              <Row title="Mobile push" desc="Risk breaches and fills to your phone. Requires a connected push provider — inert until then."><Toggle on={notify.push} set={() => onUpdateNotify({ push: !notify.push })} /></Row>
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
            <Panel className="solid" title="Execution" sub="How the pipeline is allowed to act">
              <p className="muted" style={{ fontSize: 11.5, margin: "0 0 8px", lineHeight: 1.5 }}>These are read by the pipeline at run time via <span className="mono">ApexConfig.get().execution</span>. Your <span className="mono">runStage()</span> implementation should honour them.</p>
              <Row title="Paper trading only" desc="Block any real order routing. Leave on until live trading is deliberately enabled.">
                <Toggle on={cfg.execution.paperOnly} set={() => ApexConfig.update({ execution: { paperOnly: !cfg.execution.paperOnly } })} />
              </Row>
              <Row title="Require risk approval" desc="Halt the pipeline if the Risk Division vetoes (stage 3 returns ok:false).">
                <Toggle on={cfg.execution.requireRiskApproval} set={() => ApexConfig.update({ execution: { requireRiskApproval: !cfg.execution.requireRiskApproval } })} />
              </Row>
              <Row title="Auto-execute on CIO approval" desc="Place the order automatically when stage 5 approves, instead of waiting for a human click.">
                <Toggle on={cfg.execution.autoExecute} set={() => ApexConfig.update({ execution: { autoExecute: !cfg.execution.autoExecute } })} />
              </Row>
              <Row title="System focus symbol" desc="The symbol every division analyses. Also settable from any page's focus bar.">
                <span className="mono" style={{ fontSize: 13, color: cfg.focusSymbol ? "var(--cyan-2)" : "var(--tx-3)" }}>{cfg.focusSymbol || "None set"}</span>
              </Row>
            </Panel>
          )}

          {sec === "backend" && (
            <div className="col" style={{ gap: 14 }}>
              <Panel className="solid" title="Backend Wiring" sub="Two seams to implement">
                <p className="muted" style={{ fontSize: 11.5, margin: "0 0 12px", lineHeight: 1.6 }}>
                  Every control in this app writes into one persisted config document. Nothing is throwaway UI state — so wiring a backend does not require touching any screen. Implement these two objects (in <span className="mono">js/config.jsx</span> or from your own bundle) and the existing UI drives real behaviour.
                </p>
                <div className="col" style={{ gap: 10 }}>
                  {[["1 · Config persistence", "ApexConfig.backend = { load: async () => serverConfig, save: async (config) => {} }", "load() runs once on boot and replaces local config. save() is called (debounced 400ms) on every change — fund profile, risk policy, notifications, appearance, feeds, execution, and every agent tuning."],
                    ["2 · Pipeline execution", "ApexPipeline.backend = { runStage: async (stageKey, ctx) => ({ ok, detail, payload }) }", "Called once per stage in order. ctx = { symbol, config, agentConfigs, results, stageIndex }. Return ok:false to halt — the UI shows the veto at that stage. Without this, Execute Trade animates the stages and places nothing."]].map(([t, code, d]) => (
                    <div key={t} style={{ padding: "11px 13px", borderRadius: 8, background: "var(--bg-2)", border: "1px solid var(--line)" }}>
                      <div style={{ fontSize: 12, fontWeight: 600, color: "var(--cyan-2)", marginBottom: 6 }}>{t}</div>
                      <pre className="mono" style={{ margin: "0 0 7px", fontSize: 10, color: "var(--tx-0)", whiteSpace: "pre-wrap", lineHeight: 1.5 }}>{code}</pre>
                      <div className="faint" style={{ fontSize: 10.5, lineHeight: 1.5 }}>{d}</div>
                    </div>
                  ))}
                </div>
                <div className="row gap8" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--line)" }}>
                  <Pill>{ApexConfig.backend ? "CONFIG BACKEND WIRED" : "CONFIG BACKEND NOT WIRED"}</Pill>
                  <Pill>{ApexPipeline.backend ? "PIPELINE BACKEND WIRED" : "PIPELINE BACKEND NOT WIRED"}</Pill>
                </div>
              </Panel>
              <Panel className="solid" title="Live Config Document" sub="Exactly what save() receives"
                right={<button className="btn ghost sm" onClick={() => { try { navigator.clipboard.writeText(JSON.stringify(ApexConfig.export(), null, 2)); toast && toast("Config JSON copied"); } catch { toast && toast("Copy failed"); } }}><Icon name="layers" size={12} />Copy JSON</button>}>
                <pre className="mono" style={{ margin: 0, fontSize: 9.5, lineHeight: 1.5, color: "var(--tx-1)", maxHeight: 300, overflow: "auto", whiteSpace: "pre-wrap" }}>{JSON.stringify(ApexConfig.export(), null, 2)}</pre>
                <div className="row gap8" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--line)" }}>
                  <button className="btn ghost sm" onClick={() => { ApexConfig.reset(); setWeights(Object.fromEntries(agents.map(a => [a.id, a.contribution]))); toast && toast("Config reset to defaults"); }}>Reset all settings</button>
                </div>
              </Panel>
            </div>
          )}

          {sec === "security" && (
            <Panel className="solid" title="Security & API" sub="Access & keys">
              <Row title="Account" desc={(user?.email || "you@fund.com") + " · " + (user?.firm || "Apex Capital")}>
                <button className="btn ghost sm" onClick={() => onSignOut && onSignOut()}><Icon name="x" size={12} />Sign out</button>
              </Row>
              <Row title="Two-factor authentication" desc="Required for order routing and withdrawals. Stored in config; enforcement needs your auth backend.">
                <Toggle on={cfg.security.twoFactor} set={() => ApexConfig.update({ security: { twoFactor: !cfg.security.twoFactor } })} />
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
