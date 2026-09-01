/* ============================================================
   ApexTrade — icons + UI primitives
   ============================================================ */
const { useState, useRef, useEffect, useMemo, useLayoutEffect, useReducer, useCallback } = React;

// ---- Icon set (lucide-ish, 24 viewbox, stroke) ----
const PATHS = {
  dashboard: "M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z",
  command: "M12 2v3M12 19v3M2 12h3M19 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1|circle:12,12,3",
  agents: "M9 3h6v3H9zM4 9h4v11H4zM10 9h4v11h-4zM16 9h4v11h-4z",
  market: "M3 3v18h18|M7 14v4M12 9v9M17 5v13",
  flow: "M22 12h-4l-3 9L9 3l-3 9H2",
  news: "M4 4h13v16H4zM17 8h3v10a2 2 0 0 1-2 2|M7 8h7M7 12h7M7 16h4",
  portfolio: "M3 7h18v13H3zM8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2",
  risk: "M12 2l8 3v6c0 5-3.5 8-8 11-4.5-3-8-6-8-11V5z",
  lab: "M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3",
  backtest: "M3 12a9 9 0 1 0 3-6.7L3 8|M3 3v5h5|M12 8v4l3 2",
  war: "M12 2v4M12 18v4M2 12h4M18 12h4|circle:12,12,7|circle:12,12,2",
  alert: "M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0",
  copilot: "M12 3l1.8 4.7L18.5 9l-4.7 1.8L12 15l-1.8-4.2L5.5 9l4.7-1.3zM5 15l.9 2.3L8 18l-2.1.9L5 21l-.9-2.1L2 18l2.1-.7z",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z|M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-2.7 1.1V21a2 2 0 1 1-4 0v-.1A1.6 1.6 0 0 0 7 19.4a1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0-1-2.7H1a2 2 0 1 1 0-4h.1A1.6 1.6 0 0 0 4.6 7a1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V1a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 2.7 1.1l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H23a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-4.3-4.3",
  plus: "M12 5v14M5 12h14",
  edit: "M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
  maximize: "M8 3H5a2 2 0 0 0-2 2v3M16 3h3a2 2 0 0 1 2 2v3M8 21H5a2 2 0 0 1-2-2v-3M16 21h3a2 2 0 0 0 2-2v-3",
  chevron: "M9 6l6 6-6 6",
  chevdown: "M6 9l6 6 6-6",
  bell: "M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0",
  dots: "circle:5,12,1|circle:12,12,1|circle:19,12,1",
  mic: "M12 2a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM19 10v1a7 7 0 0 1-14 0v-1M12 19v3",
  bolt: "M13 2L3 14h7l-1 8 10-12h-7z",
  check: "M20 6L9 17l-5-5",
  x: "M18 6L6 18M6 6l12 12",
  pin: "M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7z|circle:12,9,2.5",
  layers: "M12 2l9 5-9 5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5",
  grid4: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  grid1: "M4 4h16v16H4z",
  grid2: "M4 4h7v16H4zM13 4h7v16h-7z",
  grid6: "M3 5h6v6H3zM9.5 5h5v6h-5zM15 5h6v6h-6zM3 13h6v6H3zM9.5 13h5v6h-5zM15 13h6v6h-6z",
  trend: "M3 17l6-6 4 4 8-8M21 7v5h-5",
  shield: "M12 2l8 3v6c0 5-3.5 8-8 11-4.5-3-8-6-8-11V5z",
  scope: "circle:12,12,9|M12 3v4M12 17v4M3 12h4M17 12h4",
  brain: "M9 3a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 1 5 3 3 0 0 0 5 1V3.5A2.5 2.5 0 0 0 9 3zM15 3a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-1 5 3 3 0 0 1-5 1V3.5A2.5 2.5 0 0 1 15 3z",
};

