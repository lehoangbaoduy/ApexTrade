/* ============================================================
   ApexTrade — Research Division
   PRD §Team 2 / Engineering Handoff §11.2: Bull vs Bear adversarial debate,
   arbitrated by the Research Director. Wired to real pipeline data
   (APEXTR-INFRA-035/036) — agent_runs/director_syntheses for the currently
   focused run, via ApexPipeline's global state. An agent/stage with no real
   output yet honestly shows "Not available"/"Not connected", never a
   fabricated value (NFR-0001).
   ============================================================ */

function withLiveHealth(agent) {
  return { ...agent, health: { ...agent.health, status: ApexAgentHealth.displayStatus(agent.id) } };
}

// Maps the backend's BULLISH/BEARISH/NEUTRAL rating/stance vocabulary onto
// the existing Signal component's bull/bear/neutral states.
function ratingState(rating) {
  return rating === "BULLISH" ? "bull" : rating === "BEARISH" ? "bear" : "neutral";
}

function weightFor(synthesis, agentId) {
  const w = synthesis?.member_contributions?.find(m => m.agent_id === agentId)?.weight_pct;
  return w == null ? "—" : w + "%";
}

function AgentCardShell({ agent, col, bg, border, children }) {
  const status = agent.health?.status;
  const ok = status === "Online";
  const degraded = status === "Degraded";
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
              <Pill tone={ok ? "up" : degraded ? "warn" : ""} live={ok}>{(status || "Not Connected").toUpperCase()}</Pill>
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

function ResearchCentral({ pipeline }) {
  const bullRun = (pipeline.agentRuns || []).find(a => a.agent_id === "bull_researcher");
  const bearRun = (pipeline.agentRuns || []).find(a => a.agent_id === "bear_researcher");
  const synthesis = (pipeline.directorSyntheses || []).find(s => s.director_id === "research_dir");

  const dir = withLiveHealth({ ...RESEARCH_DIRECTOR_AGENT, confidence: synthesis ? synthesis.confidence : null });
  const bull = withLiveHealth({ ...BULL_RESEARCHER_AGENT, confidence: bullRun?.output?.confidence ?? null });
  const bear = withLiveHealth({ ...BEAR_RESEARCHER_AGENT, confidence: bearRun?.output?.confidence ?? null });

  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Agreement"   value={synthesis ? synthesis.agreement_pct + "%" : "—"} foot={synthesis ? "Bull/Bear evidence overlap" : "Not connected"} ico="agents" />
        <KpiTile label="Confidence"  value={synthesis ? synthesis.confidence + "%" : "—"}    foot={synthesis ? "Research Director" : "Not connected"} ico="flow" />
        <KpiTile label="Bull Weight" value={weightFor(synthesis, "bull_researcher")}          foot="Not available" ico="trend" />
        <KpiTile label="Bear Weight" value={weightFor(synthesis, "bear_researcher")}          foot="Not available" ico="risk" />
      </div>

      <AgentCardShell agent={dir} col="#26d4c8" bg="rgba(38,212,200,0.04)" border="rgba(38,212,200,0.3)">
        {synthesis ? (
          <div className="row gap8" style={{ alignItems: "flex-start" }}>
            <Signal state={ratingState(synthesis.stance)} />
            <span style={{ fontSize: 11.5, color: "var(--tx-1)", lineHeight: 1.55 }}>{synthesis.summary}</span>
          </div>
        ) : <EmptyState sm text="No synthesis available — Research Director has not completed a debate for the current run yet." />}
      </AgentCardShell>

      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 14 }}>
        {[[bull, bullRun, "#22d4a0", "rgba(34,212,160,0.04)", "rgba(34,212,160,0.28)"],
          [bear, bearRun, "#1fc8e0", "rgba(31,200,224,0.04)", "rgba(31,200,224,0.28)"]].map(([agent, run, col, bg, border]) => (
          <AgentCardShell key={agent.id} agent={agent} col={col} bg={bg} border={border}>
            {run?.output?.summary ? (
              <div className="row gap8" style={{ alignItems: "flex-start" }}>
                <Signal state={ratingState(run.output.rating)} />
                <span style={{ fontSize: 11, color: "var(--tx-1)", lineHeight: 1.5 }}>{run.output.summary}</span>
              </div>
            ) : <EmptyState sm text={run?.output?.error || "Not available — no completed analysis for the current run yet."} />}
          </AgentCardShell>
        ))}
      </div>

      <Panel className="solid" title="Adversarial Debate Status" sub="Bull vs Bear">
        {(bullRun?.output || bearRun?.output) ? (
          <div className="col" style={{ gap: 12 }}>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
              <div className="row between">
                <span style={{ fontSize: 11.5 }}>Bull Researcher</span>
                {bullRun?.output?.rating ? <Signal state={ratingState(bullRun.output.rating)} /> : <span className="faint" style={{ fontSize: 10.5 }}>Not available</span>}
              </div>
              <div className="row between">
                <span style={{ fontSize: 11.5 }}>Bear Researcher</span>
                {bearRun?.output?.rating ? <Signal state={ratingState(bearRun.output.rating)} /> : <span className="faint" style={{ fontSize: 10.5 }}>Not available</span>}
              </div>
            </div>
            {synthesis ? (
              <>
                <div className="row gap8" style={{ paddingTop: 10, borderTop: "1px solid var(--line)" }}>
                  <span style={{ fontSize: 11.5, fontWeight: 600 }}>Resolved:</span>
                  <Signal state={ratingState(synthesis.stance)} />
                  <span className="mono faint" style={{ fontSize: 10.5 }}>{synthesis.agreement_pct}% agreement</span>
                </div>
                {synthesis.key_conflicts?.length > 0 && (
                  <div className="col" style={{ gap: 6 }}>
                    <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)" }}>KEY CONFLICTS</span>
                    {synthesis.key_conflicts.map((c, i) => (
                      <div key={i} className="row gap8" style={{ alignItems: "flex-start" }}>
                        <Icon name="alert" size={11} className="faint" style={{ flex: "none", marginTop: 2 }} />
                        <span style={{ fontSize: 10.5, color: "var(--tx-2)", lineHeight: 1.5 }}>{c}</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : <span className="faint" style={{ fontSize: 10.5 }}>Debate not yet resolved by Research Director.</span>}
          </div>
        ) : <EmptyState text="No debate result — Research Division has not produced output for the current run yet." />}
      </Panel>
    </div>
  );
}

function ResearchDirectorPage({ pipeline }) {
  const synthesis = (pipeline.directorSyntheses || []).find(s => s.director_id === "research_dir");
  const dir = withLiveHealth({ ...RESEARCH_DIRECTOR_AGENT, confidence: synthesis ? synthesis.confidence : null });

  const stageStatusByKey = Object.fromEntries((pipeline.stages || []).map(s => [s.stage, s.status]));
  const activeIdx = (() => {
    const running = FLOW_STAGES.findIndex(s => stageStatusByKey[s.backendKey] === "RUNNING");
    if (running >= 0) return running;
    for (let i = FLOW_STAGES.length - 1; i >= 0; i--) {
      if (stageStatusByKey[FLOW_STAGES[i].backendKey] === "COMPLETED") return i;
    }
    return -1;
  })();

  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Agreement"   value={synthesis ? synthesis.agreement_pct + "%" : "—"} foot={synthesis ? "Bull/Bear evidence overlap" : "Not connected"} ico="agents" />
        <KpiTile label="Confidence"  value={synthesis ? synthesis.confidence + "%" : "—"}    foot="Not connected" ico="flow" />
        <KpiTile label="Bull Weight" value={weightFor(synthesis, "bull_researcher")}          foot="Not available" ico="trend" />
        <KpiTile label="Bear Weight" value={weightFor(synthesis, "bear_researcher")}          foot="Not available" ico="risk" />
      </div>

      <AgentCardShell agent={dir} col="var(--cyan)" bg="rgba(47,230,230,0.04)" border="rgba(47,230,230,0.3)">
        {synthesis ? (
          <div className="row gap8" style={{ alignItems: "flex-start" }}>
            <Signal state={ratingState(synthesis.stance)} />
            <span style={{ fontSize: 11.5, color: "var(--tx-1)", lineHeight: 1.55 }}>{synthesis.summary}</span>
          </div>
        ) : <EmptyState sm text="No synthesis available — Research Director has not completed a debate for the current run yet." />}
      </AgentCardShell>

      <div className="grid" style={{ gridTemplateColumns: "1.3fr 1fr", alignItems: "start" }}>
        <Panel className="solid" title="Director Weighted Verdict" sub="Output to CIO">
          {synthesis ? (
            <div className="col" style={{ gap: 10 }}>
              <div className="row gap8">
                <Signal state={ratingState(synthesis.stance)} />
                <span className="mono faint" style={{ fontSize: 11 }}>{synthesis.confidence}% confidence · {synthesis.agreement_pct}% agreement</span>
              </div>
              <span style={{ fontSize: 12, color: "var(--tx-1)", lineHeight: 1.6 }}>{synthesis.summary}</span>
              {synthesis.key_conflicts?.length > 0 && (
                <div className="col" style={{ gap: 6, marginTop: 4 }}>
                  <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)" }}>KEY CONFLICTS</span>
                  {synthesis.key_conflicts.map((c, i) => (
                    <div key={i} className="row gap8" style={{ alignItems: "flex-start" }}>
                      <Icon name="alert" size={11} className="faint" style={{ flex: "none", marginTop: 2 }} />
                      <span style={{ fontSize: 10.5, color: "var(--tx-2)", lineHeight: 1.5 }}>{c}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : <EmptyState text="Not available — Research Director has not completed a debate for the current run yet." />}
        </Panel>

        <Panel className="solid" title="Pipeline Position" sub={activeIdx >= 0 ? `Stage ${activeIdx + 1} / ${FLOW_STAGES.length}` : "Not started"}>
          <div className="col" style={{ gap: 10 }}>
            {FLOW_STAGES.map((s, i) => (
              <div key={i} className="row gap10" style={{ alignItems: "center", opacity: i === activeIdx ? 1 : 0.5 }}>
                <div style={{ width: 22, height: 22, borderRadius: 6, display: "grid", placeItems: "center", flex: "none",
                  background: i === activeIdx ? "var(--cyan-soft)" : "var(--bg-2)",
                  border: "1px solid " + (i === activeIdx ? "var(--line-cyan)" : "var(--line)"),
                  color: i === activeIdx ? "var(--cyan-2)" : "var(--tx-2)" }}>
                  <span className="mono" style={{ fontSize: 9, fontWeight: 700 }}>{i + 1}</span>
                </div>
                <div>
                  <div style={{ fontSize: 11.5, fontWeight: i === activeIdx ? 600 : 400, color: i === activeIdx ? "var(--cyan-2)" : "var(--tx-0)" }}>{s.k}</div>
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

function ResearcherAgentPage({ agent: staticAgent, col, bg, border, pipeline }) {
  const run = (pipeline.agentRuns || []).find(a => a.agent_id === staticAgent.id);
  const output = run?.output;
  const agent = withLiveHealth({ ...staticAgent, confidence: output?.confidence ?? null });

  return (
    <div className="col" style={{ gap: 14 }}>
      <AgentCardShell agent={agent} col={col} bg={bg} border={border}>
        {output?.summary ? (
          <div className="row gap8" style={{ alignItems: "flex-start" }}>
            <Signal state={ratingState(output.rating)} />
            <span style={{ fontSize: 11, color: "var(--tx-1)", lineHeight: 1.5 }}>{output.summary}</span>
          </div>
        ) : <EmptyState sm text={output?.error || `Not available — ${agent.name} has not produced output for the current run yet.`} />}
      </AgentCardShell>

      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "start" }}>
        <Panel className="solid" title="Thesis" sub={output?.summary ? "Current run" : "Not available"}>
          {output?.summary ? (
            <span style={{ fontSize: 12, color: "var(--tx-1)", lineHeight: 1.6 }}>{output.summary}</span>
          ) : <EmptyState text={`No thesis available — ${agent.name} has not produced output for the current run yet.`} />}
          {output?.contradictions?.length > 0 && (
            <div className="col" style={{ gap: 6, marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--line)" }}>
              <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)" }}>ACKNOWLEDGED CONTRADICTIONS</span>
              {output.contradictions.map((c, i) => <span key={i} style={{ fontSize: 10.5, color: "var(--tx-2)", lineHeight: 1.5 }}>{c}</span>)}
            </div>
          )}
        </Panel>
        <div className="col" style={{ gap: 14 }}>
          <Panel className="solid" title="Output Scores" sub="Current analysis">
            {output?.outputs?.length > 0 ? (
              <div className="grid" style={{ gridTemplateColumns: "repeat(2,1fr)", gap: 8 }}>
                {output.outputs.map((o, i) => (
                  <div key={i} style={{ textAlign: "center", padding: "8px 6px", background: "var(--bg-2)", borderRadius: 6 }}>
                    <div className="mono" style={{ fontSize: 14, fontWeight: 600 }}>{o.value}</div>
                    <div className="lbl mono" style={{ fontSize: 8, color: "var(--tx-2)" }}>{String(o.label).toUpperCase()}</div>
                  </div>
                ))}
              </div>
            ) : <EmptyState sm text="Not available." />}
          </Panel>
          <Panel className="solid" title="Agent Health" sub={agent.codename}>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: "10px 14px" }}>
              <Stat label="Status"         value={agent.health?.status || "Not Connected"} sm />
              <Stat label="Rating"         value={output?.rating || "—"} sm />
              <Stat label="Confidence"     value={agent.confidence == null ? "—" : agent.confidence + "%"} sm />
              <Stat label="Evidence Cited" value={output?.evidence?.length ?? "—"} sm />
            </div>
            <div className="row between" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--line)" }}>
              <span className="faint" style={{ fontSize: 11 }}>Reports to Research Director</span>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function ResearchDivision({ toast, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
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

      {tab === "central"  && <ResearchCentral pipeline={pipeline} />}
      {tab === "director" && <ResearchDirectorPage pipeline={pipeline} />}
      {tab === "bull"     && <ResearcherAgentPage agent={BULL_RESEARCHER_AGENT} col="#22d4a0" bg="rgba(43,217,142,0.04)" border="rgba(43,217,142,0.28)" pipeline={pipeline} />}
      {tab === "bear"     && <ResearcherAgentPage agent={BEAR_RESEARCHER_AGENT} col="#1fc8e0" bg="rgba(31,200,224,0.04)" border="rgba(31,200,224,0.28)" pipeline={pipeline} />}
    </div>
  );
}

Object.assign(window, { ResearchDivision });
