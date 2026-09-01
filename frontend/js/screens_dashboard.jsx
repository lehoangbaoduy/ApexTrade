/* ============================================================
   ApexTrade — Dashboard Overview
   ============================================================ */

function KPI({ label, value, delta, dir, sub }) {
  return (
    <div className="panel" style={{ padding: "12px 14px", display: "flex", flexDirection: "column", gap: 7 }}>
      <span className="lbl mono" style={{ fontSize: 9.5, letterSpacing: "0.13em", textTransform: "uppercase", color: "var(--tx-2)" }}>{label}</span>
      <span className="mono" style={{ fontSize: 19, fontWeight: 500, letterSpacing: "-0.01em", color: value === "—" ? "var(--tx-3)" : "var(--tx-0)" }}>{value}</span>
      {delta != null && <span className={"mono " + (dir === "up" ? "up-c" : dir === "down" ? "down-c" : "muted")} style={{ fontSize: 11 }}>{delta}</span>}
      {sub && <span className="faint" style={{ fontSize: 10 }}>{sub}</span>}
    </div>
  );
}

function Dashboard({ agents, consensus, setRoute, goSymbol, toast, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const { breaker: cbStatus, error: cbError } = useCircuitBreakerStatus();
  const pf = usePortfolio();
  const st = pf.get();
  const positions = st.positions;
  const netLiq = pf.netLiq();
  const openPnL = pf.openPnL();

  // Research Confidence (Phase 2 M5, mirrors Analyst Confidence's shape) —
  // equal-weight average across Bull/Bear's own real AgentRun.output.confidence
  // for the currently focused run. Null (never fabricated) until one completes.
  const researchRuns = (pipeline.agentRuns || []).filter(a =>
    (a.agent_id === "bull_researcher" || a.agent_id === "bear_researcher") && typeof a.output?.confidence === "number");
  const researchConf = researchRuns.length
    ? Math.round(researchRuns.reduce((s, a) => s + a.output.confidence, 0) / researchRuns.length)
    : null;

  // Real Anthropic spend/hard-cap state (M5 cost ledger) — GET /api/budget/status.
  // Decimal fields come back as JSON strings, so they're Number()-coerced here.
  const [budget, setBudget] = useState(null); // null = loading
  const [budgetError, setBudgetError] = useState("");
  useEffect(() => {
    let cancelled = false;
    apiRequest("/api/budget/status")
      .then(async res => {
        if (cancelled) return;
        if (res.ok) {
          const body = await res.json();
          setBudget({
            spentUsd: Number(body.spent_usd),
            capUsd: Number(body.cap_usd),
            remainingUsd: Number(body.remaining_usd),
            exhausted: body.exhausted,
          });
        } else setBudgetError("Could not load budget status.");
      })
      .catch(() => { if (!cancelled) setBudgetError("Could not load budget status."); });
    return () => { cancelled = true; };
  }, []);

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h">
        <div className="flx">
          <div className="crumb">Operations / Executive Overview</div>
          <h1>Fund Dashboard</h1>
        </div>
        <div className="row gap8">
          <Pill>Not connected to fund accounting</Pill>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Fund-wide" />

      {/* Hero row */}
      <div className="grid" style={{ gridTemplateColumns: "1.55fr 1fr" }}>
        <Panel className="solid" title="Portfolio Equity" sub="Net Asset Value" right={<Pill>SIMULATED SANDBOX</Pill>}>
          <div className="row between" style={{ alignItems: "flex-end", marginBottom: 10 }}>
            <div>
              <div className="mono" style={{ fontSize: 34, fontWeight: 500, lineHeight: 1, letterSpacing: "-0.02em" }}><LiveNum value={netLiq} fmt={v => fmtUSD(v, 0)} /></div>
              <div className="row gap10" style={{ marginTop: 7 }}>
                <span className="faint" style={{ fontSize: 11.5 }}>No performance history \u2014 fund accounting not connected</span>
              </div>
            </div>
            <div className="row gap16">
              <Stat label="Buying Power" value={fmtUSD(st.cash, 0)} sm />
              <Stat label="Open P&L" value={fmtUSD(openPnL, 0)} sm accent={openPnL >= 0 ? "var(--up)" : "var(--down)"} />
            </div>
          </div>
          <div style={{ height: 196 }}>
            <EmptyState icon="market" text="No equity history to chart yet \u2014 connect fund accounting to see NAV over time." />
          </div>
        </Panel>

        <Panel className="solid" title="AI Market Sentiment" sub="Aggregated" right={<Pill>NOT CONNECTED</Pill>}>
          <EmptyState icon="brain" text="No sentiment reading \u2014 Analyst Division is not connected to a backend or model yet." />
        </Panel>
      </div>

      {/* KPI strip */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(7, 1fr)" }}>
        <KPI label="Open P&L" value={fmtUSD(openPnL, 0)} dir={openPnL >= 0 ? "up" : "down"} sub="simulated sandbox" />
        <KPI label="Buying Power" value={fmtUSD(st.cash, 0)} sub="simulated sandbox" />
        <KPI label="Win Rate" value="—" sub="no trade history" />
        <KPI label="Sharpe" value="—" sub="no return history" />
        <KPI label="Open Positions" value={positions.length} />
        <KPI label="Total Alpha" value="—" sub="Post-Trade Auditor not connected" />
        <KPI
          label="LLM Spend (Month)"
          value={budgetError ? "—" : budget ? `${fmtUSD(budget.spentUsd, 2)} / ${fmtUSD(budget.capUsd, 2)}` : "—"}
          dir={budget?.exhausted ? "down" : null}
          sub={budgetError ? budgetError : budget ? (budget.exhausted ? "hard cap reached" : "Anthropic monthly hard cap") : "loading…"}
        />
      </div>

      {/* Positions + Allocation */}
      <div className="grid" style={{ gridTemplateColumns: "1.5fr 1fr" }}>
        <Panel className="solid" title="Open Positions" sub="Simulated sandbox" right={<button className="btn sm ghost" onClick={() => setRoute && setRoute("options")}>Options Desk <Icon name="chevron" size={11} /></button>} bodyStyle={{ padding: 0 }}>
          <div style={{ overflow: "auto", maxHeight: 290 }}>
            <table className="dt">
              <thead><tr><th>Symbol</th><th>Qty</th><th>Entry</th><th>Mark</th><th>P&L</th></tr></thead>
              <tbody>
                {positions.map((p) => {
                  const pnl = (p.mark - p.entry) * p.qty * 100;
                  return (
                    <tr key={p.id} style={{ cursor: "pointer" }} onClick={() => goSymbol && goSymbol(p.sym, "options")}>
                      <td><div className="col" style={{ gap: 1 }}><span style={{ color: "var(--tx-0)", fontWeight: 500 }}>{p.sym} <span className={p.type === "call" ? "up-c" : "down-c"}>{p.type.toUpperCase()}</span></span><span className="faint" style={{ fontSize: 9.5 }}>${p.strike} · {p.expLabel} · {p.qty > 0 ? "+" : ""}{p.qty}</span></div></td>
                      <td>{Math.abs(p.qty)}</td><td>{p.entry.toFixed(2)}</td><td style={{ color: "var(--tx-0)" }}>{p.mark.toFixed(2)}</td>
                      <td className={pnl >= 0 ? "up-c" : "down-c"}>{fmtUSD(pnl, 0)}</td>
                    </tr>
                  );
                })}
                {!positions.length && <tr><td colSpan="5" style={{ textAlign: "center", color: "var(--tx-2)", padding: 24 }}>No open positions. Trade from the Options Desk.</td></tr>}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel className="solid" title="Intelligence Contribution" sub="By Team" right={<span className="tag">NOT CONNECTED</span>} bodyStyle={{ padding: 0 }}>
          <div style={{ overflowY: "auto", maxHeight: 290 }}>
            {TEAMS.map((team, ti) => (
              <TeamAccordion key={team.id} team={team} defaultOpen={ti === 0} compact />
            ))}
          </div>
          <div className="row between" style={{ padding: "11px 14px", borderTop: "1px solid var(--line)" }}>
            <span className="lbl mono" style={{ fontSize: 9.5 }}>ANALYST CONFIDENCE</span>
            <span className="mono faint" style={{ fontSize: 16 }}>{consensus == null ? "—" : consensus + "%"}</span>
          </div>
          <div className="row between" style={{ padding: "11px 14px", borderTop: "1px solid var(--line)" }}>
            <span className="lbl mono" style={{ fontSize: 9.5 }}>RESEARCH CONFIDENCE</span>
            <span className="mono faint" style={{ fontSize: 16 }}>{researchConf == null ? "—" : researchConf + "%"}</span>
          </div>
        </Panel>
      </div>

      {/* Calendars + risk */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr 1fr" }}>
        <Panel className="solid" title="Economic Calendar" sub="This Week">
          <EmptyState sm icon="alert" text="Not connected \u2014 no market data feed." />
        </Panel>
        <Panel className="solid" title="Earnings Calendar" sub="Upcoming">
          <EmptyState sm icon="alert" text="Not connected \u2014 no market data feed." />
        </Panel>
        <Panel className="solid" title="Risk Snapshot" sub="Circuit Breaker" right={
          cbStatus ? <Pill tone={cbStatus.status === "HALTED" ? "down" : "up"} live={cbStatus.status === "ACTIVE"}>{cbStatus.status}</Pill> : <Pill>NOT CONNECTED</Pill>
        }>
          {cbStatus ? (
            <div className="col" style={{ gap: 8 }}>
              <span style={{ fontSize: 11, color: "var(--tx-1)", lineHeight: 1.5 }}>
                {cbStatus.status === "HALTED" ? (cbStatus.reason || "Halted — no reason recorded.") : "No active halt. New exposure is permitted."}
              </span>
              <Stat label="Since" value={cbStatus.since ? new Date(cbStatus.since).toLocaleString() : "Never tripped"} sm />
            </div>
          ) : <EmptyState sm icon="risk" text={cbError || "Loading circuit breaker status…"} />}
        </Panel>
      </div>
    </div>
  );
}

Object.assign(window, { Dashboard });
