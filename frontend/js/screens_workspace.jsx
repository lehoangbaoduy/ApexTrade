/* ============================================================
   ApexTrade — Trading Workspace (Apex CIO decision environment)
   functional: watchlist · drawing tools · indicator library ·
   simulated-market charting. Agent/CIO intelligence panels show
   "Not available" until a backend/model is connected.
   ============================================================ */

// agree: 0 everywhere — no agents are connected yet, so there is no real
// consensus to report (matches the honest default used when a symbol is
// added below, rather than fabricating a starting "agreement" score).
const DEFAULT_WL = [
  { sym: "NVDA", agree: 0 }, { sym: "AAPL", agree: 0 }, { sym: "TSLA", agree: 0 },
  { sym: "MSFT", agree: 0 }, { sym: "AMD", agree: 0 }, { sym: "SPY", agree: 0 },
];

const LAYER_DEFS = [
  { id: "news",  name: "News Analyst",  sub: "News markers · catalysts",   hex: "#56c2f8", glyph: "◢" },
  { id: "tech",  name: "Tech Analyst",  sub: "EMA · S/R zones · trend",    hex: "#4d7ee8", glyph: "◣" },
  { id: "flow",  name: "Flow Analyst",  sub: "Gamma · OI · dealer levels", hex: "#7b8fe8", glyph: "◤" },
  { id: "macro", name: "Macro Analyst", sub: "Earnings · macro events",    hex: "#29b6f6", glyph: "◥" },
];

const TOOLS = [
  { id: "cursor", ico: "scope", name: "Cursor" },
  { id: "trend", ico: "trend", name: "Trend line" },
  { id: "pin", ico: "pin", name: "Horizontal / S-R line" },
  { id: "scope", ico: "grid1", name: "Rectangle zone" },
  { id: "long", ico: "trend", name: "Long position (risk/reward)" },
  { id: "short", ico: "trend", name: "Short position (risk/reward)" },
  { id: "flow", ico: "flow", name: "Fibonacci" },
  { id: "pen", ico: "edit", name: "Freehand draw" },
  { id: "ruler", ico: "scope", name: "Measure" },
  { id: "text", ico: "news", name: "Text note" },
];

const DRAW_COLORS = ["#2fe6e6", "#22d4a0", "#ff5a52", "#56c2f8", "#4d7ee8", "#7b8fe8"];

const PRESETS = {
  "CIO Default": ["utbot", "harmonic", "vwap", "rsi", "ai_conviction"],
  "Reversal Hunter": ["harmonic", "utbot", "ema50", "sma200"],
  "Scalp 1m": ["utbot", "vwap", "rsi", "stoch"],
  "Swing Daily": ["ema50", "sma200", "macd"],
  "Flow Focus": ["vwap", "ivrank", "ai_volforecast"],
  "Macro Lens": ["sma200", "ai_regime", "atr"],
};

const fmtP = (v) => v == null ? "—" : v < 10 ? v.toFixed(4) : v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

// ---- Harmonic scanner panel (pattern detection on simulated chart data) ----
function HarmonicScanner({ harm, stats, sym }) {
  return (
    <Panel className="solid" title="Harmonic Scanner" sub={sym} right={harm ? <Pill tone={harm.bull ? "up" : "down"} live>{harm.bull ? "BULLISH" : "BEARISH"}</Pill> : <Pill>SCANNING</Pill>}>
      {harm ? (
        <>
          <div className="row between" style={{ marginBottom: 12 }}>
            <div className="row gap10">
              <span style={{ fontSize: 22, color: harm.bull ? "var(--up)" : "var(--down)" }}>{harm.glyph}</span>
              <div><div style={{ fontSize: 14, fontWeight: 600 }}>{harm.name}</div><div className="faint mono" style={{ fontSize: 9.5 }}>{harm.bull ? "Bullish reversal" : "Bearish reversal"} · XABCD</div></div>
            </div>
            <RadialGauge value={harm.score} size={54} label="Complete" color={harm.bull ? "var(--up)" : "var(--down)"} thick={5} />
          </div>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: "9px 12px", marginBottom: 12 }}>
            <Stat label="Entry (D)" value={fmtP(harm.entry)} sm />
            <Stat label="PRZ Zone" value={fmtP(harm.prz.lo) + "–" + fmtP(harm.prz.hi)} sm accent="var(--warn)" />
            <Stat label="Stop" value={fmtP(harm.stop)} sm accent="var(--down)" />
            <Stat label="Target T1" value={fmtP(harm.t1)} sm accent="var(--up)" />
          </div>
          <div className="row wrap" style={{ gap: 5 }}>
            {[["AB/XA", harm.ratios.ab], ["BC/AB", harm.ratios.bc], ["CD/BC", harm.ratios.cd], ["AD/XA", harm.ratios.ad]].map(([k, v]) => (
              <span key={k} className="tag mono" style={{ fontSize: 9 }}>{k} <b style={{ color: "var(--tx-0)" }}>{(v || 0).toFixed(3)}</b></span>
            ))}
          </div>
        </>
      ) : <div className="muted" style={{ fontSize: 11, padding: "4px 0 8px", lineHeight: 1.5 }}>No qualified XABCD pattern in the current window. Scanner is monitoring swing structure for completion.</div>}

      <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
        <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 7 }}>PATTERN PERFORMANCE · {sym}</div>
        <table className="dt" style={{ fontSize: 10 }}>
          <thead><tr><th>Pattern</th><th>Trades</th><th>T1%</th><th>T2%</th><th>Avg</th></tr></thead>
          <tbody>
            {stats.rows.map(r => (
              <tr key={r.key}><td style={{ color: "var(--tx-0)" }}><span style={{ color: harm && harm.key === r.key ? "var(--cyan-2)" : "var(--tx-3)", marginRight: 5 }}>{r.glyph}</span>{r.name}</td><td>{r.trades}</td><td className={r.t1s >= 50 ? "up-c" : ""}>{r.t1s}%</td><td>{r.t2s}%</td><td className={r.avg >= 0 ? "up-c" : "down-c"}>{r.avg >= 0 ? "+" : ""}{r.avg}%</td></tr>
            ))}
            <tr style={{ fontWeight: 600 }}><td style={{ color: "var(--tx-0)" }}>Total</td><td>{stats.total.trades}</td><td className="up-c">{stats.total.t1s}%</td><td>{stats.total.t2s}%</td><td className={stats.total.avg >= 0 ? "up-c" : "down-c"}>{stats.total.avg >= 0 ? "+" : ""}{stats.total.avg}%</td></tr>
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function lsGet(k, d) { try { const v = localStorage.getItem("apex_" + k); return v ? JSON.parse(v) : d; } catch { return d; } }
function lsSet(k, v) { try { localStorage.setItem("apex_" + k, JSON.stringify(v)); } catch {} }

