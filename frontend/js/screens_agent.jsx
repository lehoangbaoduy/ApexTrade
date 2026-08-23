/* ============================================================
   ApexTrade — Specialist Agent Workspaces (shell + News + Tech Analyst)
   No backend/model is connected yet — outputs, feeds and health
   telemetry are placeholders until a real agent is wired up.
   ============================================================ */

function AgentHero({ agent, onRename, goWorkspace }) {
  const [editing, setEditing] = useState(false);
  const ok = agent.health?.status === "Online";
  return (
    <Panel className="solid" noBody>
      <div className="row between" style={{ padding: "15px 18px", flexWrap: "wrap", gap: 14 }}>
        <div className="row gap16">
          <div style={{ width: 52, height: 52, borderRadius: 13, display: "grid", placeItems: "center", background: agent.hex + "14", border: "1px solid " + agent.hex + "44", color: agent.hex, fontSize: 24, fontFamily: "monospace" }}>{agent.glyph}</div>
          <div>
            <div className="row gap8">
              {editing ? (
                <input autoFocus defaultValue={agent.name} style={{ width: 120, background: "var(--bg-2)", border: "1px solid var(--line-cyan)", borderRadius: 5, color: "var(--tx-0)", fontSize: 19, fontWeight: 600, padding: "0 6px", fontFamily: "var(--sans)" }}
                  onBlur={e => { onRename(agent.id, e.target.value || agent.name); setEditing(false); }}
                  onKeyDown={e => { if (e.key === "Enter") { onRename(agent.id, e.target.value || agent.name); setEditing(false); } }} />
              ) : <h1 style={{ margin: 0, fontSize: 21 }}>{agent.name}</h1>}
              <button className="iconbtn" onClick={() => setEditing(true)} title="Rename agent"><Icon name="edit" size={13} /></button>
              <span className="tag">{agent.codename}</span>
              <Pill tone={ok ? "up" : ""} live={ok}>{(agent.health?.status || "Not Connected").toUpperCase()}</Pill>
            </div>
            <div className="mono faint" style={{ fontSize: 11, marginTop: 4 }}>{agent.role} · configured to feed <b style={{ color: agent.hex }}>{agent.contribution}%</b> to Apex CIO · {agent.health?.signalsToday == null ? "—" : agent.health.signalsToday} signals today</div>
          </div>
        </div>
        <div className="row gap20">
          <RadialGauge value={agent.confidence} size={66} label="Confidence" color={agent.hex} thick={6} />
          <div className="row gap8" style={{ alignSelf: "center" }}>
            <button className="btn sm ghost"><Icon name="layers" size={12} />Clone</button>
            <button className="btn sm ghost"><Icon name="backtest" size={12} />Shadow</button>
            <button className="btn primary sm" onClick={goWorkspace}><Icon name="command" size={12} />Send to CIO</button>
          </div>
        </div>
      </div>
      {/* output scores strip */}
      {agent.outputs && agent.outputs.length > 0 ? (
        <div className="row" style={{ borderTop: "1px solid var(--line)" }}>
          {agent.outputs.map((o, i) => (
            <div key={i} style={{ flex: 1, padding: "11px 16px", borderRight: i < agent.outputs.length - 1 ? "1px solid var(--line)" : "none" }}>
              <div className="lbl mono" style={{ fontSize: 8.5, letterSpacing: "0.1em", color: "var(--tx-2)", marginBottom: 5 }}>{o.name.toUpperCase()}</div>
              <div className="row between" style={{ alignItems: "baseline" }}>
                <span className="mono" style={{ fontSize: 16, fontWeight: 500, color: o.state === "bull" ? "var(--up)" : o.state === "bear" ? "var(--down)" : o.state === "warn" ? "var(--warn)" : "var(--tx-0)" }}>{o.value}</span>
                <Signal state={o.state} />
              </div>
              <div className="meter" style={{ marginTop: 6, height: 4 }}><i style={{ width: o.pct + "%", background: o.state === "bull" ? "var(--up)" : o.state === "warn" ? "var(--warn)" : o.state === "bear" ? "var(--down)" : agent.hex }} /></div>
            </div>
          ))}
        </div>
      ) : (
        <div style={{ borderTop: "1px solid var(--line)" }}>
          <EmptyState sm text={`No live outputs — ${agent.name} is not connected to a backend or model yet.`} />
        </div>
      )}
    </Panel>
  );
}

function AgentTabs({ agents, openId, setOpenId, goWorkspace }) {
  return (
    <div className="row between" style={{ flexWrap: "wrap", gap: 10 }}>
      <div>
        <div className="crumb">Intelligence Agents / Specialist Workspace</div>
        <div className="row gap8" style={{ marginTop: 6 }}>
          {agents.map(a => (
            <button key={a.id} onClick={() => setOpenId(a.id)} className="row gap6" style={{
              padding: "6px 12px", borderRadius: 8, cursor: "pointer", fontFamily: "var(--sans)", fontSize: 12.5,
              border: "1px solid " + (a.id === openId ? a.hex + "66" : "var(--line)"),
              background: a.id === openId ? a.hex + "12" : "var(--bg-2)", color: a.id === openId ? "var(--tx-0)" : "var(--tx-2)" }}>
              <span style={{ color: a.hex, fontFamily: "monospace" }}>{a.glyph}</span>{a.name}
            </button>
          ))}
        </div>
      </div>
      <button className="btn sm ghost" onClick={goWorkspace} style={{ alignSelf: "flex-end" }}><Icon name="command" size={12} />Apex CIO Workspace</button>
    </div>
  );
}

