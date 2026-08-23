/* ============================================================
   ApexTrade — Trading Division
   Strategy Architect · Trader · Trade Auditor · Trading Director
   No backend/model connected — trade construction, sizing and
   execution figures are placeholders until the CIO is wired up.
   ============================================================ */

function StrategyArchitect({ toast, goWorkspace }) {
  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx">
          <div className="crumb">Trading Division / Trade Construction Agent</div>
          <h1>Strategy Architect</h1>
        </div>
        <div className="row gap8">
          <span className="tag mono" style={{ fontSize: 9.5 }}>TRADE-01</span>
          <Pill>NOT CONNECTED</Pill>
          <button className="btn primary sm" onClick={() => goWorkspace && goWorkspace()}><Icon name="bolt" size={13} />CIO Workspace</button>
        </div>
      </div>

      <div style={{ border: "1px solid #9b74f533", borderRadius: 10, background: "rgba(155,116,245,0.04)", padding: "12px 16px" }}>
        <div className="row between">
          <div className="row gap10">
            <div style={{ width: 40, height: 40, borderRadius: 10, display: "grid", placeItems: "center",
              background: "#9b74f516", border: "1px solid #9b74f544", color: "#9b74f5", fontFamily: "monospace", fontSize: 20 }}>◆</div>
            <div>
              <div className="row gap8" style={{ marginBottom: 3 }}>
                <span style={{ fontSize: 14, fontWeight: 600 }}>Strategy Architect</span>
                <span className="tag" style={{ fontSize: 8.5 }}>TRADE-01</span>
                <Pill>NOT CONNECTED</Pill>
              </div>
              <div className="mono faint" style={{ fontSize: 10 }}>Trade construction · position sizing · risk management</div>
            </div>
          </div>
        </div>
        <div style={{ marginTop: 10 }}>
          <EmptyState sm text="No trade constructed — Strategy Architect is not connected to a backend or model yet." />
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "repeat(5,1fr)" }}>
        <KpiTile label="Instrument"    value="—" foot="Not connected" ico="market" />
        <KpiTile label="Position Size" value="—" foot="Not connected" ico="layers" />
        <KpiTile label="R/R Ratio"     value="—" foot="Not connected" ico="trend"  />
        <KpiTile label="Entry Premium" value="—" foot="Not connected" ico="flow"   />
        <KpiTile label="Max Risk"      value="—" foot="Not connected" ico="risk"   />
      </div>

      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "start" }}>
        <Panel className="solid" title="Trade Construction Log" sub="Not connected">
          <EmptyState text="No construction steps yet." />
        </Panel>
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid" title="Position Sizing Grid" sub="Conviction → allocation framework">
            <EmptyState sm text="Not available." />
          </Panel>
          <Panel className="solid" title="Risk / Reward Analysis" sub="Not connected">
            <EmptyState sm text="Not available." />
          </Panel>
          <Panel className="solid" title="Agent Inputs Used" sub="Construction data sources">
            <EmptyState sm text="Not available." />
          </Panel>
        </div>
      </div>
    </div>
  );
}

