/* ============================================================
   ApexTrade — Risk Division
   Central overview · Risk Director · 6 individual agent pages
   No backend/model connected — all figures are placeholders.
   ============================================================ */

function RiskAgentCard({ agent, onClick }) {
  const col = agent.hex;
  const ok  = agent.health?.status === "Online";
  return (
    <div onClick={onClick} style={{ border: "1px solid " + col + "28", borderRadius: 10, background: col + "04",
      cursor: "pointer", transition: "border-color .2s", overflow: "hidden" }}>
      <div style={{ padding: "12px 14px" }}>
        <div className="row between" style={{ marginBottom: 8 }}>
          <div className="row gap9">
            <div style={{ width: 32, height: 32, borderRadius: 8, display: "grid", placeItems: "center", flex: "none",
              background: col + "16", border: "1px solid " + col + "44", color: col, fontFamily: "monospace", fontSize: 14 }}>{agent.glyph}</div>
            <div>
              <div className="row gap6" style={{ marginBottom: 2 }}>
                <span style={{ fontSize: 12, fontWeight: 600 }}>{agent.name}</span>
                <span className="tag" style={{ fontSize: 8 }}>{agent.codename}</span>
                <i style={{ width: 5, height: 5, borderRadius: 5, flex: "none",
                  background: ok ? "var(--up)" : "var(--tx-3)" }} />
              </div>
              <div className="mono faint" style={{ fontSize: 9 }}>{agent.role}</div>
            </div>
          </div>
          <span className="mono faint" style={{ fontSize: 18, fontWeight: 600 }}>{agent.confidence == null ? "—" : agent.confidence + "%"}</span>
        </div>
        <div style={{ padding: "6px 8px", borderRadius: 5, background: "var(--bg-2)" }}>
          <span style={{ fontSize: 9.5, color: "var(--tx-2)", lineHeight: 1.4 }}>{agent.synthesis || "Not connected to a backend or model yet."}</span>
        </div>
      </div>
      <div style={{ padding: "5px 14px", borderTop: "1px solid " + col + "20", display: "flex", gap: 10 }}>
        <span className="mono faint" style={{ fontSize: 8.5 }}>{agent.health?.status || "Not Connected"}</span>
        <span className="mono" style={{ fontSize: 8.5, color: col, marginLeft: "auto" }}>view →</span>
      </div>
    </div>
  );
}

function RiskDivisionCentral({ toast, onSelectTab, riskPolicy }) {
  const dir = RISK_DIRECTOR_AGENT;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(6,1fr)" }}>
        <KpiTile label="Value at Risk"    value="—" foot="Not connected" ico="risk"    />
        <KpiTile label="Active Breaches"  value="—" foot="Not connected" ico="alert"   />
        <KpiTile label="DIS Score"        value="—" foot="Not connected" ico="shield"  />
        <KpiTile label="Portfolio Beta"   value="—" foot="Not connected" ico="trend"   />
        <KpiTile label="Rules Passing"    value="—" foot="Not connected" ico="check"   />
        <KpiTile label="Risk Decision"    value="—" foot="Not connected" ico="command" />
      </div>

      {riskPolicy && (
        <Panel className="solid" title="Configured Risk Policy" sub="Set in Settings → Risk Policy — real limits, applied once positions are measured">
          <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)", gap: 10 }}>
            <Stat label="Max position size" value={riskPolicy.maxPos + "% NAV"} sm accent="var(--cyan-2)" />
            <Stat label="Net gamma band" value={"±" + riskPolicy.maxGamma} sm accent="var(--cyan-2)" />
            <Stat label="Daily loss stop" value={riskPolicy.dailyStop + "%"} sm accent="var(--cyan-2)" />
            <Stat label="Max concurrent names" value={riskPolicy.maxNames} sm accent="var(--cyan-2)" />
          </div>
          <div className="row gap12" style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
            <span className="faint" style={{ fontSize: 10.5 }}>Auto-hedge on breach: <b style={{ color: riskPolicy.autoHedge ? "var(--up)" : "var(--tx-2)" }}>{riskPolicy.autoHedge ? "On" : "Off"}</b></span>
            <span className="faint" style={{ fontSize: 10.5 }}>Flatten before CPI/FOMC: <b style={{ color: riskPolicy.flatCPI ? "var(--up)" : "var(--tx-2)" }}>{riskPolicy.flatCPI ? "On" : "Off"}</b></span>
          </div>
        </Panel>
      )}

      {/* Risk Director card */}
      <div style={{ border: "1px solid rgba(245,176,35,0.3)", borderRadius: 12, background: "rgba(245,176,35,0.04)", padding: "14px 18px" }}>
        <div className="row between" style={{ marginBottom: 12 }}>
          <div className="row gap12">
            <div style={{ width: 44, height: 44, borderRadius: 11, display: "grid", placeItems: "center",
              background: "rgba(245,176,35,0.16)", border: "1px solid rgba(245,176,35,0.44)", color: "#f5b023", fontFamily: "monospace", fontSize: 22 }}>{dir.glyph}</div>
            <div>
              <div className="row gap8" style={{ marginBottom: 4 }}>
                <span style={{ fontSize: 15, fontWeight: 600 }}>{dir.name}</span>
                <span className="tag" style={{ fontSize: 9 }}>{dir.codename}</span>
                <Pill>NOT CONNECTED</Pill>
              </div>
              <div className="mono faint" style={{ fontSize: 10 }}>{dir.role}</div>
            </div>
          </div>
          <RadialGauge value={dir.confidence} size={62} label="Confidence" color="#f5b023" thick={6} />
        </div>
        <EmptyState sm text="No synthesis available — Risk Director is not connected to a backend or model yet." />
      </div>

      {/* 6 agent cards */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(3,1fr)", gap: 12 }}>
        {RISK_AGENTS.map(a => (
          <RiskAgentCard key={a.id} agent={a} onClick={() => onSelectTab(a.id)} />
        ))}
      </div>

      <Panel className="solid" title="Approval Conditions" sub="Risk Director">
        <EmptyState text="No approval conditions — Risk Director is not connected to a backend or model yet." />
      </Panel>
    </div>
  );
}

