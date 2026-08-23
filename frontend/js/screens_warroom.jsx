/* ============================================================
   ApexTrade — War Room Mode (crisis/event bunker)
   No live macro event or agent debate is available until the
   Analyst Division and a real event feed are connected.
   ============================================================ */

function WarRoom({ agents, toast, goWorkspace, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  return (
    <div className="page warroom enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* status banner */}
      <div className="wr-banner">
        <div className="row gap12" style={{ alignItems: "center" }}>
          <span className="wr-pulse"><Icon name="war" size={20} /></span>
          <div>
            <div className="row gap8" style={{ alignItems: "baseline" }}><b style={{ fontSize: 16, letterSpacing: "0.04em" }}>WAR ROOM</b><span className="mono faint" style={{ fontSize: 11 }}>● NO ACTIVE EVENT</span></div>
            <div className="mono" style={{ fontSize: 11, color: "var(--tx-2)", marginTop: 2 }}>No macro event feed connected · agents not wired up</div>
          </div>
        </div>
        <div className="row gap20" style={{ alignItems: "center" }}>
          <button className="btn ghost sm" onClick={() => { toast && toast("Standing down from War Room"); goWorkspace && goWorkspace(); }}>Stand down</button>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="War Room" />

      <div className="grid" style={{ gridTemplateColumns: "1.1fr 1fr 1fr", alignItems: "start" }}>
        {/* Live debate */}
        <Panel className="solid wr-panel" title="Live Agent Debate" sub="Intelligence Briefing" right={<Pill>NOT CONNECTED</Pill>} style={{ minHeight: 0 }}>
          <EmptyState icon="war" text="No agent debate available — the Analyst Division is not connected to a backend or model yet." />
        </Panel>

        {/* Confidence shifts + market reactions */}
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid wr-panel" title="Real-Time Confidence" sub="By agent">
            {agents.map(a => (
              <div key={a.id} style={{ marginBottom: 12 }}>
                <div className="row between" style={{ marginBottom: 4 }}>
                  <span className="row gap6" style={{ fontSize: 11.5 }}><span style={{ color: a.hex, fontFamily: "monospace" }}>{a.glyph}</span>{a.name}</span>
                  <span className="mono faint" style={{ fontSize: 11 }}>—</span>
                </div>
                <div className="meter" style={{ height: 6 }}><i style={{ width: "0%", background: a.hex }} /></div>
              </div>
            ))}
          </Panel>
          <Panel className="solid wr-panel" title="Market Reactions" sub="Pre-decision" right={<Pill>NOT CONNECTED</Pill>}>
            <EmptyState sm icon="market" text="No market data feed connected." />
          </Panel>
        </div>

        {/* Scenario projections + CIO directive */}
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid wr-panel" title="Scenario Projections" sub="Branching outcomes">
            <EmptyState sm icon="scope" text="No scenario projections — Digital Twin engine is not connected." />
          </Panel>
          <Panel className="solid wr-panel" title="Apex CIO Directive" sub="Active" right={<Pill>NOT CONNECTED</Pill>}>
            <EmptyState sm icon="command" text="No directive — the Apex CIO is not connected to a backend or model yet." />
          </Panel>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { WarRoom });
