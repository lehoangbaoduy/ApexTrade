/* ============================================================
   ApexTrade — Risk Division
   Central overview · Risk Director · 6 individual agent pages
   Wired to real pipeline data (APEXTR-INFRA-039/043) — agent_runs/
   director_syntheses for the currently focused run (via ApexPipeline,
   same pattern as Research), plus the real GET /api/risk/snapshot,
   GET /api/risk/circuit-breaker, POST /api/risk/circuit-breaker/clear
   and POST /api/reports/risk endpoints. port_risk/opts_risk/
   corr_shield_ag are honestly PAUSED in Phase 3 (need a real portfolio
   ledger / Tradier sandbox access — see docs/IMPLEMENTATION_PLAN.md
   Phase 3 scope note) and read exactly like any other not-yet-connected
   agent — no fabricated distinction, mirroring how `flow`'s own paused
   status has been treated since Phase 1.
   `withLiveHealth`/`AgentCardShell`/`ratingState`/`Signal` are shared
   globals defined in screens_research.jsx (this codebase's existing
   cross-file convention — see e.g. KpiTile from screens_bridge.jsx
   already used below).
   ============================================================ */

function riskAgentWithLiveData(staticAgent, pipeline) {
  const run = (pipeline.agentRuns || []).find(a => a.agent_id === staticAgent.id);
  const output = run?.output;
  // Compliance is deterministic (passed/rules), not the generic
  // rating/confidence/summary SpecialistOutput shape the other 5 risk
  // agents share — give it its own honest one-line synthesis text.
  const synthesis = staticAgent.id === "compliance"
    ? (output ? (output.passed ? "All compliance rules passing." : "Compliance rule failure — see Compliance tab.") : null)
    : (output?.summary ?? null);
  return withLiveHealth({ ...staticAgent, confidence: output?.confidence ?? null, synthesis });
}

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

