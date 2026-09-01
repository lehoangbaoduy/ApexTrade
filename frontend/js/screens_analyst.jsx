/* ============================================================
   ApexTrade — Analyst Division Hub
   Central overview · per-agent workspaces as tabs · director synthesis
   No backend/model connected yet.
   ============================================================ */

function GenericAnalystWorkspace({ agent }) {
  return (
    <div className="col" style={{ gap: 14 }}>
      {agent.outputs && agent.outputs.length > 0 ? (
        <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
          {agent.outputs.map((o, i) => (
            <div key={i} className="panel solid" style={{ padding: "12px 14px" }}>
              <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 6, letterSpacing: "0.1em" }}>{o.name.toUpperCase()}</div>
              <div className="mono" style={{ fontSize: 22, fontWeight: 500,
                color: o.state === "bull" ? "var(--up)" : o.state === "warn" ? "var(--warn)" : o.state === "bear" ? "var(--down)" : agent.hex }}>{o.value}</div>
            </div>
          ))}
        </div>
      ) : <div className="panel solid"><EmptyState text={`No live outputs — ${agent.name} is not connected to a backend or model yet.`} /></div>}
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "start" }}>
        <Panel className="solid" title="Signal Breakdown" sub={agent.codename + " · live analysis"}>
          {agent.indicators && agent.indicators.length > 0 ? agent.indicators.map((ind, i, arr) => (
            <div key={i} style={{ marginBottom: 10, paddingBottom: 10, borderBottom: i < arr.length - 1 ? "1px solid var(--line)" : "none" }}>
              <div className="row between" style={{ marginBottom: 4 }}>
                <span style={{ fontSize: 12 }}>{ind.k}</span>
                <span className="mono" style={{ fontSize: 11, color: ind.s === "bull" ? "var(--up)" : ind.s === "warn" ? "var(--warn)" : ind.s === "bear" ? "var(--down)" : agent.hex }}>{ind.v}</span>
              </div>
              <div className="meter"><i style={{ width: ind.w + "%", background: ind.s === "bull" ? "var(--up)" : ind.s === "warn" ? "var(--warn)" : ind.s === "bear" ? "var(--down)" : agent.hex }} /></div>
            </div>
          )) : <EmptyState sm text="Not available." />}
        </Panel>
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid" title="Agent Synthesis" sub="Current analysis">
            {agent.synthesis ? (
              <div className="row gap8" style={{ alignItems: "flex-start" }}>
                <Icon name="copilot" size={12} className="cyan-c" style={{ flex: "none", marginTop: 1 }} />
                <span style={{ fontSize: 11.5, color: "var(--tx-1)", lineHeight: 1.55 }}>{agent.synthesis}</span>
              </div>
            ) : <EmptyState sm text="Not available — agent not connected to a backend or model yet." />}
          </Panel>
          <Panel className="solid" title="Agent Health" sub={agent.codename}>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: "10px 14px" }}>
              <Stat label="Uptime"        value={agent.health?.uptime == null ? "—" : agent.health.uptime + "%"}    sm />
              <Stat label="Latency"       value={agent.health?.latency == null ? "—" : agent.health.latency + "ms"}  sm />
              <Stat label="Signals/Day"   value={agent.health?.signalsToday == null ? "—" : agent.health.signalsToday}    sm />
              <Stat label="Calibration"   value={agent.health?.calib == null ? "—" : agent.health.calib}           sm />
            </div>
            <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
              <div className="row between">
                <span className="faint" style={{ fontSize: 11 }}>Confidence</span>
                <span className="mono faint" style={{ fontSize: 13 }}>{agent.confidence == null ? "—" : agent.confidence + "%"}</span>
              </div>
              <div className="meter" style={{ marginTop: 6 }}><i style={{ width: (agent.confidence || 0) + "%", background: agent.hex }} /></div>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function AgentOverviewCard({ agent, onOpen }) {
  const ok = agent.health?.status === "Online";
  const degraded = agent.health?.status === "Degraded";
  return (
    <div onClick={onOpen} style={{ border: "1px solid " + agent.hex + "28", borderRadius: 10, cursor: "pointer",
      background: agent.hex + "04", overflow: "hidden", transition: "border-color .2s" }}>
      <div style={{ padding: "12px 14px" }}>
        <div className="row between" style={{ marginBottom: 8 }}>
          <div className="row gap10">
            <div style={{ width: 34, height: 34, borderRadius: 9, display: "grid", placeItems: "center", flex: "none",
              background: agent.hex + "16", border: "1px solid " + agent.hex + "44",
              color: agent.hex, fontFamily: "monospace", fontSize: 17 }}>{agent.glyph}</div>
            <div>
              <div className="row gap6" style={{ marginBottom: 2 }}>
                <span style={{ fontSize: 13, fontWeight: 600 }}>{agent.name}</span>
                <span className="tag" style={{ fontSize: 8.5 }}>{agent.codename}</span>
                <i style={{ width: 5, height: 5, borderRadius: 5, flex: "none",
                  background: ok ? "var(--up)" : degraded ? "var(--warn)" : "var(--tx-3)" }} />
              </div>
              <div className="mono faint" style={{ fontSize: 9.5 }}>{agent.role}</div>
            </div>
          </div>
          <span className="mono faint" style={{ fontSize: 18, fontWeight: 600 }}>{agent.confidence == null ? "—" : agent.confidence + "%"}</span>
        </div>
        <div style={{ padding: "7px 10px", borderRadius: 6, background: "var(--bg-2)", marginBottom: 8 }}>
          <div className="row gap6" style={{ alignItems: "flex-start" }}>
            <Icon name="copilot" size={11} className="faint" style={{ flex: "none", marginTop: 1 }} />
            <span style={{ fontSize: 10.5, color: "var(--tx-2)", lineHeight: 1.45 }}>{agent.synthesis || "Not connected to a backend or model yet."}</span>
          </div>
        </div>
        {agent.outputs && agent.outputs.length > 0 && (
          <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)", gap: 4 }}>
            {agent.outputs.map((o, i) => (
              <div key={i} style={{ textAlign: "center", padding: "4px 3px", background: "var(--bg-2)", borderRadius: 4 }}>
                <div className="mono" style={{ fontSize: 10, fontWeight: 600,
                  color: o.state === "bull" ? "var(--up)" : o.state === "bear" ? "var(--down)" : o.state === "warn" ? "var(--warn)" : "var(--tx-0)" }}>{o.value}</div>
                <div className="lbl mono" style={{ fontSize: 7, color: "var(--tx-2)", lineHeight: 1.2 }}>{o.name.toUpperCase()}</div>
              </div>
            ))}
          </div>
        )}
      </div>
      <div style={{ padding: "6px 14px", borderTop: "1px solid " + agent.hex + "20", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", gap: 10, fontFamily: "var(--mono)", fontSize: 9, color: degraded ? "var(--warn)" : "var(--tx-2)" }}>
          <span>{agent.health?.status || "Not Connected"}</span>
        </div>
        <span className="mono faint" style={{ fontSize: 9 }}>open workspace →</span>
      </div>
    </div>
  );
}

function AnalystDivisionOverview({ agents, goWorkspace }) {
  const dir = ANALYST_DIRECTOR;
  const list = typeof ANALYST_AGENTS !== "undefined" ? ANALYST_AGENTS : agents;
  return (
    <div className="col" style={{ gap: 14 }}>
      {/* KPI strip */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Team Conviction" value="—" foot="Not connected" ico="agents" />
        <KpiTile label="Alignment"       value={"— / " + list.length} foot="no live signal" ico="check" />
        <KpiTile label="Signals Today"   value="—" foot="across all analyst feeds" ico="flow" />
        <KpiTile label="Top Signal"      value="—" foot="Not available" ico="bolt" />
      </div>

      {/* Analyst Director panel */}
      <div style={{ border: "1px solid rgba(74,158,255,0.28)", borderRadius: 12, overflow: "hidden", background: "rgba(74,158,255,0.03)" }}>
        <div style={{ padding: "14px 18px" }}>
          <div className="row between" style={{ marginBottom: 12 }}>
            <div className="row gap12">
              <div style={{ width: 44, height: 44, borderRadius: 11, display: "grid", placeItems: "center",
                background: "#4a9eff16", border: "1px solid #4a9eff44", color: "#4a9eff", fontFamily: "monospace", fontSize: 22 }}>
                {dir.glyph}
              </div>
              <div>
                <div className="row gap8" style={{ marginBottom: 4 }}>
                  <span style={{ fontSize: 15, fontWeight: 600 }}>{dir.name}</span>
                  <span className="tag" style={{ fontSize: 9 }}>{dir.codename}</span>
                  <Pill tone={ApexAgentHealth.displayStatus(dir.id) === "Online" ? "up" : ""} live={ApexAgentHealth.displayStatus(dir.id) === "Online"}>
                    {ApexAgentHealth.displayStatus(dir.id).toUpperCase()}
                  </Pill>
                </div>
                <div className="mono faint" style={{ fontSize: 10 }}>{dir.role}</div>
              </div>
            </div>
            <RadialGauge value={dir.confidence} size={62} label="Team Conv." color="#4a9eff" thick={6} />
          </div>
          <EmptyState sm text="No synthesis available — Analyst Director is not connected to a backend or model yet." />
        </div>
      </div>

      {/* agent overview cards */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 14 }}>
        {list.map(a => {
            const live = agents.find(x => x.id === a.id);
            return <AgentOverviewCard key={a.id} agent={live || a} onOpen={() => {}} />;
          })}
      </div>

      {/* Live feed highlights */}
      <Panel className="solid" title="Division Intelligence Feeds" sub={`Live highlights from all ${list.length} specialists`} right={<Pill>NOT CONNECTED</Pill>}>
        <EmptyState text="No live feed — the Analyst Division is not connected to a backend or model yet." />
      </Panel>
    </div>
  );
}

function AnalystDivision({ agents, onRename, goWorkspace, initialTab, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const allAnalysts = (typeof ANALYST_AGENTS !== "undefined") ? ANALYST_AGENTS : AGENTS;
  const defaultTab = initialTab && allAnalysts.find(a => a.id === initialTab) ? initialTab : "overview";
  const [tab, setTab] = useState(defaultTab);
  const curAgent = allAnalysts.find(a => a.id === tab);
  const WorkspaceMap = { news: NewsWorkspace, tech: TechWorkspace, flow: FlowWorkspace, macro: MacroWorkspace };
  const Body = WorkspaceMap[tab];

  const tabDefs = [
    { id: "overview", label: "Division Overview", hex: "#4a9eff", glyph: "⬡" },
    ...allAnalysts.map(a => ({ id: a.id, label: a.name, hex: a.hex, glyph: a.glyph })),
  ];

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="row between" style={{ flexWrap: "wrap", gap: 10 }}>
        <div>
          <div className="crumb">Analyst Division / Specialist Workspaces</div>
          <div className="row gap8" style={{ marginTop: 6 }}>
            {tabDefs.map(t => (
              <button key={t.id} onClick={() => setTab(t.id)} className="row gap6"
                style={{ padding: "6px 12px", borderRadius: 8, cursor: "pointer", fontFamily: "var(--sans)", fontSize: 12.5,
                  border: "1px solid " + (t.id === tab ? t.hex + "66" : "var(--line)"),
                  background: t.id === tab ? t.hex + "12" : "var(--bg-2)",
                  color: t.id === tab ? "var(--tx-0)" : "var(--tx-2)" }}>
                <span style={{ color: t.hex, fontFamily: "monospace", fontSize: 12 }}>{t.glyph}</span>
                {t.label}
              </button>
            ))}
          </div>
        </div>
        <button className="btn sm ghost" onClick={goWorkspace} style={{ alignSelf: "flex-end" }}>
          <Icon name="command" size={12} />CIO Workspace
        </button>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Analyst Division" />

      {tab === "overview"
        ? <AnalystDivisionOverview agents={agents} goWorkspace={goWorkspace} />
        : curAgent
          ? <><AgentHero agent={curAgent} onRename={onRename} goWorkspace={goWorkspace} />
              {Body ? <Body agent={curAgent} /> : <GenericAnalystWorkspace agent={curAgent} />}
            </>
          : null}
    </div>
  );
}

Object.assign(window, { AnalystDivision });
