/* ============================================================
   ApexTrade — AI Copilot
   Conversational access to the Apex CIO. No model is connected
   yet — this screen does not fabricate replies; it calls
   window.claude.complete when available and otherwise says so.
   ============================================================ */

const SUGGESTED = [
  "What's our highest-conviction trade right now?",
  "Summarize portfolio risk heading into the next macro print",
  "Which agent is most bullish, and why?",
  "Walk me through the current thesis on my top position",
  "Where is the biggest correlation risk in the book?",
];

// light markdown: **bold** + line breaks
function renderRich(text) {
  return String(text).split("\n").map((line, li) => {
    if (!line.trim()) return <div key={li} style={{ height: "0.5em" }} />;
    const parts = line.split("**");
    return <div key={li}>{parts.map((p, i) => i % 2 ? <b key={i} style={{ color: "var(--tx-0)", fontWeight: 600 }}>{p}</b> : <React.Fragment key={i}>{p}</React.Fragment>)}</div>;
  });
}

// Engineering Handoff §8.24: a compact Committee progress card, real per-
// stage status only — never fabricated timing. Full recommendation detail
// lives on the Trading Workspace's Apex CIO Recommendation panel; this is
// the at-a-glance version for the conversational desk.
function CommitteeProgressCard({ pipeline, focusSymbol }) {
  const p = pipeline || { running: false, symbol: null, stages: [], recommendation: null, halted: null };
  const forThisSymbol = focusSymbol && p.symbol === focusSymbol;
  const rec = forThisSymbol ? p.recommendation : null;
  return (
    <Panel className="solid" title="Committee Progress" sub={focusSymbol ? "Focused on " + focusSymbol : "No system focus set"}>
      {!focusSymbol ? (
        <EmptyState sm icon="scope" text="Set a System Focus symbol to run the Committee." />
      ) : !forThisSymbol && !rec ? (
        <EmptyState sm icon="bolt" text={`No run for ${focusSymbol} yet — use "Run Committee" above.`} />
      ) : (
        <div className="col" style={{ gap: 6 }}>
          {FLOW_STAGES.map(s => {
            const real = (p.stages || []).find(x => x.stage === s.backendKey);
            const st = real ? real.status : "QUEUED";
            const col = st === "FAILED" ? "var(--down)" : st === "COMPLETED" ? "var(--up)"
              : st === "RUNNING" ? "var(--cyan-2)" : "var(--tx-3)";
            return (
              <div key={s.k} className="row between" style={{ opacity: st === "NOT_IMPLEMENTED" ? 0.5 : 1 }}>
                <span className="row gap6"><i style={{ width: 6, height: 6, borderRadius: 6, background: col }} /><span style={{ fontSize: 11 }}>{s.k}</span></span>
                <span className="mono faint" style={{ fontSize: 9.5, color: col }}>{st === "NOT_IMPLEMENTED" ? "not built" : st.toLowerCase()}</span>
              </div>
            );
          })}
          {forThisSymbol && p.halted && (
            <div className="down-c" style={{ fontSize: 10.5, marginTop: 4 }}>Halted: {p.halted.reason}</div>
          )}
          {rec && (
            <div style={{ fontSize: 10.5, color: "var(--warn)", marginTop: 4 }}>{rec.decision} — analysis-only preview, not actionable.</div>
          )}
        </div>
      )}
    </Panel>
  );
}

