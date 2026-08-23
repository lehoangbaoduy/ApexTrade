/* ============================================================
   ApexTrade — Research Division
   PRD §Team 2: Director Overview | Bull Researcher | Bear Researcher
   No backend/model connected — theses and scores are placeholders.
   ============================================================ */

function AgentCardShell({ agent, col, bg, border, children }) {
  const ok = agent.health?.status === "Online";
  return (
    <div style={{ border: "1px solid " + border, borderRadius: 12, background: bg, padding: "14px 18px" }}>
      <div className="row between" style={{ marginBottom: 12 }}>
        <div className="row gap12">
          <div style={{ width: 44, height: 44, borderRadius: 11, display: "grid", placeItems: "center",
            background: col + "1a", border: "1px solid " + col + "44", color: col, fontFamily: "monospace", fontSize: 20 }}>
            {agent.glyph}
          </div>
          <div>
            <div className="row gap8" style={{ marginBottom: 4 }}>
              <span style={{ fontSize: 15, fontWeight: 600 }}>{agent.name}</span>
              <span className="tag" style={{ fontSize: 9 }}>{agent.codename}</span>
              <Pill tone={ok ? "up" : ""} live={ok}>{(agent.health?.status || "Not Connected").toUpperCase()}</Pill>
            </div>
            <div className="mono faint" style={{ fontSize: 10 }}>{agent.role}</div>
          </div>
        </div>
        <RadialGauge value={agent.confidence} size={62} label="Confidence" color={col} thick={6} />
      </div>
      {children}
    </div>
  );
}

function ResearchCentral({ toast, goWorkspace }) {
  const dir = RESEARCH_DIRECTOR_AGENT, bull = BULL_RESEARCHER_AGENT, bear = BEAR_RESEARCHER_AGENT;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Research Score" value="—" foot="Not connected" ico="agents" />
        <KpiTile label="Confidence"     value="—" foot="Not connected" ico="flow" />
        <KpiTile label="Bull Weight"    value="—" foot="Not available" ico="trend" />
        <KpiTile label="Bear Weight"    value="—" foot="Not available" ico="risk" />
      </div>

      <AgentCardShell agent={dir} col="#26d4c8" bg="rgba(38,212,200,0.04)" border="rgba(38,212,200,0.3)">
        <EmptyState sm text="No synthesis available — Research Director is not connected to a backend or model yet." />
      </AgentCardShell>

      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 14 }}>
        {[[bull, "#22d4a0", "rgba(34,212,160,0.04)", "rgba(34,212,160,0.28)"], [bear, "#1fc8e0", "rgba(31,200,224,0.04)", "rgba(31,200,224,0.28)"]].map(([agent, col, bg, border]) => (
          <AgentCardShell key={agent.id} agent={agent} col={col} bg={bg} border={border}>
            <EmptyState sm text="Not available — not connected to a backend or model yet." />
          </AgentCardShell>
        ))}
      </div>

      <Panel className="solid" title="Adversarial Debate Status" sub="Bull vs Bear">
        <EmptyState text="No debate result — Research Division is not connected to a backend or model yet." />
        <div className="row gap8" style={{ marginTop: 4 }}>
          <button className="btn sm ghost" onClick={() => goWorkspace && goWorkspace()}><Icon name="bolt" size={12} />Send to CIO</button>
        </div>
      </Panel>
    </div>
  );
}

