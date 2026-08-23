/* ============================================================
   ApexTrade — Indicator library, panes, drawing tools, CIO application
   ============================================================ */

// ---- Indicator catalog (TradingView-style) ----
// kind: overlay | band | pane | ai   ·  agents: which specialists use it
const INDICATOR_CATALOG = [
  // Trend
  { id: "ema20", name: "EMA 20", cat: "Trend", kind: "overlay", color: "#4d7ee8", agents: ["tech"], success: 64, cond: "Trending markets" },
  { id: "ema50", name: "EMA 50", cat: "Trend", kind: "overlay", color: "#4d7ee8", agents: ["tech"], success: 61, cond: "Trending markets" },
  { id: "sma200", name: "SMA 200", cat: "Trend", kind: "overlay", color: "#9aa7bd", agents: ["tech", "macro"], success: 58, cond: "Macro trend" },
  { id: "vwap", name: "VWAP", cat: "Trend", kind: "overlay", color: "#4d7ee8", agents: ["tech", "flow"], success: 66, cond: "Intraday" },
  { id: "supertrend", name: "Supertrend", cat: "Trend", kind: "overlay", color: "#2bd98e", agents: ["tech"], success: 63, cond: "Strong trends" },
  { id: "ichimoku", name: "Ichimoku Cloud", cat: "Trend", kind: "overlay", color: "#7ce0d3", agents: ["tech"], success: 60, cond: "Swing trades" },
  // Momentum
  { id: "rsi", name: "RSI (14)", cat: "Momentum", kind: "pane", color: "#5aa0ff", agents: ["tech", "news"], success: 63, cond: "Range / reversal" },
  { id: "macd", name: "MACD", cat: "Momentum", kind: "pane", color: "#4d7ee8", agents: ["tech"], success: 62, cond: "Trend shifts" },
  { id: "stoch", name: "Stochastic", cat: "Momentum", kind: "pane", color: "#4d7ee8", agents: ["tech"], success: 59, cond: "Overbought/sold" },
  // Volatility
  { id: "atr", name: "ATR", cat: "Volatility", kind: "pane", color: "#f5b023", agents: ["tech", "flow"], success: 57, cond: "Stops / sizing" },
  { id: "boll", name: "Bollinger Bands", cat: "Volatility", kind: "band", color: "#4d7ee8", agents: ["tech"], success: 61, cond: "Mean reversion" },
  { id: "keltner", name: "Keltner Channels", cat: "Volatility", kind: "band", color: "#4d7ee8", agents: ["tech"], success: 58, cond: "Breakouts" },
  // Volume
  { id: "obv", name: "OBV", cat: "Volume", kind: "pane", color: "#2bd98e", agents: ["tech"], success: 60, cond: "Confirmation" },
  { id: "mfi", name: "Money Flow", cat: "Volume", kind: "pane", color: "#33d98e", agents: ["flow"], success: 62, cond: "Flow shifts" },
  { id: "volprofile", name: "Volume Profile", cat: "Volume", kind: "level", color: "#9aa7bd", agents: ["tech", "flow"], success: 64, cond: "S/R mapping" },
  // Options
  { id: "ivrank", name: "IV Rank", cat: "Options", kind: "pane", color: "#7b8fe8", agents: ["flow"], success: 65, cond: "Premium timing" },
  { id: "oi", name: "Open Interest", cat: "Options", kind: "level", color: "#7b8fe8", agents: ["flow"], success: 63, cond: "Positioning" },
  { id: "gex", name: "Gamma Exposure", cat: "Options", kind: "level", color: "#7b8fe8", agents: ["flow"], success: 71, cond: "Squeeze / pinning" },
  { id: "pcr", name: "Put/Call Ratio", cat: "Options", kind: "pane", color: "#7b8fe8", agents: ["flow"], success: 60, cond: "Sentiment" },
  // AI (CIO native)
  { id: "ai_conviction", name: "AI Conviction Score", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio"], success: 78, cond: "All regimes" },
  { id: "ai_regime", name: "Market Regime Score", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio", "macro"], success: 74, cond: "Regime shifts" },
  { id: "ai_consensus", name: "Agent Consensus Score", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio"], success: 76, cond: "All regimes" },
  { id: "ai_news", name: "News Impact Score", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio", "news"], success: 69, cond: "Event-driven" },
  { id: "ai_volforecast", name: "Volatility Forecast", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio", "flow"], success: 67, cond: "Vol regimes" },
  { id: "ai_pop", name: "Probability of Profit", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio"], success: 72, cond: "Trade sizing" },
  { id: "ai_risk", name: "AI Risk Meter", cat: "AI Indicators", kind: "ai", color: "#2fe6e6", agents: ["cio"], success: 70, cond: "Risk control" },
  // Signals & Patterns (TradingView-style)
  { id: "utbot", name: "UT Bot Alerts", cat: "Signals & Patterns", kind: "signal", color: "#f5b023", agents: ["tech"], success: 67, cond: "Trend / breakout" },
  { id: "harmonic", name: "Harmonic Patterns", cat: "Signals & Patterns", kind: "pattern", color: "#ff5a52", agents: ["tech"], success: 64, cond: "Reversal zones" },
];
const CATS = ["Signals & Patterns", "Trend", "Momentum", "Volatility", "Volume", "Options", "AI Indicators"];
const indById = id => INDICATOR_CATALOG.find(x => x.id === id);

// deterministic base price for an arbitrary symbol
function hashBase(sym) {
  let h = 0; for (let i = 0; i < sym.length; i++) h = (h * 31 + sym.charCodeAt(i)) >>> 0;
  return 40 + (h % 560);
}

// ---- synthetic AI series from candles (plausible, deterministic) ----
function aiSeries(id, candles) {
  const r = rsiSeries(candles, 14);
  const closes = candles.map(c => c.c);
  const mn = Math.min(...closes), mx = Math.max(...closes);
  const norm = closes.map(c => (c - mn) / (mx - mn || 1) * 100);
  switch (id) {
    case "ai_conviction": return norm.map((v, i) => Math.max(5, Math.min(98, 0.5 * v + 0.5 * r[i])));
    case "ai_consensus": return norm.map((v, i) => Math.max(5, Math.min(98, 0.6 * r[i] + 0.4 * v + Math.sin(i / 7) * 6 + 8)));
    case "ai_regime": return norm.map((v, i) => Math.max(5, Math.min(95, 50 + (v - 50) * 0.7)));
    case "ai_news": return candles.map((c, i) => Math.max(0, Math.min(100, 30 + Math.abs(c.c - c.o) / c.o * 4000 + (i % 23 === 0 ? 45 : 0))));
    case "ai_volforecast": { const a = atr(candles, 14); const am = Math.max(...a); return a.map(v => v / am * 100); }
    case "ai_pop": return r.map(v => Math.max(20, Math.min(85, 40 + (v - 50) * 0.6)));
    case "ai_risk": { const a = atr(candles, 14); const am = Math.max(...a); return a.map((v, i) => Math.max(8, Math.min(95, v / am * 70 + (100 - r[i]) * 0.25))); }
    default: return norm;
  }
}

// ---- evaluate current signal of an indicator: {state, reading} ----
function evalIndicator(id, candles) {
  const last = candles[candles.length - 1].c;
  const lastIdx = candles.length - 1;
  const mk = (state, reading) => ({ state, reading });
  switch (id) {
    case "ema20": { const e = ema(candles, 20); return mk(last > e[lastIdx] ? "bull" : "bear", last > e[lastIdx] ? "Above" : "Below"); }
    case "ema50": { const e = ema(candles, 50); return mk(last > e[lastIdx] ? "bull" : "bear", last > e[lastIdx] ? "Above" : "Below"); }
    case "sma200": { const e = sma(candles, Math.min(120, candles.length - 1)); return mk(last > e[lastIdx] ? "bull" : "bear", last > e[lastIdx] ? "Above" : "Below"); }
    case "vwap": { const e = vwap(candles); return mk(last > e[lastIdx] ? "bull" : "bear", last > e[lastIdx] ? "Above" : "Below"); }
    case "supertrend": { const s = supertrend(candles); return mk(s[lastIdx].dir === 1 ? "bull" : "bear", s[lastIdx].dir === 1 ? "Long" : "Short"); }
    case "ichimoku": { const e = ema(candles, 26); return mk(last > e[lastIdx] ? "bull" : "neutral", last > e[lastIdx] ? "Above cloud" : "In cloud"); }
    case "rsi": { const rv = rsiSeries(candles, 14)[lastIdx]; return mk(rv > 55 ? "bull" : rv < 45 ? "bear" : "neutral", rv.toFixed(1)); }
    case "macd": { const m = macd(candles); return mk(m.hist[lastIdx] > 0 ? "bull" : "bear", m.hist[lastIdx] > 0 ? "Bull cross" : "Bear cross"); }
    case "stoch": { const s = stochastic(candles); const k = s.k[lastIdx]; return mk(k > 80 ? "warn" : k > 50 ? "bull" : k < 20 ? "bull" : "bear", k.toFixed(0)); }
    case "atr": { const a = atr(candles, 14); return mk("neutral", a[lastIdx].toFixed(2)); }
    case "boll": { const b = bollinger(candles); return mk(last > b.upper[lastIdx] ? "warn" : last < b.lower[lastIdx] ? "bull" : "neutral", last > b.upper[lastIdx] ? "Upper" : last < b.lower[lastIdx] ? "Lower" : "Mid"); }
    case "keltner": { const e = ema(candles, 20)[lastIdx]; const a = atr(candles, 14)[lastIdx]; return mk(last > e + 2 * a ? "warn" : "neutral", last > e + 2 * a ? "Breakout" : "In channel"); }
    case "obv": { const c = candles; const sign = c[lastIdx].c > c[lastIdx - 1].c ? "bull" : "bear"; return mk(sign, sign === "bull" ? "Rising" : "Falling"); }
    case "mfi": { const rv = rsiSeries(candles, 14)[lastIdx]; return mk(rv > 55 ? "bull" : rv < 45 ? "bear" : "neutral", rv.toFixed(0)); }
    case "utbot": { const u = utBot(candles, 1, 10); const p = u.pos[u.pos.length - 1]; const sig = u.signals[u.signals.length - 1]; return mk(p === 1 ? "bull" : "bear", sig ? (sig.type === "buy" ? "Buy" : "Sell") : (p === 1 ? "Long" : "Short")); }
    case "harmonic": { const h = detectHarmonic(candles); if (!h) return mk("neutral", "Scanning"); return mk(h.bull ? "bull" : "bear", h.name + " " + h.score); }
    case "volprofile": return mk("bull", "POC hold");
    case "ivrank": return mk("neutral", "34");
    case "oi": return mk("bull", "+38%");
    case "gex": return mk("bull", "−$1.2B");
    case "pcr": return mk("bull", "0.52");
    default: { // AI
      const s = aiSeries(id, candles); const v = s[s.length - 1];
      if (id === "ai_risk" || id === "ai_volforecast") return mk(v > 60 ? "warn" : "neutral", Math.round(v));
      return mk(v > 60 ? "bull" : v < 40 ? "bear" : "neutral", Math.round(v));
    }
  }
}

// ---- compute render payload for an active indicator ----
function computeRender(id, candles) {
  const ind = indById(id); if (!ind) return {};
  if (ind.kind === "overlay") {
    if (id === "ema20") return { overlay: { data: ema(candles, 20), color: ind.color, label: "EMA20" } };
    if (id === "ema50") return { overlay: { data: ema(candles, 50), color: ind.color, label: "EMA50" } };
    if (id === "sma200") return { overlay: { data: sma(candles, Math.min(120, candles.length - 1)), color: ind.color, label: "SMA200" } };
    if (id === "vwap") return { overlay: { data: vwap(candles), color: ind.color, width: 1.6, dash: [5, 3], label: "VWAP" } };
    if (id === "supertrend") return { overlay: { data: supertrend(candles).map(s => s.v), color: ind.color, width: 1.6, label: "ST" } };
    if (id === "ichimoku") return { overlay: { data: ema(candles, 26), color: ind.color, label: "KIJUN" } };
  }
  if (ind.kind === "band") {
    if (id === "boll") return { band: { ...bollinger(candles, 20, 2), color: ind.color } };
    if (id === "keltner") { const m = ema(candles, 20), a = atr(candles, 14); return { band: { mid: m, upper: m.map((v, i) => v + 2 * a[i]), lower: m.map((v, i) => v - 2 * a[i]), color: ind.color } }; }
  }
  return {}; // panes handled separately
}

// ============================================================
//  Indicator pane (below chart): osc / hist / line
// ============================================================
function IndicatorPane({ id, candles, onRemove }) {
  const ind = indById(id);
  const W = 600, H = 54;
  const spec = useMemo(() => {
    const lastIdx = candles.length - 1;
    if (id === "rsi" || id === "mfi") { const s = rsiSeries(candles, 14); return { lines: [{ d: s, color: ind.color }], guides: [30, 70], min: 0, max: 100, val: s[lastIdx].toFixed(1) }; }
    if (id === "stoch") { const s = stochastic(candles); return { lines: [{ d: s.k, color: "#f0a830" }, { d: s.d, color: "#5aa0ff" }], guides: [20, 80], min: 0, max: 100, val: s.k[lastIdx].toFixed(0) }; }
    if (id === "macd") { const m = macd(candles); return { hist: m.hist, lines: [{ d: m.line, color: "#5aa0ff" }, { d: m.signal, color: "#f0a830" }], zero: true, val: m.hist[lastIdx].toFixed(2) }; }
    if (id === "atr") { const a = atr(candles, 14); return { lines: [{ d: a, color: ind.color }], val: a[lastIdx].toFixed(2) }; }
    if (id === "obv") { let o = 0; const s = candles.map((c, i) => { if (i) o += c.c > candles[i - 1].c ? c.v : -c.v; return o; }); return { lines: [{ d: s, color: ind.color }], val: (s[lastIdx] / 1e6).toFixed(1) + "M" }; }
    if (id === "ivrank") { const a = atr(candles, 14); const am = Math.max(...a); const s = a.map(v => v / am * 100); return { lines: [{ d: s, color: ind.color }], guides: [50], min: 0, max: 100, val: s[lastIdx].toFixed(0) }; }
    if (id === "pcr") { const r = rsiSeries(candles, 14); const s = r.map(v => 1.2 - v / 100); return { lines: [{ d: s, color: ind.color }], guides: [], val: s[lastIdx].toFixed(2) }; }
    // AI
    const s = aiSeries(id, candles); return { lines: [{ d: s, color: "#2fe6e6" }], guides: [50], min: 0, max: 100, val: Math.round(s[lastIdx]), ai: true };
  }, [id, candles]);

  const allVals = (spec.lines || []).flatMap(l => l.d).concat(spec.hist || []);
  const mn = spec.min != null ? spec.min : Math.min(...allVals);
  const mx = spec.max != null ? spec.max : Math.max(...allVals);
  const yOf = v => H - 6 - (v - mn) / (mx - mn || 1) * (H - 12);
  const xOf = i => i / (candles.length - 1) * W;

  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "3px 8px 2px", position: "relative", background: spec.ai ? "rgba(47,230,230,0.03)" : "transparent" }}>
      <div className="row between" style={{ position: "absolute", top: 3, left: 8, right: 8, zIndex: 2 }}>
        <span className="mono" style={{ fontSize: 9, color: spec.ai ? "var(--cyan-2)" : "var(--tx-2)", letterSpacing: "0.06em" }}>
          {spec.ai && "◇ "}{ind.name} <b style={{ color: spec.lines[0].color }}>{spec.val}</b>
        </span>
        <button onClick={() => onRemove(id)} className="iconbtn" style={{ width: 16, height: 16, pointerEvents: "auto" }} title="Remove"><Icon name="x" size={9} /></button>
      </div>
      <svg width="100%" height={H} viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
        {(spec.guides || []).map((g, i) => <line key={i} x1="0" y1={yOf(g)} x2={W} y2={yOf(g)} stroke="rgba(140,165,200,0.16)" strokeDasharray="3 4" strokeWidth="0.7" />)}
        {spec.zero && <line x1="0" y1={yOf(0)} x2={W} y2={yOf(0)} stroke="rgba(140,165,200,0.2)" strokeWidth="0.7" />}
        {spec.hist && spec.hist.map((v, i) => <rect key={i} x={xOf(i) - 1.4} y={Math.min(yOf(0), yOf(v))} width="2.8" height={Math.abs(yOf(v) - yOf(0))} fill={v >= 0 ? "#2bd98e88" : "#ff5a5288"} />)}
        {spec.lines.map((l, li) => <polyline key={li} fill="none" stroke={l.color} strokeWidth="1.2" points={l.d.map((v, i) => `${xOf(i)},${yOf(v)}`).join(" ")} />)}
      </svg>
    </div>
  );
}

// ============================================================
//  Indicator Library modal (TradingView-style)
// ============================================================
function IndicatorLibrary({ active, onAdd, onRemove, onClose, agents }) {
  const [cat, setCat] = useState("Trend");
  const [q, setQ] = useState("");
  const list = INDICATOR_CATALOG.filter(i => (q ? i.name.toLowerCase().includes(q.toLowerCase()) : i.cat === cat));
  const nameOf = id => (agents.find(a => a.id === id) || { name: id === "cio" ? "CIO" : id }).name;
  const colorOf = id => (agents.find(a => a.id === id) || { hex: "#2fe6e6" }).hex;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" style={{ width: 720, maxWidth: "94vw", height: 560, maxHeight: "90vh", display: "flex", flexDirection: "column" }} onClick={e => e.stopPropagation()}>
        <div className="panel-h">
          <Icon name="layers" size={15} className="cyan-c" />
          <span className="ttl">Indicator Library</span>
          <span className="sub">{INDICATOR_CATALOG.length} available · {active.length} active</span>
          <div className="right"><button className="iconbtn" onClick={onClose}><Icon name="x" size={15} /></button></div>
        </div>
        <div style={{ padding: "10px 14px", borderBottom: "1px solid var(--line)" }}>
          <label className="tb-search" style={{ maxWidth: "none" }}>
            <Icon name="search" size={14} />
            <input autoFocus placeholder="Search indicators…" value={q} onChange={e => setQ(e.target.value)} />
          </label>
        </div>
        <div style={{ flex: 1, display: "grid", gridTemplateColumns: "150px 1fr", minHeight: 0 }}>
          <div style={{ borderRight: "1px solid var(--line)", padding: 8, overflowY: "auto" }}>
            {CATS.map(c => (
              <div key={c} onClick={() => { setCat(c); setQ(""); }} className="nav-item" style={{ fontSize: 11.5, padding: "7px 9px", background: !q && cat === c ? "var(--cyan-soft)" : "transparent", color: !q && cat === c ? "var(--cyan-2)" : "var(--tx-1)" }}>
                {c === "AI Indicators" && <span style={{ color: "var(--cyan)" }}>◇</span>}{c}
                <span className="badge cy" style={{ marginLeft: "auto" }}>{INDICATOR_CATALOG.filter(i => i.cat === c).length}</span>
              </div>
            ))}
          </div>
          <div style={{ overflowY: "auto", padding: 12, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, alignContent: "start" }}>
            {list.map(ind => {
              const on = active.includes(ind.id); const isAI = ind.cat === "AI Indicators";
              return (
                <div key={ind.id} className="panel" style={{ padding: 11, border: "1px solid " + (isAI ? "var(--line-cyan)" : "var(--line)"), background: isAI ? "rgba(47,230,230,0.04)" : "var(--bg-2)" }}>
                  <div className="row between" style={{ marginBottom: 6 }}>
                    <span style={{ fontSize: 12.5, fontWeight: 600, color: isAI ? "var(--cyan-2)" : "var(--tx-0)" }}>{isAI && "◇ "}{ind.name}</span>
                    <span className="tag" style={{ fontSize: 8.5 }}>{ind.kind === "ai" ? "CIO" : ind.kind.toUpperCase()}</span>
                  </div>
                  <div className="row gap6" style={{ marginBottom: 8, flexWrap: "wrap" }}>
                    {ind.agents.map(a => <span key={a} className="tag" style={{ fontSize: 8.5, color: colorOf(a), borderColor: colorOf(a) + "33" }}>{nameOf(a)}</span>)}
                  </div>
                  <div className="row between" style={{ marginBottom: 9 }}>
                    <span className="mono faint" style={{ fontSize: 9.5 }}>{ind.cond}</span>
                    <span className="mono" style={{ fontSize: 9.5, color: ind.success > 65 ? "var(--up)" : "var(--tx-1)" }}>{ind.success}% hit</span>
                  </div>
                  <button className={"btn sm " + (on ? "ghost" : "primary")} style={{ width: "100%", justifyContent: "center" }} onClick={() => on ? onRemove(ind.id) : onAdd(ind.id)}>
                    {on ? <><Icon name="check" size={11} />Added</> : <><Icon name="plus" size={11} />Add</>}
                  </button>
                </div>
              );
            })}
            {list.length === 0 && <div className="muted" style={{ gridColumn: "1/3", textAlign: "center", padding: 30, fontSize: 12 }}>No indicators match “{q}”.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}

// ============================================================
//  Drawing tools layer (overlay SVG)
// ============================================================
function DrawingLayer({ tool, drawings, setDrawings, geomRef, color = "#2fe6e6" }) {
  const ref = useRef(null);
  const [draft, setDraft] = useState(null);
  const active = tool && tool !== "cursor";
  const isCursor = tool === "cursor";

  const pos = e => { const r = ref.current.getBoundingClientRect(); return { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height, H: r.height }; };
  const priceAt = ny => { const g = geomRef.current; if (!g) return null; const py = ny * g.H; return g.max - (py - g.padT) / g.plotH * (g.max - g.min); };
  const fmtPx = p => p == null ? "" : (p < 10 ? p.toFixed(3) : p.toFixed(2));

  const down = e => {
    if (!active) return; e.preventDefault();
    const p = pos(e);
    if (tool === "text") { const t = prompt("Note text:"); if (t) setDrawings(d => [...d, { type: "text", x: p.x, y: p.y, text: t, color }]); return; }
    if (tool === "pin") { setDrawings(d => [...d, { type: "hline", y: p.y, color }]); return; }
    if (tool === "pen") { setDraft({ tool: "pen", pts: [[p.x, p.y]], color }); return; }
    setDraft({ tool, x1: p.x, y1: p.y, x2: p.x, y2: p.y });
  };
  const move = e => {
    if (!draft) return; const p = pos(e);
    if (draft.tool === "pen") { setDraft(d => ({ ...d, pts: [...d.pts, [p.x, p.y]] })); return; }
    setDraft(d => ({ ...d, x2: p.x, y2: p.y }));
  };
  const up = () => {
    if (!draft) return;
    if (draft.tool === "pen") { if (draft.pts.length > 1) setDrawings(d => [...d, { type: "pen", pts: draft.pts, color }]); setDraft(null); return; }
    const map = { trend: "trend", scope: "rect", flow: "fib", ruler: "measure", long: "long", short: "short" };
    const type = map[draft.tool] || "trend";
    if (Math.abs(draft.x2 - draft.x1) > 0.003 || Math.abs(draft.y2 - draft.y1) > 0.003 || type === "trend")
      setDrawings(d => [...d, { type, ...draft, color }]);
    setDraft(null);
  };
  const del = i => setDrawings(d => d.filter((_, k) => k !== i));

  const P = v => v * 1000;
  const hit = isCursor ? { pointerEvents: "auto", cursor: "pointer" } : { pointerEvents: "none" };
  const renderOne = (d, i, isDraft) => {
    const key = isDraft ? "draft" : i;
    const c = d.color || color;
    const onClick = isDraft ? undefined : () => isCursor && del(i);
    const hov = isDraft ? {} : hit;
    if (d.type === "trend") return <line key={key} x1={P(d.x1)} y1={P(d.y1)} x2={P(d.x2)} y2={P(d.y2)} stroke={c} strokeWidth="1.6" style={hov} onClick={onClick} />;
    if (d.type === "pen") return <polyline key={key} fill="none" stroke={c} strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" points={d.pts.map(p => `${P(p[0])},${P(p[1])}`).join(" ")} style={hov} onClick={onClick} />;
    if (d.type === "hline") return <g key={key} style={hov} onClick={onClick}><rect x="0" y={P(d.y) - 7} width="1000" height="14" fill="transparent" /><line x1="0" y1={P(d.y)} x2="1000" y2={P(d.y)} stroke={c} strokeWidth="1.4" strokeDasharray="6 4" />{geomRef.current && <text x="6" y={P(d.y) - 5} fill={c} fontSize="13" fontFamily="monospace">{fmtPx(priceAt(d.y))}</text>}</g>;
    if (d.type === "rect") return <rect key={key} x={P(Math.min(d.x1, d.x2))} y={P(Math.min(d.y1, d.y2))} width={P(Math.abs(d.x2 - d.x1))} height={P(Math.abs(d.y2 - d.y1))} fill={c + "1a"} stroke={c} strokeWidth="1.2" strokeDasharray="4 3" style={hov} onClick={onClick} />;
    if (d.type === "long" || d.type === "short") {
      const isLong = d.type === "long";
      const entryY = d.y1, targetY = d.y2;
      const stopY = entryY + (entryY - targetY) * 0.5; // risk = half the reward → R:R 2:1
      const x0 = P(Math.min(d.x1, d.x2)), w = P(Math.max(0.18, Math.abs(d.x2 - d.x1)));
      const pe = priceAt(entryY), pt = priceAt(targetY), ps = priceAt(stopY);
      const rr = pe != null && ps != null && pe !== ps ? Math.abs((pt - pe) / (ps - pe)) : 2;
      const tgt = { x: x0, y: P(Math.min(entryY, targetY)), h: P(Math.abs(targetY - entryY)) };
      const stp = { x: x0, y: P(Math.min(entryY, stopY)), h: P(Math.abs(stopY - entryY)) };
      return (
        <g key={key} style={hov} onClick={onClick}>
          <rect x={tgt.x} y={tgt.y} width={w} height={tgt.h} fill="rgba(43,217,142,0.16)" stroke="#2bd98e" strokeWidth="0.8" />
          <rect x={stp.x} y={stp.y} width={w} height={stp.h} fill="rgba(255,90,82,0.16)" stroke="#ff5a52" strokeWidth="0.8" />
          <line x1={x0} y1={P(entryY)} x2={x0 + w} y2={P(entryY)} stroke={c} strokeWidth="1.4" />
          <text x={x0 + 6} y={P(entryY) - 4} fill={c} fontSize="12" fontFamily="monospace">{(isLong ? "LONG" : "SHORT")} · entry {fmtPx(pe)}</text>
          <text x={x0 + w - 4} y={tgt.y + 13} fill="#2bd98e" fontSize="12" fontFamily="monospace" textAnchor="end">Target {fmtPx(pt)}</text>
          <text x={x0 + w - 4} y={stp.y + stp.h - 5} fill="#ff5a52" fontSize="12" fontFamily="monospace" textAnchor="end">Stop {fmtPx(ps)}</text>
          <text x={x0 + 6} y={P(entryY) + 14} fill={c} fontSize="11" fontFamily="monospace">R:R {rr.toFixed(2)}</text>
        </g>
      );
    }
    if (d.type === "fib") {
      const yTop = Math.min(d.y1, d.y2), yBot = Math.max(d.y1, d.y2), span = yBot - yTop;
      const levels = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
      return <g key={key} style={hov} onClick={onClick}>{levels.map((lv, k) => { const y = P(yTop + span * lv); const price = priceAt(yTop + span * lv); return <g key={k}><line x1="0" y1={y} x2="1000" y2={y} stroke={c} strokeWidth="0.8" strokeOpacity="0.7" /><text x="1000" y={y - 3} fill={c} fontSize="12" fontFamily="monospace" textAnchor="end">{lv.toFixed(3)}{price != null ? "  " + fmtPx(price) : ""}</text></g>; })}</g>;
    }
    if (d.type === "measure") {
      const p1 = priceAt(d.y1), p2 = priceAt(d.y2); const pct = p1 ? (p2 - p1) / p1 * 100 : 0;
      const up = pct >= 0;
      return <g key={key} style={hov} onClick={onClick}><rect x={P(Math.min(d.x1, d.x2))} y={P(Math.min(d.y1, d.y2))} width={P(Math.abs(d.x2 - d.x1))} height={P(Math.abs(d.y2 - d.y1))} fill={up ? "#2bd98e1a" : "#ff5a521a"} stroke={up ? "#2bd98e" : "#ff5a52"} strokeWidth="1" /><text x={P((d.x1 + d.x2) / 2)} y={P((d.y1 + d.y2) / 2)} fill={up ? "#2bd98e" : "#ff5a52"} fontSize="13" fontFamily="monospace" textAnchor="middle">{(up ? "+" : "") + pct.toFixed(2)}% · {fmtPx(Math.abs(p2 - p1))}</text></g>;
    }
    if (d.type === "text") return <g key={key} style={hov} onClick={onClick}><circle cx={P(d.x)} cy={P(d.y)} r="3" fill={c} /><text x={P(d.x) + 8} y={P(d.y) + 4} fill={c} fontSize="13" fontFamily="Geist, sans-serif">{d.text}</text></g>;
    return null;
  };

  return (
    <div ref={ref} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up}
      style={{ position: "absolute", inset: 0, cursor: active ? "crosshair" : "default", pointerEvents: active ? "auto" : "none", touchAction: "none" }}>
      <svg width="100%" height="100%" viewBox="0 0 1000 1000" preserveAspectRatio="none" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
        {drawings.map((d, i) => renderOne(d, i, false))}
        {draft && renderOne(draft, "d", true)}
      </svg>
    </div>
  );
}

Object.assign(window, { INDICATOR_CATALOG, CATS, indById, hashBase, evalIndicator, computeRender, aiSeries, IndicatorPane, IndicatorLibrary, DrawingLayer });