function ClearHaltControl({ onClear }) {
  const [reason, setReason] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const canClear = reason.trim().length > 0;

  const submit = async () => {
    if (!canClear) return;
    setBusy(true);
    try {
      await onClear(reason.trim());
      setReason(""); setConfirming(false);
    } finally { setBusy(false); }
  };

  return (
    <div className="col" style={{ gap: 8, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
      <input value={reason} onChange={e => setReason(e.target.value)} placeholder="Reason for clearing the halt (required)"
        style={{ background: "var(--bg-2)", border: "1px solid var(--line)", borderRadius: 6, color: "var(--tx-0)",
          fontFamily: "var(--sans)", fontSize: 11.5, padding: "6px 9px" }} />
      {!confirming ? (
        <button className="btn sm" disabled={!canClear} onClick={() => setConfirming(true)}
          style={{ borderColor: "rgba(255,90,82,0.4)", color: "var(--down)" }}>Clear Halt</button>
      ) : (
        <div className="row gap8" style={{ alignItems: "center" }}>
          <span className="faint" style={{ fontSize: 10.5 }}>Confirm clearing the circuit breaker?</span>
          <button className="btn primary sm" disabled={busy} onClick={submit}>{busy ? "Clearing…" : "Confirm"}</button>
          <button className="btn ghost sm" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button>
        </div>
      )}
    </div>
  );
}

function RiskDivisionCentral({ toast, onSelectTab, riskPolicy, pipeline, snapshot, breaker, onClearHalt, report }) {
  const dirSynthesis = (pipeline.directorSyntheses || []).find(s => s.director_id === "risk_dir");
  const dir = withLiveHealth({ ...RISK_DIRECTOR_AGENT, confidence: dirSynthesis ? dirSynthesis.confidence : null });
  const envelope = snapshot?.latest_envelope || null;
  const compliance = snapshot?.latest_compliance || null;
  const complianceRules = compliance?.rules || [];
  const rulesPassing = complianceRules.length ? `${complianceRules.filter(r => r.passed).length}/${complianceRules.length}` : "—";
  const breakerHalted = breaker?.status === "HALTED";
  const decisionState = envelope?.status === "APPROVE" ? "up" : envelope?.status === "VETO" ? "down" : envelope ? "warn" : undefined;

  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(6,1fr)" }}>
        <KpiTile label="Value at Risk"    value="—" foot="No portfolio ledger (Phase 4)" ico="risk"    />
        <KpiTile label="Active Breaches"  value={breaker ? (breakerHalted ? "1" : "0") : "—"} foot={breakerHalted ? "Circuit breaker HALTED" : breaker ? "None" : "Not connected"} ico="alert" />
        <KpiTile label="DIS Score"        value="—" foot="No portfolio ledger (Phase 4)" ico="shield"  />
        <KpiTile label="Portfolio Beta"   value="—" foot="Not connected" ico="trend"   />
        <KpiTile label="Rules Passing"    value={rulesPassing} foot={complianceRules.length ? "Compliance, current run" : "Not connected"} ico="check" />
        <KpiTile label="Risk Decision"    value={envelope?.status || "—"} foot={envelope ? "Risk Director, current run" : "Not connected"} ico="command" />
      </div>

      <Panel className="solid" title="Circuit Breaker" sub="Risk Division" right={
        breaker ? <Pill tone={breakerHalted ? "down" : "up"} live={!breakerHalted}>{breaker.status}</Pill> : <Pill>NOT CONNECTED</Pill>
      }>
        {breaker ? (
          <div className="col" style={{ gap: 4 }}>
            <span style={{ fontSize: 11.5, color: "var(--tx-1)" }}>
              {breakerHalted ? (breaker.reason || "Halted — no reason recorded.") : "No active halt. New exposure is permitted."}
            </span>
            {breakerHalted && <ClearHaltControl onClear={onClearHalt} />}
          </div>
        ) : <EmptyState sm text="Could not load circuit breaker status." />}
      </Panel>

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
                {envelope ? <Pill tone={decisionState}>{envelope.status}</Pill> : <Pill>NOT CONNECTED</Pill>}
              </div>
              <div className="mono faint" style={{ fontSize: 10 }}>{dir.role}</div>
            </div>
          </div>
          <RadialGauge value={dir.confidence} size={62} label="Confidence" color="#f5b023" thick={6} />
        </div>
        {envelope?.risk_flags?.length > 0 ? (
          <div className="col" style={{ gap: 4 }}>
            {envelope.risk_flags.map((f, i) => <span key={i} style={{ fontSize: 11, color: "var(--tx-1)", lineHeight: 1.5 }}>{f}</span>)}
          </div>
        ) : <EmptyState sm text="No synthesis available — Risk Director has not completed a review for the current run yet." />}
      </div>

      {/* 6 agent cards */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(3,1fr)", gap: 12 }}>
        {RISK_AGENTS.map(a => (
          <RiskAgentCard key={a.id} agent={riskAgentWithLiveData(a, pipeline)} onClick={() => onSelectTab(a.id)} />
        ))}
      </div>

      <Panel className="solid" title="Approval Conditions" sub="Risk Director">
        {envelope ? (
          <div className="col" style={{ gap: 10 }}>
            <div className="row gap16">
              <Stat label="Max position" value={envelope.max_position_pct_nav != null ? envelope.max_position_pct_nav + "% NAV" : "—"} sm />
              <Stat label="Max loss" value={envelope.max_loss_pct_nav != null ? envelope.max_loss_pct_nav + "% NAV" : "—"} sm />
              <Stat label="Max contracts" value={envelope.max_contracts ?? "—"} sm />
            </div>
            {envelope.allowed_strategy_classes?.length > 0 && (
              <div>
                <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)" }}>ALLOWED STRATEGY CLASSES</span>
                <div className="row wrap gap6" style={{ marginTop: 4 }}>
                  {envelope.allowed_strategy_classes.map((c, i) => <span key={i} className="tag" style={{ fontSize: 9 }}>{c}</span>)}
                </div>
              </div>
            )}
            {envelope.prohibited_actions?.length > 0 && (
              <div>
                <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)" }}>PROHIBITED ACTIONS</span>
                <div className="col" style={{ marginTop: 4, gap: 3 }}>
                  {envelope.prohibited_actions.map((a, i) => <span key={i} style={{ fontSize: 10.5, color: "var(--tx-2)" }}>• {a}</span>)}
                </div>
              </div>
            )}
            {envelope.required_exit_conditions?.length > 0 && (
              <div>
                <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)" }}>REQUIRED EXIT CONDITIONS</span>
                <div className="col" style={{ marginTop: 4, gap: 3 }}>
                  {envelope.required_exit_conditions.map((c, i) => <span key={i} style={{ fontSize: 10.5, color: "var(--tx-2)" }}>• {c}</span>)}
                </div>
              </div>
            )}
          </div>
        ) : <EmptyState text="No approval conditions — Risk Director has not completed a review for the current run yet." />}
      </Panel>

      {report && (
        <Panel className="solid" title="Latest Risk Report" sub={report.symbol + " · " + new Date(report.generated_at).toLocaleString()}>
          <div className="row gap16">
            <Stat label="Circuit Breaker" value={report.circuit_breaker.status} sm />
            <Stat label="Risk Decision" value={report.latest_envelope?.status || "—"} sm />
            <Stat label="Compliance" value={report.latest_compliance ? (report.latest_compliance.passed ? "PASS" : "FAIL") : "—"} sm />
          </div>
        </Panel>
      )}
    </div>
  );
}