function Icon({ name, size = 16, className = "", style }) {
  const spec = PATHS[name] || "";
  const parts = spec.split("|");
  return (
    <svg className={className} style={style} width={size} height={size} viewBox="0 0 24 24"
      fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      {parts.map((p, i) => {
        if (p.startsWith("circle:")) {
          const [cx, cy, r] = p.slice(7).split(",");
          return <circle key={i} cx={cx} cy={cy} r={r} />;
        }
        return <path key={i} d={p} />;
      })}
    </svg>
  );
}

// ---- Panel ----
function Panel({ title, sub, right, children, className = "", style, bodyStyle, noBody }) {
  return (
    <div className={"panel " + className} style={style}>
      {(title || right) && (
        <div className="panel-h">
          {title && <span className="ttl">{title}</span>}
          {sub && <span className="sub">{sub}</span>}
          {right && <div className="right">{right}</div>}
        </div>
      )}
      {noBody ? children : <div className="panel-b" style={bodyStyle}>{children}</div>}
    </div>
  );
}

// ---- Stat tile ----
function Stat({ label, value, delta, deltaDir, sub, sm, icon, accent }) {
  return (
    <div className="stat">
      <span className="lbl">{icon && <Icon name={icon} size={12} />}{label}</span>
      <span className={"val" + (sm ? " sm" : "")} style={accent ? { color: accent } : null}>{value}</span>
      {delta != null && (
        <span className={"delta " + (deltaDir === "up" ? "up-c" : deltaDir === "down" ? "down-c" : deltaDir === "warn" ? "warn-c" : "muted")}>
          {deltaDir === "up" && <Icon name="trend" size={11} />}
          {delta}{sub && <span className="faint" style={{ marginLeft: 4 }}>{sub}</span>}
        </span>
      )}
    </div>
  );
}

// ---- Pill (status) ----
function Pill({ children, tone = "", live }) {
  return <span className={"pill " + tone + (live ? " live" : "")}><i className="led" />{children}</span>;
}

// ---- Signal dot + label ----
function Signal({ state }) {
  const map = { bull: ["up-c", "BULLISH"], bear: ["down-c", "BEARISH"], neutral: ["muted", "NEUTRAL"], warn: ["warn-c", "CAUTION"] };
  const [cls, lbl] = map[state] || map.neutral;
  const col = { bull: "var(--up)", bear: "var(--down)", warn: "var(--warn)", neutral: "var(--tx-2)" }[state];
  return <span className={"mono " + cls} style={{ fontSize: 10, display: "inline-flex", alignItems: "center", gap: 5 }}>
    <i style={{ width: 6, height: 6, borderRadius: 6, background: col, boxShadow: state !== "neutral" ? `0 0 7px ${col}` : "none" }} />{lbl}
  </span>;
}

// ---- Weight bar (indicator contribution) ----
function WeightBar({ label, value, weight, state, max = 30 }) {
  const col = { bull: "var(--up)", bear: "var(--down)", warn: "var(--warn)", neutral: "var(--cyan)" }[state] || "var(--cyan)";
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: "2px 10px", alignItems: "center", padding: "6px 0" }}>
      <div className="row gap8" style={{ minWidth: 0 }}>
        <span style={{ fontSize: 11.5, color: "var(--tx-0)", whiteSpace: "nowrap" }}>{label}</span>
        <span className="mono faint" style={{ fontSize: 10 }}>{value}</span>
      </div>
      <span className="mono" style={{ fontSize: 11, color: col, textAlign: "right" }}>{weight}%</span>
      <div className="meter" style={{ gridColumn: "1 / 3" }}>
        <i style={{ width: (weight / max * 100) + "%", background: col, boxShadow: `0 0 8px ${col}66` }} />
      </div>
    </div>
  );
}

// ---- Live number with flash ----
function LiveNum({ value, fmt, className = "" }) {
  const prev = useRef(value);
  const [flash, setFlash] = useState("");
  useEffect(() => {
    if (value > prev.current) setFlash("flash-up");
    else if (value < prev.current) setFlash("flash-down");
    prev.current = value;
    const id = setTimeout(() => setFlash(""), 600);
    return () => clearTimeout(id);
  }, [value]);
  return <span className={"mono " + className + " " + flash}>{fmt ? fmt(value) : value}</span>;
}