function ResearchDirectorPage({ toast, goWorkspace }) {
  const dir = RESEARCH_DIRECTOR_AGENT;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Research Score" value="—" foot="Not connected" ico="agents" />
        <KpiTile label="Confidence"     value="—" foot="Not connected" ico="flow" />
        <KpiTile label="Bull Weight"    value="—" foot="Not available" ico="trend" />
        <KpiTile label="Bear Weight"    value="—" foot="Not available" ico="risk" />
      </div>

      <AgentCardShell agent={dir} col="var(--cyan)" bg="rgba(47,230,230,0.04)" border="rgba(47,230,230,0.3)">
        <EmptyState sm text="No synthesis available — Research Director is not connected to a backend or model yet." />
      </AgentCardShell>

      <div className="grid" style={{ gridTemplateColumns: "1.3fr 1fr", alignItems: "start" }}>
        <Panel className="solid" title="Director Weighted Verdict" sub="Output to CIO">
          <EmptyState text="Not available." />
          <div className="row gap8" style={{ marginTop: 8, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
            <button className="btn sm ghost" onClick={() => toast && toast("Nothing to export yet")}><Icon name="layers" size={12} />Export</button>
            <button className="btn sm primary" onClick={() => goWorkspace && goWorkspace()}><Icon name="bolt" size={12} />Send to CIO</button>
          </div>
        </Panel>

        <Panel className="solid" title="Pipeline Position" sub="Stage 2 / 5">
          <div className="col" style={{ gap: 10 }}>
            {FLOW_STAGES.map((s, i) => (
              <div key={i} className="row gap10" style={{ alignItems: "center", opacity: i === 1 ? 1 : 0.5 }}>
                <div style={{ width: 22, height: 22, borderRadius: 6, display: "grid", placeItems: "center", flex: "none",
                  background: i === 1 ? "var(--cyan-soft)" : "var(--bg-2)",
                  border: "1px solid " + (i === 1 ? "var(--line-cyan)" : "var(--line)"),
                  color: i === 1 ? "var(--cyan-2)" : "var(--tx-2)" }}>
                  <span className="mono" style={{ fontSize: 9, fontWeight: 700 }}>{i + 1}</span>
                </div>
                <div>
                  <div style={{ fontSize: 11.5, fontWeight: i === 1 ? 600 : 400, color: i === 1 ? "var(--cyan-2)" : "var(--tx-0)" }}>{s.k}</div>
                  <div className="mono faint" style={{ fontSize: 9 }}>{s.sub}</div>
                </div>
              </div>
            ))}
          </div>
          <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
            <div className="row gap8">
              <Icon name="alert" size={12} className="faint" />
              <span className="faint" style={{ fontSize: 10, lineHeight: 1.4 }}>Cross-team specialist communication is prohibited. Research output routes through the Director to the CIO only.</span>
            </div>
          </div>
        </Panel>
      </div>
    </div>
  );
}

function ResearcherAgentPage({ agent, col, bg, border, toast }) {
  return (
    <div className="col" style={{ gap: 14 }}>
      <AgentCardShell agent={agent} col={col} bg={bg} border={border}>
        <EmptyState sm text="Not available — not connected to a backend or model yet." />
      </AgentCardShell>

      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "start" }}>
        <Panel className="solid" title="Thesis" sub="Not available">
          <EmptyState text={`No thesis available — ${agent.name} is not connected to a backend or model yet.`} />
        </Panel>
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid" title="Output Scores" sub="Current analysis">
            <EmptyState sm text="Not available." />
          </Panel>
          <Panel className="solid" title="Agent Health" sub={agent.codename}>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: "10px 14px" }}>
              <Stat label="Uptime"        value="—" sm />
              <Stat label="Latency"       value="—" sm />
              <Stat label="Signals Today" value="—" sm />
              <Stat label="Calibration"   value="—" sm />
            </div>
            <div className="row between" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--line)" }}>
              <span className="faint" style={{ fontSize: 11 }}>Reports to Research Director</span>
              <button className="btn sm ghost" onClick={() => toast && toast("Nothing to export yet")}>Export Thesis</button>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function ResearchDivision({ agents, toast, goWorkspace, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [tab, setTab] = useState("central");

  const tabs = [
    { id: "central",  label: "Division Central",  glyph: "◈", hex: "#26d4c8" },
    { id: "director", label: "Research Director", glyph: "◉", hex: "#26d4c8" },
    { id: "bull",     label: "Bull Researcher",   glyph: "▲", hex: "#22d4a0" },
    { id: "bear",     label: "Bear Researcher",   glyph: "▼", hex: "#1fc8e0" },
  ];

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx">
          <div className="crumb">Research Division / Adversarial Debate Framework</div>
          <h1>Research Division</h1>
        </div>
        <div className="row gap8">
          <button className="btn primary sm" onClick={() => goWorkspace && goWorkspace()}><Icon name="command" size={13} />Send to CIO</button>
        </div>
      </div>

      {/* Tab bar */}
      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Research Division" />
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

      {tab === "central"  && <ResearchCentral toast={toast} goWorkspace={goWorkspace} />}
      {tab === "director" && <ResearchDirectorPage toast={toast} goWorkspace={goWorkspace} />}
      {tab === "bull"     && <ResearcherAgentPage agent={BULL_RESEARCHER_AGENT} col="#22d4a0" bg="rgba(43,217,142,0.04)" border="rgba(43,217,142,0.28)" toast={toast} />}
      {tab === "bear"     && <ResearcherAgentPage agent={BEAR_RESEARCHER_AGENT} col="#1fc8e0" bg="rgba(31,200,224,0.04)" border="rgba(31,200,224,0.28)" toast={toast} />}
    </div>
  );
}

Object.assign(window, { ResearchDivision });