function RiskAgentDetailPage({ agentId, pipeline }) {
  const staticAgent = RISK_AGENTS.find(a => a.id === agentId) || RISK_AGENTS[0];
  const run = (pipeline.agentRuns || []).find(a => a.agent_id === staticAgent.id);
  const output = run?.output;
  const agent = withLiveHealth({ ...staticAgent, confidence: output?.confidence ?? null });
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Confidence" value={agent.confidence == null ? "—" : agent.confidence + "%"} foot={agent.health?.status === "Online" ? "Current run" : "Not connected"} ico="risk" />
        <KpiTile label="Status" value={agent.health?.status || "Not Connected"} foot={agent.role} ico="shield" />
        <KpiTile label="Rating" value={output?.rating || "—"} foot="Risk-supportive vs. risk-elevated" ico="flow" />
        <KpiTile label="Evidence Cited" value={output?.evidence?.length ?? "—"} foot="Not connected" ico="check" />
      </div>
      <Panel className="solid" title={agent.name} sub={agent.role}>
        {output?.summary ? (
          <div className="row gap8" style={{ alignItems: "flex-start" }}>
            <Signal state={ratingState(output.rating)} />
            <span style={{ fontSize: 11.5, color: "var(--tx-1)", lineHeight: 1.55 }}>{output.summary}</span>
          </div>
        ) : <EmptyState text={output?.error || `Not available — ${agent.name} has not produced output for the current run yet.`} />}
      </Panel>
    </div>
  );
}

function CompliancePage({ pipeline, snapshot }) {
  const run = (pipeline.agentRuns || []).find(a => a.agent_id === "compliance");
  const output = run?.output || snapshot?.latest_compliance || null;
  const rules = output?.rules || [];
  const passing = rules.filter(r => r.passed).length;
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        <KpiTile label="Rules Passing" value={rules.length ? `${passing}/${rules.length}` : "—"} foot={rules.length ? "Deterministic checks" : "Not connected"} ico="check" />
        <KpiTile label="Hard Breaches" value={rules.length ? rules.length - passing : "—"} foot={rules.length ? "Failing rules" : "Not connected"} ico="shield" />
        <KpiTile label="Soft Breaches" value="—" foot="Not applicable in Phase 3" ico="alert" />
        <KpiTile label="Verdict" value={rules.length ? (output.passed ? "PASS" : "FAIL") : "—"} foot={rules.length ? "Current run" : "Not connected"} ico="flow" />
      </div>
      <Panel className="solid" title="Guardrail Rulebook" sub={rules.length ? "Current run" : "Not connected"}>
        {rules.length ? (
          <div className="col" style={{ gap: 8 }}>
            {rules.map((r, i) => (
              <div key={i} style={{ padding: "8px 10px", borderRadius: 6, background: "var(--bg-2)" }}>
                <div className="row between">
                  <span style={{ fontSize: 11.5 }}>{r.rule.replace(/_/g, " ")}</span>
                  <span className={"mono " + (r.passed ? "up-c" : "down-c")} style={{ fontSize: 10 }}>{r.passed ? "PASS" : "FAIL"}</span>
                </div>
                {r.detail && <span className="faint" style={{ fontSize: 10, lineHeight: 1.4 }}>{r.detail}</span>}
              </div>
            ))}
          </div>
        ) : <EmptyState text="No rules to evaluate — Compliance & Guardrail agent has not run for the current run yet." />}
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
          <EmptyState text="No correlation data — Correlation Shield needs a real cross-position ledger (Phase 4)." />
        </Panel>
        <Panel className="solid" title="Cluster Analysis" sub="Not connected">
          <EmptyState text="Not available." />
        </Panel>
      </div>
    </div>
  );
}