/* ---------- shared mini widgets ---------- */
function FeedRow({ left, right, children, color, last }) {
  return <div style={{ padding: "10px 14px", borderBottom: last ? "none" : "1px solid var(--line)" }}>{children}</div>;
}
function HeatTile({ label, val, intensity, dir }) {
  const col = dir > 0 ? "43,217,142" : "255,90,82";
  return (
    <div style={{ padding: "9px 10px", borderRadius: 7, background: `rgba(${col},${0.07 + intensity * 0.22})`, border: `1px solid rgba(${col},0.25)` }}>
      <div className="mono" style={{ fontSize: 11, fontWeight: 600, color: "var(--tx-0)" }}>{label}</div>
      <div className="mono" style={{ fontSize: 11, color: dir > 0 ? "var(--up)" : "var(--down)" }}>{val}</div>
    </div>
  );
}

/* ============================================================
   NEWS ANALYST — News Momentum Intelligence Terminal
   ============================================================ */
function NewsWorkspace({ agent }) {
  return (
    <div className="grid" style={{ gridTemplateColumns: "1.5fr 1fr", alignItems: "start" }}>
      <Panel className="solid" title="Live News Intelligence" sub="Ranked by impact" right={<Pill>NOT CONNECTED</Pill>} bodyStyle={{ padding: 0 }}>
        <EmptyState text="No live news feed connected." />
      </Panel>

      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Sentiment Acceleration" sub="60-min">
          <EmptyState sm icon="trend" text="Not available." />
        </Panel>
        <Panel className="solid" title="Event Clusters" sub="Detected">
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="Analyst Actions" sub="Today">
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="SEC Filing Monitor" sub="Live">
          <EmptyState sm text="Not available." />
        </Panel>
      </div>
    </div>
  );
}

/* ============================================================
   TECH ANALYST — Technical Analysis Workstation
   (chart uses simulated market data; pattern/AI reads are not
   available until the agent is connected to a backend/model)
   ============================================================ */
function TechWorkspace({ agent }) {
  const candles = useMemo(() => genCandles(160, 23, 184, 0.016), []);
  const lo = Math.min(...candles.map(d => d.l)), hi = Math.max(...candles.map(d => d.h)), rng = hi - lo;
  const layers = { zones: [{ from: lo + rng * 0.06, to: lo + rng * 0.15, color: "#5aa0ff", label: "SUPPORT" }, { from: hi - rng * 0.14, to: hi - rng * 0.04, color: "#5aa0ff", label: "RESISTANCE" }], hlines: [], markers: [] };
  return (
    <div className="grid" style={{ gridTemplateColumns: "1fr 320px", alignItems: "start" }}>
      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Multi-Timeframe" sub="Simulated chart data" right={<div className="seg"><button>1m</button><button className="on">5m</button><button>1H</button><button>1D</button></div>} bodyStyle={{ padding: 0 }}>
          <div style={{ height: 300 }}><CandleChart candles={candles} type="candles" emas={[{ period: 20, color: "#5aa0ff" }, { period: 50, color: "#f0a830" }]} layers={layers} showVol accent={agent.hex} /></div>
        </Panel>
        <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 14 }}>
          <Panel className="solid" title="Multi-Timeframe Trend" sub="Confluence">
            <EmptyState sm text="Not available." />
          </Panel>
          <Panel className="solid" title="Pattern Recognition" sub="Detected">
            <EmptyState sm text="Not available." />
          </Panel>
        </div>
      </div>
      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Indicator Dashboard" sub="Live">
          {agent.indicators && agent.indicators.length > 0
            ? agent.indicators.map((ind, i) => (
              <div key={i} className="row between" style={{ padding: "6px 0", borderBottom: i < agent.indicators.length - 1 ? "1px solid var(--line)" : "none" }}>
                <span style={{ fontSize: 11.5 }}>{ind.k} <span className="faint mono" style={{ fontSize: 9.5 }}>{ind.v}</span></span>
                <Signal state={ind.s} />
              </div>
            ))
            : <EmptyState sm text="Not available." />}
        </Panel>
        <Panel className="solid" title="Breakout Scanner" sub="Active" right={<Pill>NOT CONNECTED</Pill>} bodyStyle={{ padding: 0 }}>
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="Relative Strength" sub="vs SPY">
          <EmptyState sm text="Not available." />
        </Panel>
      </div>
    </div>
  );
}

Object.assign(window, { AgentHero, AgentTabs, FeedRow, HeatTile, AlphaWorkspace: NewsWorkspace, SigmaWorkspace: TechWorkspace, NewsWorkspace, TechWorkspace });
