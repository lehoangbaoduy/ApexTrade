/* ============================================================
   ApexTrade — Post-Trade Auditor
   PRD §Trading Division: alpha decay · agent reliability ·
   rolling trade window · attribution · strategy effectiveness
   No trades have been audited yet — everything here is a
   placeholder until the Trading Division is connected.
   ============================================================ */

function PostTradeAuditor({ agents, toast, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* header */}
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx">
          <div className="crumb">Trading Division / Asynchronous Audit Layer</div>
          <h1>Post-Trade Auditor</h1>
        </div>
        <div className="row gap8">
          <span className="tag mono" style={{ fontSize: 9.5 }}>async · post-execution only</span>
          <Pill>NOT CONNECTED</Pill>
          <button className="btn primary sm" onClick={() => toast && toast("No trades to report yet")}><Icon name="shield" size={13} />Generate Report</button>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Audit" />

      {/* KPI strip */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(5, 1fr)" }}>
        <KpiTile label="Total Alpha"         value="—" foot="No trades audited"     ico="bolt"    />
        <KpiTile label="Avg Exec Score"      value="—" foot="Not connected"          ico="flow"    />
        <KpiTile label="Win Rate"            value="—" foot="Not connected"          ico="trend"   />
        <KpiTile label="Best Strategy"       value="—" foot="Not connected"          ico="layers"  />
        <KpiTile label="Highest Decay"       value="—" foot="Not connected"          ico="risk"    />
      </div>

      <div className="grid" style={{ gridTemplateColumns: "1.2fr 1fr", alignItems: "start" }}>
        {/* LEFT: trade list + attribution */}
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid" title="Trade Outcome Log" sub="No trades audited yet">
            <EmptyState text="No trades have been audited — connect the Trading Division to a backend to start tracking outcomes." />
          </Panel>
          <Panel className="solid" title="Attribution" sub="Not available">
            <EmptyState text="Not available." />
          </Panel>
        </div>

        {/* RIGHT: reliability + decay + effectiveness */}
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid" title="Agent Reliability Scores" sub="Not connected" bodyStyle={{ padding: 0 }}>
            <EmptyState text="No reliability data — no agents are connected to a backend or model yet." />
          </Panel>
          <Panel className="solid" title="Alpha Decay Model" sub="Not available">
            <EmptyState sm text="Not available." />
          </Panel>
          <Panel className="solid" title="Strategy Effectiveness" sub="Cross-section audit">
            <EmptyState sm text="Not available." />
          </Panel>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { PostTradeAuditor });