function RiskAgentDetailPage({ agentId }) {
  const agent = RISK_AGENTS.find(a => a.id === agentId) || RISK_AGENTS[0];
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Confidence" value={agent.confidence == null ? "—" : agent.confidence + "%"} foot="Not connected" ico="risk" />
        <KpiTile label="Status" value={agent.health?.status || "Not Connected"} foot={agent.role} ico="shield" />
        <KpiTile label="Signals Today" value="—" foot="Not connected" ico="flow" />
        <KpiTile label="Calibration" value="—" foot="Not connected" ico="check" />
      </div>
      <Panel className="solid" title={agent.name} sub={agent.role}>
        <EmptyState text={`Not available — ${agent.name} is not connected to a backend or model yet.`} />
      </Panel>
    </div>
  );
}

function CompliancePage() {
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Rules Passing" value="—" foot="Not connected" ico="check" />
        <KpiTile label="Hard Breaches" value="—" foot="Not connected" ico="shield" />
        <KpiTile label="Soft Breaches" value="—" foot="Not connected" ico="alert" />
        <KpiTile label="Risk Score"    value="—" foot="Not connected" ico="flow" />
      </div>
      <Panel className="solid" title="Guardrail Rulebook" sub="Not connected">
        <EmptyState text="No rules to evaluate — Compliance & Guardrail agent is not connected to a backend or model yet." />
      </Panel>
    </div>
  );
}

function CorrelationShieldPageFull() {
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="DIS Score"     value="—" foot="Not connected" ico="shield" />
        <KpiTile label="Top Cluster"   value="—" foot="Not connected" ico="layers" />
        <KpiTile label="Stress Loss"   value="—" foot="Not connected" ico="risk"   />
        <KpiTile label="Amplification" value="—" foot="Not connected" ico="trend"  />
      </div>
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <Panel className="solid" title="Correlation Matrix" sub="Not connected">
          <EmptyState text="No correlation data — Correlation Shield is not connected to a backend or model yet." />
        </Panel>
        <Panel className="solid" title="Cluster Analysis" sub="Not connected">
          <EmptyState text="Not available." />
        </Panel>
      </div>
    </div>
  );
}

/* ── Risk Division Hub ── */
function RiskDivisionHub({ agents, toast, riskPolicy, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [tab, setTab] = useState("central");
  const tabs = [
    { id: "central",        label: "Division Central",    glyph: "⬢", hex: "#f5b023" },
    { id: "pos_risk",       label: "Position Risk",       glyph: "▸", hex: "#f5a030" },
    { id: "port_risk",      label: "Portfolio Risk",      glyph: "▹", hex: "#f0b840" },
    { id: "event_risk",     label: "Event Risk",          glyph: "◇", hex: "#e88c18" },
    { id: "opts_risk",      label: "Options Risk",        glyph: "⬦", hex: "#f5c050" },
    { id: "compliance",     label: "Compliance",          glyph: "▪", hex: "#e07820" },
    { id: "corr_shield_ag", label: "Correlation Shield",  glyph: "◫", hex: "#f5d465" },
  ];
  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx">
          <div className="crumb">Risk Division / Institutional Risk Management</div>
          <h1>Risk Division</h1>
        </div>
        <div className="row gap8">
          <Pill>NOT CONNECTED</Pill>
          <button className="btn primary sm" onClick={() => toast && toast("Nothing to report yet")}><Icon name="shield" size={13} />Risk Report</button>
        </div>
      </div>
      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Risk Division" note="Risk holds veto authority in the pipeline" />
      <div className="row wrap" style={{ gap: 6 }}>
        {tabs.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)} className="row gap6"
            style={{ padding: "6px 12px", borderRadius: 8, cursor: "pointer", fontFamily: "var(--sans)", fontSize: 12,
              border: "1px solid " + (t.id === tab ? t.hex + "55" : "var(--line)"),
              background: t.id === tab ? t.hex + "10" : "var(--bg-2)",
              color: t.id === tab ? "var(--tx-0)" : "var(--tx-2)" }}>
            <span style={{ color: t.hex, fontFamily: "monospace" }}>{t.glyph}</span>
            {t.label}
          </button>
        ))}
      </div>
      {tab === "central"        && <RiskDivisionCentral toast={toast} onSelectTab={id => setTab(id)} riskPolicy={riskPolicy} />}
      {tab === "pos_risk"       && <RiskAgentDetailPage agentId="pos_risk" />}
      {tab === "port_risk"      && <RiskAgentDetailPage agentId="port_risk" />}
      {tab === "event_risk"     && <RiskAgentDetailPage agentId="event_risk" />}
      {tab === "opts_risk"      && <RiskAgentDetailPage agentId="opts_risk" />}
      {tab === "compliance"     && <CompliancePage />}
      {tab === "corr_shield_ag" && <CorrelationShieldPageFull />}
    </div>
  );
}

Object.assign(window, {
  RiskDivisionHub,
  CorrelationShieldPanel: CorrelationShieldPageFull,
  RiskCenter: RiskDivisionHub,
  AlertCenter: typeof AlertCenter !== "undefined" ? AlertCenter : () => null,
});