function DecisionFlow({ stages = [] }) {
  // Real per-stage status from the backend (QUEUED/RUNNING/COMPLETED/
  // FAILED/NOT_IMPLEMENTED), keyed by FLOW_STAGES.backendKey — never a
  // fabricated progress index. Three of five stages are permanently
  // NOT_IMPLEMENTED this phase and must read as "not built yet", not as
  // "pending" (which would wrongly imply they're coming up next).
  const byBackendKey = Object.fromEntries(stages.map(s => [s.stage, s]));
  return (
    <div className="panel solid" style={{ padding: "10px 16px" }}>
      <div className="row" style={{ gap: 0, alignItems: "stretch", overflowX: "auto" }}>
        {FLOW_STAGES.map((s, i) => {
          const isLast = i === FLOW_STAGES.length - 1;
          const real = byBackendKey[s.backendKey];
          const st = real ? real.status : "QUEUED";
          const active = st === "RUNNING";
          const failed = st === "FAILED";
          const isDone = st === "COMPLETED";
          const notBuilt = st === "NOT_IMPLEMENTED";
          return (
            <React.Fragment key={i}>
              <div className="row gap10" style={{ alignItems: "center", flex: "none", opacity: notBuilt ? 0.55 : 1 }}>
                <div style={{ width: 30, height: 30, borderRadius: 8, display: "grid", placeItems: "center", flex: "none",
                  background: failed ? "rgba(255,90,82,0.14)" : active ? "var(--cyan-soft)" : isDone ? "rgba(43,217,142,0.14)" : "var(--bg-3)",
                  border: (notBuilt ? "1px dashed " : "1px solid ") + (failed ? "rgba(255,90,82,0.4)" : active ? "var(--line-cyan)" : isDone ? "rgba(43,217,142,0.35)" : "var(--line)"),
                  color: failed ? "var(--down)" : active ? "var(--cyan-2)" : isDone ? "var(--up)" : "var(--tx-1)", transition: "all .25s" }}>
                  {failed ? <Icon name="alert" size={14} /> : isDone ? <Icon name="check" size={14} /> : <Icon name={s.ico} size={15} />}
                </div>
                <div>
                  <div style={{ fontSize: 12, fontWeight: 600, color: failed ? "var(--down)" : active ? "var(--cyan-2)" : "var(--tx-0)" }}>{s.k}</div>
                  <div className="faint mono" style={{ fontSize: 9 }}>{notBuilt ? "Not built yet" : s.sub}</div>
                </div>
              </div>
              {!isLast && (
                <div style={{ flex: 1, minWidth: 28, position: "relative", margin: "0 6px", alignSelf: "center", height: 2, background: isDone ? "rgba(43,217,142,0.4)" : "var(--line)" }} />
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}

function Workspace({ agents, onOpenAgent, toast, focus, goOptions, goDiv, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [wl, setWl] = useState(() => lsGet("wl", DEFAULT_WL));
  const [sym, setSym] = useState(() => lsGet("wl", DEFAULT_WL)[0]?.sym || "NVDA");
  const [tf, setTf] = useState("5m");
  const [type, setType] = useState("candles");
  const [layersOn, setLayersOn] = useState({ news: true, tech: true, flow: true, macro: false });
  const [tool, setTool] = useState("cursor");
  const [drawings, setDrawings] = useState([]);
  const [drawColor, setDrawColor] = useState("#2fe6e6");
  const [active, setActive] = useState(() => lsGet("inds_v2", PRESETS["CIO Default"]));
  const [preset, setPreset] = useState("CIO Default");
  const [libOpen, setLibOpen] = useState(false);
  const [addInput, setAddInput] = useState("");
  const [srchOpen, setSrchOpen] = useState(false);
  const geomRef = useRef({});
  const p = pipeline || { running: false, status: null, stages: [], recommendation: null, halted: null };

  useEffect(() => { lsSet("wl", wl); }, [wl]);
  useEffect(() => { lsSet("inds_v2", active); }, [active]);
  useEffect(() => {
    if (focus && focus.sym) {
      setWl(w => w.some(x => x.sym === focus.sym) ? w : [{ sym: focus.sym, agree: 0 }, ...w]);
      setSym(focus.sym);
    }
  }, [focus]);
  useEffect(() => { setDrawings([]); }, [sym, tf]); // reset annotations when instrument changes

  const base = useMemo(() => { const w = wl.find(w => w.sym === sym); return hashBase(sym); }, [sym, wl]);
  const candles = useMemo(() => genCandles(170, Math.round(base) + ["1m", "5m", "15m", "1H", "1D"].indexOf(tf), base, { "1m": .008, "5m": .013, "15m": .02, "1H": .03, "1D": .05 }[tf]), [sym, tf, base]);
  const last = candles[candles.length - 1];
  const chg = (last.c - candles[0].c) / candles[0].c * 100;

  // ---- agent intelligence layers (zones / levels / markers) — decorative until agents are connected ----
  const layers = useMemo(() => {
    const lo = Math.min(...candles.map(d => d.l)), hi = Math.max(...candles.map(d => d.h)), lc = last.c, rng = hi - lo;
    const zones = [], hlines = [], markers = [];
    if (layersOn.tech) {
      zones.push({ from: lo + rng * 0.06, to: lo + rng * 0.16, color: "#4d7ee8", label: "SUPPORT" });
      zones.push({ from: hi - rng * 0.15, to: hi - rng * 0.05, color: "#4d7ee8", label: "RESISTANCE" });
    }
    if (layersOn.flow) {
      hlines.push({ price: lc * 1.014, color: "#7b8fe8", label: "CALL WALL" });
      hlines.push({ price: lc * 0.993, color: "#7b8fe8", label: "γ FLIP", dash: [2, 3] });
      hlines.push({ price: lc * 0.972, color: "#7b8fe8", label: "PUT WALL" });
    }
    return { zones, hlines, markers };
  }, [candles, layersOn]);

  // ---- indicator render payloads (real math on simulated candles) ----
  const overlays = useMemo(() => {
    const m = new Map();
    active.forEach(id => { const r = computeRender(id, candles); if (r.overlay) m.set(r.overlay.label, r.overlay); });
    return [...m.values()];
  }, [active, candles]);
  const bands = useMemo(() => active.map(id => computeRender(id, candles).band).filter(Boolean), [active, candles]);
  const paneInds = active.filter(id => { const k = indById(id)?.kind; return k === "pane" || k === "ai"; });

  const utbotOn = active.includes("utbot");
  const harmonicOn = active.includes("harmonic");
  const ut = useMemo(() => utBot(candles, 1, 10), [candles]);
  const harm = useMemo(() => harmonicOn ? detectHarmonic(candles) : null, [candles, harmonicOn]);
  const hstats = useMemo(() => harmonicStats(sym), [sym]);

  // ---- CIO blend: agents (not connected) + active indicators (real, simulated data) ----
  const cio = useMemo(() => {
    const evals = active.map(id => ({ id, ...evalIndicator(id, candles), ind: indById(id) }));
    let bull = 0, bear = 0;
    evals.forEach(e => { if (e.state === "bull") bull++; else if (e.state === "bear") bear++; });
    const indScore = evals.length ? Math.round(50 + (bull - bear) / evals.length * 50) : null;
    return { agentScore: null, indScore, conviction: indScore, evals, bull, bear };
  }, [active, candles]);

  const addTicker = () => {
    const s = addInput.trim().toUpperCase();
    if (!s || wl.some(w => w.sym === s)) { setAddInput(""); return; }
    setWl(w => [{ sym: s, agree: 0 }, ...w]); setSym(s); setAddInput("");
    toast && toast(`Added ${s} to watchlist`);
  };
  const addSym = (s) => {
    if (!wl.some(w => w.sym === s)) { setWl(w => [{ sym: s, agree: 0 }, ...w]); toast && toast(`Added ${s} to watchlist`); }
    setSym(s); setAddInput(""); setSrchOpen(false);
  };
  const removeTicker = (s) => { setWl(w => w.filter(x => x.sym !== s)); if (sym === s) setSym(wl.find(x => x.sym !== s)?.sym || ""); toast && toast(`Removed ${s}`); };
  const applyPreset = (name) => { setActive(PRESETS[name]); setPreset(name); toast && toast(`Preset "${name}" applied`); };
  const addInd = id => { setActive(a => a.includes(id) ? a : [...a, id]); setPreset("Custom"); };
  const removeInd = id => { setActive(a => a.filter(x => x !== id)); setPreset("Custom"); };

  return (
    <div className="page enter" style={{ height: "100%", display: "flex", flexDirection: "column", gap: 12, boxSizing: "border-box" }}>
      <div className="row between" style={{ flexWrap: "wrap", gap: 10 }}>
        <div><div className="crumb">Operations / Apex CIO Decision Environment</div><h1 style={{ fontSize: 18 }}>Trading Workspace</h1></div>
        <div className="row gap8">
          <div className="seg">{["candles", "heikin", "line", "area"].map(t => <button key={t} className={type === t ? "on" : ""} onClick={() => setType(t)}>{t === "candles" ? "Candle" : t === "heikin" ? "HA" : t[0].toUpperCase() + t.slice(1)}</button>)}</div>
          <div className="seg">{["1m", "5m", "15m", "1H", "1D"].map(t => <button key={t} className={tf === t ? "on" : ""} onClick={() => setTf(t)}>{t}</button>)}</div>
          <button className="btn sm primary" onClick={() => setLibOpen(true)}><Icon name="layers" size={12} />Indicators<span className="mono" style={{ opacity: 0.7 }}>· {active.length}</span></button>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline}
        scope="Apex CIO" note="Charts browse freely; the CIO scores the focused symbol" />

      <DecisionFlow stages={p.symbol === focusSymbol ? p.stages : []} />

      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "196px minmax(0,1fr) 352px", gap: 12, minHeight: 0 }}>
        {/* LEFT rail */}
        <div className="col" style={{ gap: 12, minHeight: 0 }}>
          <Panel className="solid" noBody style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 0 }}>
            <div className="panel-h"><span className="ttl">Watchlist</span><span className="sub">{wl.length} symbols</span></div>
            <div style={{ position: "relative", padding: "8px 10px", borderBottom: "1px solid var(--line)", flex: "none" }}>
              <label className="tb-search" style={{ maxWidth: "none", padding: "5px 9px" }}>
                <Icon name="search" size={13} />
                <input value={addInput} onChange={e => { setAddInput(e.target.value); setSrchOpen(true); }} onFocus={() => setSrchOpen(true)}
          onKeyDown={e => { if (e.key === "Enter") { const v = addInput.trim().toUpperCase(); const m = searchUniverse(addInput).filter(s => !wl.some(w => w.sym === s.sym)); if (m[0]) addSym(m[0].sym); else if (v) addSym(v); } if (e.key === "Escape") setSrchOpen(false); }}
                  placeholder="Search stocks & ETFs…" style={{ fontSize: 11.5 }} />
              </label>
              {srchOpen && (
                <>
                  <div style={{ position: "fixed", inset: 0, zIndex: 20 }} onClick={() => setSrchOpen(false)} />
                  <div className="panel solid enter" style={{ position: "absolute", top: "100%", left: 10, right: 10, zIndex: 21, marginTop: 3, maxHeight: 304, overflowY: "auto", boxShadow: "var(--sh-2)", animationDuration: "0.12s" }}>
                    {addInput.trim() && !UNIV_MAP[addInput.trim().toUpperCase()] && !wl.some(w => w.sym === addInput.trim().toUpperCase()) && (
                      <div className="row between wl-row" onClick={() => addSym(addInput.trim().toUpperCase())} style={{ padding: "8px 10px", borderBottom: "1px solid var(--line)", cursor: "pointer", gap: 8, background: "var(--cyan-soft)" }}>
                        <span className="row gap6"><Icon name="plus" size={12} className="cyan-c" /><span className="mono" style={{ fontSize: 11.5, fontWeight: 600, color: "var(--cyan-2)" }}>{addInput.trim().toUpperCase()}</span></span>
                        <span className="faint" style={{ fontSize: 9.5 }}>Add custom symbol</span>
                      </div>
                    )}
                    {searchUniverse(addInput).filter(s => !wl.some(w => w.sym === s.sym)).slice(0, 12).map(s => {
                      const cm = CLASS_META[s.class];
                      return (
                        <div key={s.sym} className="row between wl-row" onClick={() => addSym(s.sym)} style={{ padding: "7px 10px", borderBottom: "1px solid var(--line)", cursor: "pointer", gap: 8 }}>
                          <div style={{ minWidth: 0 }}>
                            <div className="row gap6"><span className="mono" style={{ fontSize: 11.5, fontWeight: 600, color: "var(--tx-0)" }}>{s.sym}</span><span style={{ fontSize: 7.5, fontFamily: "var(--mono)", color: cm.color, border: "1px solid " + cm.color + "44", borderRadius: 3, padding: "0 3px" }}>{cm.short}</span></div>
                            <div className="faint" style={{ fontSize: 9.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: 130 }}>{s.name}</div>
                          </div>
                          <span className="mono faint" style={{ fontSize: 10, flex: "none" }}>{fmtP(s.px)}</span>
                        </div>
                      );
                    })}
                    {searchUniverse(addInput).filter(s => !wl.some(w => w.sym === s.sym)).length === 0 && !addInput.trim() && <div className="muted" style={{ padding: 14, fontSize: 11, textAlign: "center" }}>All universe symbols added.</div>}
                  </div>
                </>
              )}
            </div>
            <div style={{ overflowY: "auto", flex: 1 }}>
              {wl.map(w => {
                const meta = symMeta(w.sym);
                const sd = genCandles(20, Math.round(hashBase(w.sym)), hashBase(w.sym), 0.02).map(d => d.c);
                const rchg = (sd[sd.length - 1] - sd[0]) / sd[0] * 100;
                const cm = CLASS_META[meta.class];
                return (
                  <div key={w.sym} onClick={() => setSym(w.sym)} className="wl-row" style={{ padding: "8px 12px", borderBottom: "1px solid var(--line)", cursor: "pointer", background: sym === w.sym ? "var(--cyan-soft)" : "transparent" }}>
                    <div className="row between" style={{ marginBottom: 4 }}>
                      <span className="row gap6" style={{ minWidth: 0 }}>
                        <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: sym === w.sym ? "var(--cyan-2)" : "var(--tx-0)" }}>{w.sym}</span>
                        <i style={{ width: 4, height: 4, borderRadius: 4, background: cm.color, flex: "none" }} title={cm.label} />
                      </span>
                      <span className="mono" style={{ fontSize: 11, color: "var(--tx-0)" }}>{fmtP(meta.px)}</span>
                    </div>
                    <div className="row between">
                      <span className="faint mono" style={{ fontSize: 9 }}>agent read: —</span>
                      <span className="row gap6">
                        <span className={"mono " + (rchg >= 0 ? "up-c" : "down-c")} style={{ fontSize: 10 }}>{fmtPct(rchg)}</span>
                        <Spark data={sd} w={34} h={16} color={rchg >= 0 ? "var(--up)" : "var(--down)"} />
                        <button className="iconbtn wl-x" style={{ width: 16, height: 16, opacity: 0 }} title="Remove" onClick={e => { e.stopPropagation(); removeTicker(w.sym); }}><Icon name="x" size={10} /></button>
                      </span>
                    </div>
                  </div>
                );
              })}
              {!wl.length && <div className="muted" style={{ padding: 20, fontSize: 11, textAlign: "center" }}>No symbols. Search above.</div>}
            </div>
          </Panel>
          <Panel className="solid" title="Drawing Tools" right={<button className="btn sm ghost" style={{ padding: "2px 7px" }} onClick={() => setDrawings([])} title="Clear all">Clear</button>} bodyStyle={{ padding: 10 }}>
            <div className="grid" style={{ gridTemplateColumns: "repeat(5,1fr)", gap: 6 }}>
              {TOOLS.map(t => <button key={t.id} className="iconbtn" title={t.name} onClick={() => setTool(t.id)} style={{ width: "100%", height: 30, border: "1px solid " + (tool === t.id ? "var(--line-cyan)" : "var(--line)"), background: tool === t.id ? "var(--cyan-soft)" : "var(--bg-2)", color: tool === t.id ? "var(--cyan-2)" : "var(--tx-1)" }}>{t.id === "long" ? <span style={{ fontSize: 11, fontWeight: 700, color: "var(--up)" }}>L</span> : t.id === "short" ? <span style={{ fontSize: 11, fontWeight: 700, color: "var(--down)" }}>S</span> : t.id === "pin" ? <span style={{ fontSize: 13, fontWeight: 700 }}>—</span> : <Icon name={t.ico} size={14} />}</button>)}
            </div>
            <div className="row between" style={{ marginTop: 9, paddingTop: 9, borderTop: "1px solid var(--line)" }}>
              <span className="row" style={{ gap: 5 }}>{DRAW_COLORS.map(c => <button key={c} onClick={() => setDrawColor(c)} title={c} style={{ width: 16, height: 16, borderRadius: 5, background: c, border: drawColor === c ? "2px solid var(--tx-0)" : "2px solid transparent", cursor: "pointer", padding: 0 }} />)}</span>
              <span className="mono faint" style={{ fontSize: 9 }}>{drawings.length} drawn</span>
            </div>
            <div className="mono faint" style={{ fontSize: 9, marginTop: 7, textAlign: "center", lineHeight: 1.4 }}>{tool === "cursor" ? "Pick a tool, then drag on the chart. Click a drawing to delete." : TOOLS.find(t => t.id === tool)?.name}</div>
          </Panel>
          <Panel className="solid" title="Chart Presets" bodyStyle={{ padding: 0 }}>
            {Object.keys(PRESETS).map((p, i) => <div key={p} onClick={() => applyPreset(p)} className="row between" style={{ padding: "7px 12px", borderBottom: i < Object.keys(PRESETS).length - 1 ? "1px solid var(--line)" : "none", cursor: "pointer", fontSize: 11.5, color: preset === p ? "var(--cyan-2)" : "var(--tx-1)" }}>{p}{preset === p && <Icon name="check" size={12} />}</div>)}
          </Panel>
        </div>

        {/* CENTER */}
        <div className="col" style={{ gap: 12, minHeight: 0 }}>
          <div className="panel solid row" style={{ padding: "8px 10px", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <span className="lbl mono" style={{ fontSize: 9, color: "var(--tx-2)", letterSpacing: "0.12em" }}>AGENT LAYERS</span>
            {LAYER_DEFS.map(l => {
              const on = layersOn[l.id];
              return (
                <button key={l.id} onClick={() => setLayersOn(s => ({ ...s, [l.id]: !s[l.id] }))} className="row gap6" title={l.sub}
                  style={{ border: "1px solid " + (on ? l.hex + "66" : "var(--line)"), background: on ? l.hex + "14" : "transparent", borderRadius: 6, padding: "4px 9px", cursor: "pointer", color: on ? "var(--tx-0)" : "var(--tx-2)", fontFamily: "var(--sans)", fontSize: 11 }}>
                  <span style={{ color: l.hex, fontFamily: "monospace", fontSize: 11 }}>{l.glyph}</span>{l.name}
                  <i style={{ width: 5, height: 5, borderRadius: 5, background: on ? l.hex : "var(--tx-3)", boxShadow: on ? `0 0 6px ${l.hex}` : "none" }} />
                </button>
              );
            })}
            <div className="row gap6" style={{ marginLeft: "auto" }}>
              <span className="mono" style={{ fontSize: 16, fontWeight: 600 }}>{sym || "—"}</span>
              <span className="mono" style={{ fontSize: 13, color: "var(--tx-0)" }}>{last.c.toFixed(2)}</span>
              <span className={"mono " + (chg >= 0 ? "up-c" : "down-c")} style={{ fontSize: 12 }}>{fmtPct(chg)}</span>
              <button className={"btn sm " + (focusSymbol === sym ? "primary" : "ghost")} title="Set as the system-wide focus symbol" onClick={() => { setFocusSymbol && setFocusSymbol(sym); toast && toast(`System focus set to ${sym}`); }}>
                <Icon name="scope" size={12} />{focusSymbol === sym ? "Focused" : "Focus"}
              </button>
            </div>
          </div>

          <Panel className="solid" noBody style={{ flex: 1, display: "flex", flexDirection: "column", minHeight: 220 }}>
            {/* active indicator chips */}
            {active.length > 0 && (
              <div className="row wrap" style={{ gap: 5, padding: "7px 10px", borderBottom: "1px solid var(--line)" }}>
                {active.map(id => { const ind = indById(id); const ev = evalIndicator(id, candles); const ai = ind.kind === "ai"; const col = ev.state === "bull" ? "var(--up)" : ev.state === "bear" ? "var(--down)" : ev.state === "warn" ? "var(--warn)" : "var(--tx-2)";
                  return <span key={id} className="row gap6" style={{ fontFamily: "var(--mono)", fontSize: 9.5, border: "1px solid " + (ai ? "var(--line-cyan)" : "var(--line)"), background: ai ? "rgba(47,230,230,0.06)" : "var(--bg-2)", borderRadius: 5, padding: "2px 6px", color: ai ? "var(--cyan-2)" : "var(--tx-1)" }}>
                    {ai && "◇"}{ind.name}<b style={{ color: col }}>{ev.reading}</b><button className="iconbtn" style={{ width: 13, height: 13 }} onClick={() => removeInd(id)}><Icon name="x" size={8} /></button></span>; })}
              </div>
            )}
            <div style={{ flex: 1, minHeight: 0, position: "relative" }}>
              <CandleChart candles={candles} type={type} overlays={overlays} bands={bands} layers={layers} showVol accent="#2fe6e6" geomRef={geomRef}
                signals={utbotOn ? ut.signals : []} utStop={utbotOn ? ut.stop : null} harmonic={harmonicOn ? harm : null} />
              <DrawingLayer tool={tool} drawings={drawings} setDrawings={setDrawings} geomRef={geomRef} color={drawColor} />
              <span className="tag mono" style={{ position: "absolute", top: 8, left: 8, fontSize: 8, background: "var(--bg-1)" }}>SIMULATED CHART DATA</span>
            </div>
            {paneInds.map(id => <IndicatorPane key={id} id={id} candles={candles} onRemove={removeInd} />)}
          </Panel>

          <Panel className="solid" title="Intelligence Timeline" sub="Agents → CIO" right={<Pill>NOT CONNECTED</Pill>} bodyStyle={{ padding: 0 }}>
            {INTEL.length ? null : <EmptyState icon="copilot" text="No agent intelligence yet — agents are not wired up to a backend or model." />}
          </Panel>
        </div>

        {/* RIGHT rail */}
        <div className="col" style={{ gap: 12, minHeight: 0, overflowY: "auto" }}>
          {harmonicOn && <HarmonicScanner harm={harm} stats={hstats} sym={sym} />}
          {(() => {
            const forThisSymbol = focusSymbol && p.symbol === focusSymbol;
            const rec = forThisSymbol ? p.recommendation : null;
            const activeStage = p.running ? (p.stages || []).find(s => s.status === "RUNNING") : null;
            const stageLabel = activeStage ? pipelineStageLabel(activeStage.stage) : "Queued…";
            const pillLabel = !focusSymbol ? "NO FOCUS SET"
              : forThisSymbol && p.running ? "RUNNING"
              : forThisSymbol && p.halted ? "HALTED"
              : rec ? "NO_TRADE · PREVIEW"
              : "NOT RUN YET";
            return (
              <Panel className="solid" title="Apex CIO Recommendation" sub={focusSymbol ? "Focused on " + focusSymbol : "No system focus set"}
                right={<Pill tone={forThisSymbol && p.halted ? "down" : rec ? "up" : ""}>{pillLabel}</Pill>}>
                {!focusSymbol ? (
                  <EmptyState icon="scope" text="No symbol focused yet — set a System Focus symbol in the top bar or click Focus on a chart." />
                ) : rec ? (
                  <div>
                    <div className="row between" style={{ marginBottom: 6 }}>
                      <span className="mono" style={{ fontSize: 12, fontWeight: 600 }}>{rec.decision}</span>
                      <span className="faint" style={{ fontSize: 10.5 }}>Confidence {rec.confidence}%</span>
                    </div>
                    <p className="muted" style={{ fontSize: 11.5, lineHeight: 1.6, margin: "0 0 8px" }}>{rec.thesis}</p>
                    <div style={{ padding: "7px 10px", borderRadius: 6, background: "rgba(245,176,35,0.08)", border: "1px solid rgba(245,176,35,0.3)", marginBottom: 8 }}>
                      <span style={{ fontSize: 10.5, color: "var(--warn)" }}>
                        Analysis-only preview — not actionable. Only Analysis + CIO Review have run this phase;
                        Research Debate, Risk Approval, and Trade Construction aren't built yet.
                      </span>
                    </div>
                    <div className="faint" style={{ fontSize: 9.5, lineHeight: 1.6 }}>
                      Stage coverage: {Object.entries(rec.stage_coverage).map(([k, v]) => `${pipelineStageLabel(k)}: ${v}`).join(" · ")}
                    </div>
                  </div>
                ) : (
                  <EmptyState icon="command" text={`No recommendation for ${focusSymbol} yet — run the Committee below.`} />
                )}
                <div className="row gap8" style={{ marginTop: 12 }}>
                  <button className="btn primary flx" style={{ justifyContent: "center", opacity: p.running || !focusSymbol ? 0.55 : 1 }} disabled={p.running || !focusSymbol} onClick={() => runPipeline && runPipeline(focusSymbol)}>
                    <Icon name="bolt" size={13} />{forThisSymbol && p.running ? stageLabel : "Run Committee"}
                  </button>
                </div>
                {forThisSymbol && p.halted && <div style={{ marginTop: 8, padding: "7px 10px", borderRadius: 6, background: "rgba(255,90,82,0.08)", border: "1px solid rgba(255,90,82,0.3)" }}>
                  <span className="down-c" style={{ fontSize: 10.5 }}>Halted at {p.halted.at}: {p.halted.reason}</span>
                </div>}
                <div className="faint" style={{ fontSize: 10, marginTop: 8, lineHeight: 1.5 }}>
                  Runs the real Analyst Division (3 active specialists — news, tech, macro; flow is paused) and a minimal CIO review via <span className="mono">POST /api/pipeline/runs</span>.
                  Research Debate, Risk Approval, and Trade Construction arrive in later phases — no order is ever placed this phase.
                </div>
              </Panel>
            );
          })()}

          {/* CIO INDICATOR APPLICATION — the blend */}
          <Panel className="solid" title="CIO Indicator Application" sub="Agents + Indicators" right={<span className="tag">BLEND</span>}>
            <div className="row gap10" style={{ marginBottom: 10 }}>
              <div className="col flx center" style={{ gap: 3, padding: "8px 6px", borderRadius: 8, background: "var(--bg-2)" }}>
                <span className="mono" style={{ fontSize: 17, color: "var(--tx-3)" }}>—</span><span className="lbl mono" style={{ fontSize: 8 }}>AGENTS · NOT CONNECTED</span>
              </div>
              <div className="col center" style={{ justifyContent: "center" }}><Icon name="plus" size={14} className="faint" /></div>
              <div className="col flx center" style={{ gap: 3, padding: "8px 6px", borderRadius: 8, background: "var(--bg-2)" }}>
                <span className="mono" style={{ fontSize: 17, color: cio.indScore == null ? "var(--tx-3)" : cio.indScore >= 50 ? "var(--up)" : "var(--down)" }}>{cio.indScore == null ? "—" : cio.indScore}</span><span className="lbl mono" style={{ fontSize: 8 }}>INDICATORS (SIMULATED)</span>
              </div>
              <div className="col center" style={{ justifyContent: "center" }}><span className="faint" style={{ fontSize: 14 }}>=</span></div>
              <div className="col flx center" style={{ gap: 3, padding: "8px 6px", borderRadius: 8, background: "var(--bg-2)", border: "1px solid var(--line)" }}>
                <span className="mono" style={{ fontSize: 17, color: cio.conviction == null ? "var(--tx-3)" : "var(--cyan-2)" }}>{cio.conviction == null ? "—" : cio.conviction}</span><span className="lbl mono" style={{ fontSize: 8 }}>CONVICTION</span>
              </div>
            </div>
            <div className="mono faint" style={{ fontSize: 9.5, marginBottom: 8, paddingBottom: 8, borderBottom: "1px solid var(--line)" }}>
              {cio.evals.length ? `${cio.bull} bullish · ${cio.bear} bearish · ${cio.evals.length - cio.bull - cio.bear} neutral across ${cio.evals.length} active indicators (simulated chart data). Agent layer not connected.` : "No indicators active."}
            </div>
            <div style={{ maxHeight: 168, overflowY: "auto" }}>
              {cio.evals.map(e => { const ai = e.ind.kind === "ai"; const col = e.state === "bull" ? "var(--up)" : e.state === "bear" ? "var(--down)" : e.state === "warn" ? "var(--warn)" : "var(--tx-2)";
                return (
                  <div key={e.id} className="row between" style={{ padding: "5px 0" }}>
                    <span className="row gap6" style={{ fontSize: 11 }}>{ai && <span className="cyan-c">◇</span>}{e.ind.name}</span>
                    <span className="mono" style={{ fontSize: 10, color: col, display: "inline-flex", alignItems: "center", gap: 5 }}><i style={{ width: 5, height: 5, borderRadius: 5, background: col }} />{e.reading}</span>
                  </div>
                );
              })}
              {!cio.evals.length && <div className="muted" style={{ fontSize: 11, padding: 8 }}>No indicators active. Add indicators to see a technical signal blend.</div>}
            </div>
          </Panel>

          <Panel className="solid" title="Signal Contribution" sub="All divisions · click to navigate">
            {TEAMS.map((team, ti) => {
              const leader = team.leader;
              const divRouteMap = { analyst: "analyst", research: "research", risk: "risk", trading: "trading" };
              const divRoute = divRouteMap[team.id] || team.id;
              return (
                <div key={team.id} style={{ marginBottom: 10, paddingBottom: 10, borderBottom: ti < TEAMS.length - 1 ? "1px solid var(--line)" : "none" }}>
                  <div className="row between" style={{ marginBottom: 5, cursor: "pointer" }}
                    onClick={() => goDiv && goDiv(divRoute)}>
                    <span className="row gap8">
                      <span style={{ color: leader.hex, fontFamily: "monospace", fontSize: 13 }}>{leader.glyph}</span>
                      <b style={{ fontSize: 11.5 }}>{leader.name}</b>
                      <span className="tag" style={{ fontSize: 8 }}>{team.stage}</span>
                    </span>
                    <span className="mono faint row gap5" style={{ fontSize: 11 }}>
                      — <span style={{ fontSize: 9, opacity: 0.6 }}>→</span>
                    </span>
                  </div>
                  {team.members.slice(0, 5).map(m => {
                    const isAnalyst = !!agents.find(a => a.id === m.id);
                    const handleClick = () => {
                      if (isAnalyst && onOpenAgent) onOpenAgent(m.id);
                      else if (goDiv) goDiv(divRoute);
                    };
                    return (
                      <div key={m.id} className="row between"
                        style={{ padding: "3px 0 3px 12px", cursor: "pointer" }}
                        onClick={handleClick}>
                        <span className="row gap6">
                          <span style={{ color: m.hex, fontFamily: "monospace", fontSize: 11 }}>{m.glyph}</span>
                          <span style={{ fontSize: 11 }}>{m.name}</span>
                        </span>
                        <div className="meter" style={{ width: 36, height: 3 }}><i style={{ width: "0%", background: m.hex }} /></div>
                      </div>
                    );
                  })}
                  {team.members.length > 5 && <div className="faint" style={{ paddingLeft: 12, fontSize: 9.5, cursor: "pointer" }} onClick={() => goDiv && goDiv(divRoute)}>+{team.members.length - 5} more agents →</div>}
                  {team.members.length === 0 && <div className="faint" style={{ paddingLeft: 12, fontSize: 10, cursor: "pointer" }} onClick={() => goDiv && goDiv(divRoute)}>View division →</div>}
                </div>
              );
            })}
          </Panel>

          <Panel className="solid" title="Explainability Center" sub="Why?">
            <EmptyState sm icon="copilot" text="No trade thesis to explain — the Apex CIO is not connected to a backend or model yet." />
          </Panel>
        </div>
      </div>

      {libOpen && <IndicatorLibrary active={active} onAdd={addInd} onRemove={removeInd} onClose={() => setLibOpen(false)} agents={agents} />}
    </div>
  );
}

Object.assign(window, { Workspace });