/* ---- Trading Division Central overview ---- */
function TradingDivisionCentral({ toast, goWorkspace }) {
  const arch  = STRATEGY_ARCHITECT_AGENT;
  const audit = TRADE_AUDITOR_AGENT;
  const tdir  = typeof TRADING_DIRECTOR_AGENT !== "undefined" ? TRADING_DIRECTOR_AGENT : CIO_LEADER;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(5,1fr)" }}>
        <KpiTile label="CIO Conviction"  value="—" foot="Not connected" ico="command" />
        <KpiTile label="Trade Status"    value="—" foot="Not connected" ico="bolt"    />
        <KpiTile label="Position Size"   value="—" foot="Not connected" ico="layers"  />
        <KpiTile label="Expected Return" value="—" foot="Not connected" ico="trend"   />
        <KpiTile label="Auditor WR"      value="—" foot="Not connected" ico="backtest"/>
      </div>

      <div style={{ border: "1px solid rgba(124,92,191,0.35)", borderRadius: 12, background: "rgba(124,92,191,0.04)", padding: "14px 18px" }}>
        <div className="row between" style={{ marginBottom: 12 }}>
          <div className="row gap12">
            <div style={{ width: 44, height: 44, borderRadius: 11, display: "grid", placeItems: "center",
              background: "rgba(124,92,191,0.16)", border: "1px solid rgba(124,92,191,0.44)", color: "#7c5cbf", fontFamily: "monospace", fontSize: 22 }}>
              {tdir.glyph}
            </div>
            <div>
              <div className="row gap8" style={{ marginBottom: 4 }}>
                <span style={{ fontSize: 15, fontWeight: 600 }}>{tdir.name}</span>
                <span className="tag" style={{ fontSize: 9 }}>{tdir.codename}</span>
                <Pill>NOT CONNECTED</Pill>
              </div>
              <div className="mono faint" style={{ fontSize: 10 }}>{tdir.role}</div>
            </div>
          </div>
          <RadialGauge value={tdir.confidence} size={62} label="Conviction" color="#7c5cbf" thick={6} />
        </div>
        <EmptyState sm text="No decision available — the Apex CIO is not connected to a backend or model yet." />
      </div>

      {/* Strategy Architect + Trade Auditor side by side */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 14 }}>
        {[arch, audit].map(a => (
          <div key={a.id} style={{ border: "1px solid " + a.hex + "2a", borderRadius: 12, background: a.hex + "05", overflow: "hidden" }}>
            <div style={{ padding: "14px 16px" }}>
              <div className="row between" style={{ marginBottom: 10 }}>
                <div className="row gap10">
                  <div style={{ width: 38, height: 38, borderRadius: 10, display: "grid", placeItems: "center",
                    background: a.hex + "16", border: "1px solid " + a.hex + "44", color: a.hex, fontFamily: "monospace", fontSize: 18 }}>{a.glyph}</div>
                  <div>
                    <div className="row gap6" style={{ marginBottom: 2 }}>
                      <span style={{ fontSize: 13, fontWeight: 600 }}>{a.name}</span>
                      <span className="tag" style={{ fontSize: 8.5 }}>{a.codename}</span>
                    </div>
                    <div className="mono faint" style={{ fontSize: 9.5 }}>{a.role}</div>
                  </div>
                </div>
                <RadialGauge value={a.confidence} size={50} label="Conf" color={a.hex} thick={5} />
              </div>
              <EmptyState sm text="Not connected to a backend or model yet." />
            </div>
          </div>
        ))}
      </div>

      {/* Decision Pipeline */}
      <Panel className="solid" title="Decision Pipeline" sub="5-stage flow · structural">
        <div className="row" style={{ gap: 0, alignItems: "flex-start" }}>
          {FLOW_STAGES.map((s, i) => (
            <React.Fragment key={i}>
              <div style={{ flex: 1, textAlign: "center" }}>
                <div style={{ width: 32, height: 32, borderRadius: 8, display: "grid", placeItems: "center", margin: "0 auto 6px",
                  background: "var(--bg-2)", border: "1px solid var(--line)", color: "var(--tx-2)" }}>
                  <span className="mono" style={{ fontSize: 10, fontWeight: 700 }}>{i + 1}</span>
                </div>
                <div style={{ fontSize: 10.5, color: "var(--tx-1)", marginBottom: 2, lineHeight: 1.3 }}>{s.k}</div>
                <div className="mono faint" style={{ fontSize: 8, lineHeight: 1.3 }}>{s.sub}</div>
              </div>
              {i < FLOW_STAGES.length - 1 && (
                <div style={{ width: 22, display: "flex", alignItems: "flex-start", paddingTop: 14, flexShrink: 0 }}>
                  <div style={{ height: 1, width: "100%", background: "var(--line)" }} />
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </Panel>
    </div>
  );
}

/* ---- Trading Division Hub ---- */
function TradingDivisionHub({ toast, goWorkspace, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [tab, setTab] = useState("central");
  const tabs = [
    { id: "central",  label: "Division Central",    glyph: "◈", hex: "#7c5cbf" },
    { id: "director", label: "Trading Director",    glyph: "◬", hex: "#8a5cf5" },
    { id: "trader",   label: "Trader Agent",        glyph: "◎", hex: "#c87df7" },
    { id: "strategy", label: "Strategy Architect",  glyph: "◆", hex: "#9b74f5" },
    { id: "audit",    label: "Post-Trade Auditor",  glyph: "◧", hex: "#b899f7" },
  ];
  const genericAgentPage = (ag) => (
    <div className="col" style={{ gap: 14 }}>
      <div style={{ border: "1px solid " + ag.hex + "30", borderRadius: 12, background: ag.hex + "08", padding: "14px 18px" }}>
        <div className="row between" style={{ marginBottom: 12 }}>
          <div className="row gap12">
            <div style={{ width: 44, height: 44, borderRadius: 11, display: "grid", placeItems: "center",
              background: ag.hex + "20", border: "1px solid " + ag.hex + "44", color: ag.hex, fontFamily: "monospace", fontSize: 22 }}>{ag.glyph}</div>
            <div>
              <div className="row gap8" style={{ marginBottom: 4 }}>
                <span style={{ fontSize: 15, fontWeight: 600 }}>{ag.name}</span>
                <span className="tag" style={{ fontSize: 9 }}>{ag.codename}</span>
                <Pill>NOT CONNECTED</Pill>
              </div>
              <div className="mono faint" style={{ fontSize: 10 }}>{ag.role}</div>
            </div>
          </div>
          <RadialGauge value={ag.confidence} size={62} label="Confidence" color={ag.hex} thick={6} />
        </div>
        <EmptyState sm text="Not connected to a backend or model yet." />
      </div>
    </div>
  );
  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx">
          <div className="crumb">Trading Division / CIO Decision Environment</div>
          <h1>Trading Division</h1>
        </div>
        <div className="row gap8">
          <Pill>NOT CONNECTED</Pill>
          <button className="btn primary sm" onClick={() => goWorkspace && goWorkspace()}>
            <Icon name="command" size={13} />CIO Workspace
          </button>
        </div>
      </div>
      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Trading Division" />
      <div className="row gap8">
        {tabs.map(t => (
          <button key={t.id} onClick={() => setTab(t.id)} className="row gap6"
            style={{ padding: "7px 14px", borderRadius: 8, cursor: "pointer", fontFamily: "var(--sans)", fontSize: 12.5,
              border: "1px solid " + (t.id === tab ? t.hex + "55" : "var(--line)"),
              background: t.id === tab ? t.hex + "10" : "var(--bg-2)",
              color: t.id === tab ? "var(--tx-0)" : "var(--tx-2)" }}>
            <span style={{ color: t.hex, fontFamily: "monospace" }}>{t.glyph}</span>
            {t.label}
          </button>
        ))}
      </div>
      {tab === "central"  && <TradingDivisionCentral toast={toast} goWorkspace={goWorkspace} />}
      {tab === "director" && genericAgentPage(typeof TRADING_DIRECTOR_AGENT !== "undefined" ? TRADING_DIRECTOR_AGENT : CIO_LEADER)}
      {tab === "trader"   && genericAgentPage(typeof TRADER_AGENT !== "undefined" ? TRADER_AGENT : STRATEGY_ARCHITECT_AGENT)}
      {tab === "strategy" && <StrategyArchitect toast={toast} goWorkspace={goWorkspace} />}
      {tab === "audit"    && <PostTradeAuditor agents={typeof ALL_AGENTS !== "undefined" ? ALL_AGENTS : []} toast={toast} />}
    </div>
  );
}

Object.assign(window, { StrategyArchitect, TradingDivisionHub });