// ---- Sparkline (svg) ----
function Spark({ data, w = 80, h = 26, color = "var(--cyan)", fill }) {
  const { d, area } = useMemo(() => {
    if (!data || !data.length) return { d: "", area: "" };
    const min = Math.min(...data), max = Math.max(...data), rng = max - min || 1;
    const pts = data.map((v, i) => [i / (data.length - 1) * w, h - 3 - ((v - min) / rng) * (h - 6)]);
    const dd = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
    return { d: dd, area: dd + ` L${w} ${h} L0 ${h} Z` };
  }, [data, w, h]);
  const gid = "sg" + Math.round(w + h + (data ? data.length : 0));
  return (
    <svg width={w} height={h} style={{ display: "block" }}>
      {fill && <><defs><linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor={color} stopOpacity="0.28" /><stop offset="1" stopColor={color} stopOpacity="0" />
      </linearGradient></defs>
      <path d={area} fill={`url(#${gid})`} /></>}
      <path d={d} fill="none" stroke={color} strokeWidth="1.5" />
    </svg>
  );
}

// ---- Empty / not-connected state ----
function EmptyState({ icon = "alert", text = "Not available — awaiting backend connection.", sm }) {
  return (
    <div className="muted" style={{ padding: sm ? "14px 8px" : "28px 12px", textAlign: "center", fontSize: sm ? 10.5 : 11.5, lineHeight: 1.6 }}>
      <Icon name={icon} size={sm ? 15 : 20} className="faint" style={{ marginBottom: 7, display: "inline-block" }} />
      <div>{text}</div>
    </div>
  );
}

/* ---- System focus + pipeline control: shown on every division page ---- */
function SystemFocusBar({ focusSymbol, setFocusSymbol, pipeline, runPipeline, scope, note }) {
  const p = pipeline || { running: false, status: null, stages: [] };
  // The currently-RUNNING real stage's label, when there is one — never a
  // fabricated index, since three of the five stages never run this phase.
  const activeStage = p.running ? (p.stages || []).find(s => s.status === "RUNNING") : null;
  const stageName = activeStage ? pipelineStageLabel(activeStage.stage) : (p.running ? "Queued…" : null);
  return (
    <div className="panel solid row between" style={{ padding: "9px 14px", gap: 12, flexWrap: "wrap" }}>
      <div className="row gap10" style={{ alignItems: "center", minWidth: 0 }}>
        <span className="mono faint" style={{ fontSize: 9, letterSpacing: "0.12em", flex: "none" }}>SYSTEM FOCUS</span>
        {typeof SymbolPicker === "function" && (focusSymbol
          ? <SymbolPicker sym={focusSymbol} setSym={setFocusSymbol} />
          : <SymbolPicker sym="" setSym={setFocusSymbol} placeholder="Set focus symbol" />)}
        {scope && <span className="tag" style={{ fontSize: 8.5 }}>{scope}</span>}
      </div>
      <div className="row gap8" style={{ flex: "none" }}>
        {note && <span className="faint" style={{ fontSize: 10 }}>{note}</span>}
        {runPipeline && (
          <button className="btn primary sm" disabled={p.running || !focusSymbol}
            style={{ opacity: p.running || !focusSymbol ? 0.55 : 1 }}
            title="Runs the real Analyst Division + a minimal CIO review — informational only, never a trade order (Research/Risk/Trade Construction aren't built yet this phase)."
            onClick={() => runPipeline(focusSymbol)}>
            <Icon name="bolt" size={12} />{p.running ? (stageName || "Running…") : "Run Committee"}
          </button>
        )}
      </div>
    </div>
  );
}

Object.assign(window, { Icon, Panel, Stat, Pill, Signal, WeightBar, LiveNum, Spark, EmptyState, SystemFocusBar });