function AICopilot({ agents, toast, setRoute, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef(null);
  const hasModel = typeof window.claude?.complete === "function";

  useEffect(() => { if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight; }, [msgs, busy]);

  const send = async (text) => {
    const q = (text || input).trim();
    if (!q || busy) return;
    const history = [...msgs, { role: "user", text: q }];
    setMsgs(history); setInput(""); setBusy(true);
    if (!hasModel) {
      setMsgs(m => [...m, { role: "assistant", text: "Apex CIO is not connected to a model yet, so I can't answer this. Once a backend/model is wired up, I'll synthesize live agent intelligence into real answers here." }]);
      setBusy(false);
      return;
    }
    let reply;
    try {
      const convo = history.map(m => `${m.role === "user" ? "Manager" : "Apex CIO"}: ${m.text}`).join("\n");
      reply = await window.claude.complete(`Conversation so far:\n${convo}\n\nApex CIO:`);
      if (!reply || !reply.trim()) reply = "No response from the model.";
    } catch (e) {
      reply = "The model call failed. Please try again.";
    }
    setMsgs(m => [...m, { role: "assistant", text: reply.trim() }]);
    setBusy(false);
  };

  const QUICK = [
    { label: "Risk Division", ico: "risk", go: "risk" },
    { label: "War Room", ico: "war", go: "war" },
    { label: "Workspace", ico: "market", go: "workspace" },
    { label: "Alerts", ico: "alert", go: "alerts" },
  ];

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14, height: "100%", boxSizing: "border-box" }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx"><div className="crumb">Intelligence / Conversational Desk</div><h1>AI Copilot</h1></div>
        <Pill>{hasModel ? "MODEL CONNECTED" : "NOT CONNECTED"}</Pill>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Apex CIO" />

      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "1fr 300px", gap: 14, minHeight: 0 }}>
        {/* conversation */}
        <Panel className="solid" noBody style={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
          <div className="panel-h">
            <span className="brand-mark" style={{ width: 22, height: 22 }}>
              <svg viewBox="0 0 32 32" width="22" height="22"><circle cx="16" cy="16" r="6" fill="#2fe6e6" opacity="0.18" /><circle cx="16" cy="16" r="2.6" fill="#2fe6e6" /></svg>
            </span>
            <span className="ttl">Apex CIO</span><span className="sub">Chief Investment Officer AI</span>
            <div className="right"><span className="tag mono" style={{ fontSize: 9 }}>{hasModel ? "connected" : "no model wired up"}</span></div>
          </div>

          <div ref={scrollRef} style={{ flex: 1, overflowY: "auto", padding: "16px 18px", display: "flex", flexDirection: "column", gap: 14 }}>
            {!msgs.length && (
              <div className="muted" style={{ margin: "auto", textAlign: "center", maxWidth: 320, fontSize: 12, lineHeight: 1.6 }}>
                <Icon name="copilot" size={22} className="faint" style={{ marginBottom: 10 }} />
                <div>{hasModel ? "Ask the Apex CIO about the book, an agent, or a what-if." : "Apex CIO is not connected to a model yet. Wire up a backend to get real answers here."}</div>
              </div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className="row" style={{ gap: 10, alignItems: "flex-start", flexDirection: m.role === "user" ? "row-reverse" : "row" }}>
                <div style={{ width: 28, height: 28, borderRadius: 8, flex: "none", display: "grid", placeItems: "center",
                  background: m.role === "user" ? "var(--bg-4)" : "var(--cyan-soft)", border: "1px solid " + (m.role === "user" ? "var(--line-2)" : "var(--line-cyan)"), color: m.role === "user" ? "var(--tx-1)" : "var(--cyan-2)" }}>
                  {m.role === "user" ? <span className="mono" style={{ fontSize: 10, fontWeight: 600 }}>ME</span> : <Icon name="copilot" size={15} />}
                </div>
                <div style={{ maxWidth: "76%", padding: "10px 13px", borderRadius: 12, fontSize: 12.5, lineHeight: 1.55,
                  background: m.role === "user" ? "var(--bg-3)" : "rgba(47,230,230,0.05)",
                  border: "1px solid " + (m.role === "user" ? "var(--line)" : "var(--line-cyan)"),
                  color: "var(--tx-0)", borderTopRightRadius: m.role === "user" ? 3 : 12, borderTopLeftRadius: m.role === "user" ? 12 : 3 }}>
                  {m.role === "assistant" ? renderRich(m.text) : m.text}
                </div>
              </div>
            ))}
            {busy && (
              <div className="row gap10" style={{ alignItems: "flex-start" }}>
                <div style={{ width: 28, height: 28, borderRadius: 8, flex: "none", display: "grid", placeItems: "center", background: "var(--cyan-soft)", border: "1px solid var(--line-cyan)", color: "var(--cyan-2)" }}><Icon name="copilot" size={15} /></div>
                <div className="wr-typing" style={{ padding: "12px 14px", borderRadius: 12, background: "rgba(47,230,230,0.05)", border: "1px solid var(--line-cyan)" }}><i /><i /><i /></div>
              </div>
            )}
          </div>

          {/* suggested + composer */}
          <div style={{ borderTop: "1px solid var(--line)", padding: "10px 14px 14px" }}>
            {!msgs.length && (
              <div className="row wrap" style={{ gap: 6, marginBottom: 10 }}>
                {SUGGESTED.map(s => <button key={s} className="btn ghost sm" style={{ fontSize: 10.5 }} onClick={() => send(s)}>{s}</button>)}
              </div>
            )}
            <div className="row gap8">
              <label className="tb-search" style={{ maxWidth: "none", flex: 1 }}>
                <Icon name="copilot" size={14} />
                <input value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => e.key === "Enter" && send()} placeholder="Ask the Apex CIO about the book, an agent, or a what-if…" />
              </label>
              <button className="btn primary" onClick={() => send()} disabled={busy} style={{ opacity: busy ? 0.6 : 1 }}><Icon name="bolt" size={13} />Send</button>
            </div>
          </div>
        </Panel>

        {/* context rail */}
        <div className="col" style={{ gap: 14, minHeight: 0, overflowY: "auto" }}>
          <Panel className="solid" title="Live Context" sub="What the CIO sees">
            <EmptyState sm icon="command" text="Not available — CIO is not connected to a backend or model yet." />
          </Panel>

          <CommitteeProgressCard pipeline={pipeline} focusSymbol={focusSymbol} />
          <Panel className="solid" title="All Agents" sub="By division" bodyStyle={{ padding: "10px 14px", overflowY: "auto", maxHeight: 340 }}>
            {TEAMS.map((team, ti) => (
              <div key={team.id} style={{ marginBottom: ti < TEAMS.length - 1 ? 12 : 0, paddingBottom: ti < TEAMS.length - 1 ? 12 : 0, borderBottom: ti < TEAMS.length - 1 ? "1px solid var(--line)" : "none" }}>
                <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 6 }}>{team.name.toUpperCase()}</div>
                <div className="row between" style={{ marginBottom: 5 }}>
                  <span className="row gap6">
                    <span style={{ color: team.leader.hex, fontFamily: "monospace", fontSize: 13 }}>{team.leader.glyph}</span>
                    <span style={{ fontSize: 12, fontWeight: 600 }}>{team.leader.name}</span>
                  </span>
                  <span className="row gap6">
                    <span className="mono faint" style={{ fontSize: 11 }}>—</span>
                    <i style={{ width: 5, height: 5, borderRadius: 5, background: "var(--tx-3)" }} />
                  </span>
                </div>
                {team.members.map(m => (
                  <div key={m.id} className="row between" style={{ padding: "2px 0 2px 12px" }}>
                    <span className="row gap5">
                      <span style={{ color: m.hex, fontFamily: "monospace", fontSize: 11 }}>{m.glyph}</span>
                      <span style={{ fontSize: 11 }}>{m.name}</span>
                    </span>
                    <span className="mono faint" style={{ fontSize: 10 }}>—</span>
                  </div>
                ))}
              </div>
            ))}
          </Panel>
          <Panel className="solid" title="Jump To" sub="Quick actions">
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 8 }}>
              {QUICK.map(q => <button key={q.go} className="btn ghost sm" style={{ justifyContent: "center" }} onClick={() => setRoute && setRoute(q.go)}><Icon name={q.ico} size={12} />{q.label}</button>)}
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { AICopilot });