/* ── Risk Division Hub ── */
function RiskDivisionHub({ toast, riskPolicy, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [tab, setTab] = useState("central");
  const { breaker, refresh: refreshBreaker } = useCircuitBreakerStatus();
  const [snapshot, setSnapshot] = useState(null);
  const [report, setReport] = useState(null);
  const [reportBusy, setReportBusy] = useState(false);

  const loadSnapshot = useCallback(async (symbol) => {
    if (!symbol) { setSnapshot(null); return; }
    try {
      const res = await apiRequest(`/api/risk/snapshot?symbol=${encodeURIComponent(symbol)}`);
      if (res.ok) setSnapshot(await res.json());
    } catch (e) { console.warn("risk snapshot load failed", e); }
  }, []);

  useEffect(() => { loadSnapshot(focusSymbol); }, [focusSymbol, loadSnapshot]);
  // A just-completed run may have produced a fresh envelope/compliance row
  // or tripped the breaker — refresh both real sources once the run settles.
  useEffect(() => {
    if (pipeline.status && PIPELINE_TERMINAL_STATUSES.has(pipeline.status)) {
      loadSnapshot(focusSymbol);
      refreshBreaker();
    }
  }, [pipeline.status, focusSymbol, loadSnapshot, refreshBreaker]);

  const handleClearHalt = async (reason) => {
    const res = await apiRequest("/api/risk/circuit-breaker/clear", { method: "POST", body: JSON.stringify({ reason }) });
    if (!res.ok) {
      toast && toast(await _parseErrorDetail(res, `Could not clear the halt (status ${res.status}).`));
      return;
    }
    toast && toast("Circuit breaker cleared.");
    refreshBreaker();
    loadSnapshot(focusSymbol);
  };

  const generateReport = async () => {
    if (!focusSymbol) { toast && toast("Set a System Focus symbol first"); return; }
    setReportBusy(true);
    try {
      const res = await apiRequest("/api/reports/risk", { method: "POST", body: JSON.stringify({ symbol: focusSymbol }) });
      if (!res.ok) { toast && toast(await _parseErrorDetail(res, "Could not generate risk report.")); return; }
      setReport(await res.json());
      toast && toast("Risk report generated for " + focusSymbol);
    } catch { toast && toast("Lost connection generating the risk report."); }
    finally { setReportBusy(false); }
  };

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
          {breaker ? <Pill tone={breaker.status === "HALTED" ? "down" : "up"} live={breaker.status === "ACTIVE"}>{breaker.status}</Pill> : <Pill>NOT CONNECTED</Pill>}
          <button className="btn primary sm" disabled={reportBusy} onClick={generateReport}><Icon name="shield" size={13} />{reportBusy ? "Generating…" : "Risk Report"}</button>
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
      {tab === "central"        && <RiskDivisionCentral toast={toast} onSelectTab={id => setTab(id)} riskPolicy={riskPolicy} pipeline={pipeline} snapshot={snapshot} breaker={breaker} onClearHalt={handleClearHalt} report={report} />}
      {tab === "pos_risk"       && <RiskAgentDetailPage agentId="pos_risk" pipeline={pipeline} />}
      {tab === "port_risk"      && <RiskAgentDetailPage agentId="port_risk" pipeline={pipeline} />}
      {tab === "event_risk"     && <RiskAgentDetailPage agentId="event_risk" pipeline={pipeline} />}
      {tab === "opts_risk"      && <RiskAgentDetailPage agentId="opts_risk" pipeline={pipeline} />}
      {tab === "compliance"     && <CompliancePage pipeline={pipeline} snapshot={snapshot} />}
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
