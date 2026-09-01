/* ============================================================
   ApexTrade — Command Center (Strategic HQ)
   11-agent intelligence network · all agents tunable via console
   ============================================================ */

// ---- Node positions for all 11 network agents (SVG 1000×595, core 500,295) ----
// ── Node positions — all verified INSIDE team ellipses ──
// Canvas 1520×940  · CIO core (760,450)
// NORTH  Analyst  : cx=760 cy=155 rx=710 ry=120
// WEST   Research : cx=145 cy=450 rx=118 ry=178
// SOUTH  Risk     : cx=760 cy=838 rx=580 ry= 85
// EAST   Trading  : cx=1375 cy=450 rx=118 ry=178
const ALL_NODE_POS = {
  // ── NORTH · Analyst Division  (blue)  cx=760 cy=155 rx=710 ry=120 ──
  // All checked against inner ellipse (rx-30,ry-30) for specialist, (rx-42,ry-42) for director
  analyst_dir:     { x: 760,  y: 225 },  // dir  v=0.805 ✓
  fundamental:     { x: 270,  y: 108 },  // spec v=0.792 ✓
  sentiment:       { x: 430,  y: 108 },  // spec v=0.508 ✓
  news:            { x: 585,  y: 108 },  // spec v=0.339 ✓
  tech_scanner:    { x: 760,  y:  90 },  // spec v=0.522 ✓
  tech:            { x: 935,  y: 108 },  // spec v=0.339 ✓
  macro:           { x: 1090, y: 108 },  // spec v=0.508 ✓
  flow:            { x: 1250, y: 108 },  // spec v=0.792 ✓
  // ── WEST · Research Division  (teal) cx=145 cy=450 rx=118 ry=178 ──
  research_dir:    { x: 210,  y: 450 },  // dir  v=0.731 ✓
  bull_researcher: { x: 145,  y: 315 },  // spec v=0.832 ✓
  bear_researcher: { x: 145,  y: 585 },  // spec v=0.832 ✓
  // ── SOUTH · Risk Division     (amber) cx=760 cy=838 rx=580 ry=110 ── (ry increased 85→110)
  risk_dir:        { x: 760,  y: 777 },  // dir  v=0.805 ✓
  pos_risk:        { x: 310,  y: 862 },  // spec v=0.759 ✓
  port_risk:       { x: 490,  y: 862 },  // spec v=0.331 ✓
  event_risk:      { x: 660,  y: 862 },  // spec v=0.123 ✓
  opts_risk:       { x: 860,  y: 862 },  // spec v=0.123 ✓
  compliance:      { x: 1030, y: 862 },  // spec v=0.331 ✓
  corr_shield_ag:  { x: 1210, y: 862 },  // spec v=0.759 ✓
  // ── EAST · Trading Division   (purple) cx=1375 cy=450 rx=118 ry=178 ──
  trading_dir:     { x: 1310, y: 450 },  // dir  v=0.731 ✓
  strategy_arch:   { x: 1416, y: 337 },  // spec v=0.800 ✓
  trader:          { x: 1455, y: 450 },  // spec v=0.826 ✓
  trade_auditor:   { x: 1416, y: 563 },  // spec v=0.800 ✓
};

const CORE = { x: 760, y: 450 };
const DIRECTOR_IDS = new Set(["analyst_dir", "research_dir", "risk_dir", "trading_dir"]);

const LINK_DEFS = [
  // ── Analyst Division (blue) ──
  { from: "fundamental",    to: "analyst_dir",  col: "#3388ff", w: 0.72, rev: false },
  { from: "sentiment",      to: "analyst_dir",  col: "#5bc0eb", w: 0.72, rev: false },
  { from: "news",           to: "analyst_dir",  col: "#56c2f8", w: 0.80, rev: false },
  { from: "tech_scanner",   to: "analyst_dir",  col: "#6699ff", w: 0.72, rev: false },
  { from: "tech",           to: "analyst_dir",  col: "#4d7ee8", w: 0.80, rev: false },
  { from: "macro",          to: "analyst_dir",  col: "#29b6f6", w: 0.80, rev: false },
  { from: "flow",           to: "analyst_dir",  col: "#7b8fe8", w: 0.80, rev: false },
  // ── Research Division (teal) ──
  { from: "bull_researcher",to: "research_dir", col: "#22d4a0", w: 0.80, rev: false },
  { from: "bear_researcher",to: "research_dir", col: "#1fc8e0", w: 0.80, rev: false },
  // ── Risk Division (amber) ──
  { from: "pos_risk",       to: "risk_dir",     col: "#f5a030", w: 0.68, rev: false },
  { from: "port_risk",      to: "risk_dir",     col: "#f0b840", w: 0.68, rev: false },
  { from: "event_risk",     to: "risk_dir",     col: "#e88c18", w: 0.68, rev: false },
  { from: "opts_risk",      to: "risk_dir",     col: "#f5c050", w: 0.68, rev: false },
  { from: "compliance",     to: "risk_dir",     col: "#e07820", w: 0.68, rev: false },
  { from: "corr_shield_ag", to: "risk_dir",     col: "#f5d465", w: 0.68, rev: false },
  // ── Directors → CIO (thick, main pipeline) ──
  { from: "analyst_dir",   to: "cio",          col: "#4a9eff", w: 1.8, rev: false },
  { from: "research_dir",  to: "cio",          col: "#26d4c8", w: 1.8, rev: false },
  { from: "risk_dir",      to: "cio",          col: "#f5b023", w: 1.8, rev: false },
  // ── CIO → Trading Division (purple, reverse) ──
  { from: "cio",           to: "trading_dir",  col: "#8a5cf5", w: 1.6, rev: true  },
  { from: "trading_dir",   to: "strategy_arch",col: "#9b74f5", w: 0.78, rev: true },
  { from: "trading_dir",   to: "trader",       col: "#c87df7", w: 0.78, rev: true },
  { from: "trading_dir",   to: "trade_auditor",col: "#b899f7", w: 0.78, rev: true },
];

const nodeLabelShort = n => n
  .replace("Director",  "Dir.")
  .replace("Researcher","Res.")
  .replace("Architect", "Arch.")
  .replace("Auditor",   "Audit.")
  .replace("Strategy ", "Strat. ");

function twoPointPath(p, q, k = 18) {
  const mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2;
  const nx = -(q.y - p.y), ny = q.x - p.x;
  const len = Math.hypot(nx, ny) || 1;
  return `M ${p.x} ${p.y} Q ${mx + nx / len * k} ${my + ny / len * k} ${q.x} ${q.y}`;
}

function FlowLink({ def, dim }) {
  const p = def.from === "cio" ? CORE : ALL_NODE_POS[def.from];
  const q = def.to   === "cio" ? CORE : ALL_NODE_POS[def.to];
  if (!p || !q) return null;
  const d = twoPointPath(p, q);
  const col = def.col;
  const isMajor = def.w >= 1.5;
  return (
    <g style={{ opacity: dim ? 0.09 : 1, transition: "opacity 0.3s" }}>
      <path d={d} fill="none" stroke={col} strokeWidth={def.w} strokeOpacity={isMajor ? 0.38 : 0.22} />
      {[0, 1, ...(isMajor ? [2] : [])].map((_, i) => (
        <circle key={i} r={isMajor ? (i === 0 ? 2.4 : 1.6) : (i === 0 ? 1.8 : 1.2)}
          fill={col} style={{ filter: `drop-shadow(0 0 3px ${col})` }}>
          <animateMotion dur={(isMajor ? 2.1 : 3.0) + i * 0.65 + "s"} repeatCount="indefinite" path={d}
            keyPoints={def.rev ? "1;0" : "0;1"} keyTimes="0;1" begin={i * 0.9 + "s"} />
        </circle>
      ))}
    </g>
  );
}

function AgentNode({ agent, selected, onSelect, dim }) {
  const p = ALL_NODE_POS[agent.id];
  if (!p) return null;
  const col = agent.hex;
  const isDir = DIRECTOR_IDS.has(agent.id);
  const R = isDir ? 33 : 22;
  const circ = 2 * Math.PI * (R + 6);
  const hasConf = typeof agent.confidence === "number";
  const conf = hasConf ? agent.confidence : 0;
  const ok = agent.health?.status === "Online";
  const degraded = agent.health?.status === "Degraded";
  const label = nodeLabelShort(agent.name);
  return (
    <g transform={`translate(${p.x},${p.y})`}
      style={{ cursor: "pointer", opacity: dim ? 0.17 : 1, transition: "opacity .25s" }}
      onClick={() => onSelect(agent.id)}>
      {/* pulse */}
      <circle r={R} fill="none" stroke={col} strokeWidth="1" opacity="0.5">
        <animate attributeName="r" values={`${R};${R + (isDir ? 22 : 15)}`} dur="2.8s" repeatCount="indefinite"
          begin={((agent.id.length * 3) % 18) * 0.1 + "s"} />
        <animate attributeName="opacity" values="0.5;0" dur="2.8s" repeatCount="indefinite"
          begin={((agent.id.length * 3) % 18) * 0.1 + "s"} />
      </circle>
      {/* confidence arc */}
      <circle r={R + 6} fill="none" stroke="rgba(140,165,200,0.1)" strokeWidth={isDir ? 3 : 2.5} />
      {hasConf && <circle r={R + 6} fill="none" stroke={col} strokeWidth={isDir ? 3 : 2.5} strokeLinecap="round"
        strokeDasharray={circ} strokeDashoffset={circ * (1 - conf / 100)} transform="rotate(-90)"
        style={{ transition: "stroke-dashoffset .8s", filter: `drop-shadow(0 0 ${isDir ? 5 : 3}px ${col})` }} />}
      {/* body */}
      <circle r={R} fill="#080b11" stroke={selected ? "#ffffff" : col} strokeWidth={selected ? 2.2 : 1.4}
        strokeDasharray={agent.tune?.status === "Paused" ? "3 3" : agent.tune?.status === "Shadow" ? "1 2" : "none"} />
      <circle r={R} fill={col} opacity="0.07" />
      {/* glyph */}
      <text textAnchor="middle" y={isDir ? "-1" : "4"} fontSize={isDir ? "15" : "11"}
        fill={col} style={{ fontFamily: "monospace" }}>{agent.glyph}</text>
      {isDir && <text textAnchor="middle" y="12" fontSize="6.5" fill="var(--tx-2)"
        style={{ fontFamily: "monospace", letterSpacing: "0.04em" }}>DIR</text>}
      {/* name + confidence */}
      <text textAnchor="middle" y={R + 14} fontSize={isDir ? "9" : "8"} fill="var(--tx-0)"
        style={{ fontFamily: "Geist, sans-serif", fontWeight: isDir ? 600 : 500 }}>{label}</text>
      <text textAnchor="middle" y={R + 24} fontSize="7.5" fill={hasConf ? col : "var(--tx-3)"}
        style={{ fontFamily: "monospace" }}>{hasConf ? conf.toFixed(0) + "%" : "—"}</text>
      {/* status dot */}
      <circle cx={R - 3} cy={-(R - 3)} r={isDir ? 4.5 : 3.5}
        fill={ok ? "#2bd98e" : degraded ? "#f5b023" : "#5a6478"}>
        {ok && <animate attributeName="opacity" values="1;0.3;1" dur="1.9s" repeatCount="indefinite" />}
        {degraded && <animate attributeName="opacity" values="1;0.3;1" dur="0.9s" repeatCount="indefinite" />}
      </circle>
    </g>
  );
}

function CIOCore({ conv }) {
  return (
    <g transform={`translate(${CORE.x},${CORE.y})`}>
      {[86, 62].map((r, i) => (
        <circle key={i} r={r} fill="none" stroke="rgba(47,230,230,0.18)" strokeWidth="1"
          strokeDasharray={i ? "2 6" : "5 9"}>
          <animateTransform attributeName="transform" type="rotate" from="0"
            to={i ? "-360" : "360"} dur={i ? "26s" : "40s"} repeatCount="indefinite" />
        </circle>
      ))}
      {[0, 1, 2].map(i => (
        <circle key={i} r="46" fill="none" stroke="#2fe6e6" strokeWidth="1.5" opacity="0.4">
          <animate attributeName="r" values="46;76" dur="3.4s" begin={i * 1.1 + "s"} repeatCount="indefinite" />
          <animate attributeName="opacity" values="0.45;0" dur="3.4s" begin={i * 1.1 + "s"} repeatCount="indefinite" />
        </circle>
      ))}
      <circle r="46" fill="url(#coreGrad)" stroke="#2fe6e6" strokeWidth="2"
        style={{ filter: "drop-shadow(0 0 16px rgba(47,230,230,0.5))" }} />
      <circle r="46" fill="none" stroke="#2fe6e6" strokeWidth="3" strokeLinecap="round"
        strokeDasharray={2 * Math.PI * 46} strokeDashoffset={2 * Math.PI * 46 * (1 - conv / 100)}
        transform="rotate(-90)" style={{ transition: "stroke-dashoffset .8s" }} />
      <text textAnchor="middle" y="-9" fontSize="9.5" fill="#2fe6e6"
        style={{ fontFamily: "monospace", letterSpacing: "0.18em" }}>APEX CIO</text>
      <text textAnchor="middle" y="11" fontSize="23" fill="#eef3fb"
        style={{ fontFamily: "monospace", fontWeight: 600 }}>{Math.round(conv)}</text>
      <text textAnchor="middle" y="26" fontSize="7.5" fill="var(--tx-2)"
        style={{ fontFamily: "monospace", letterSpacing: "0.12em" }}>SYSTEM CONF</text>
    </g>
  );
}

function Bridge({ allAgents, selected, onSelect, conv }) {
  return (
    <div style={{ position: "relative", width: "100%", height: "100%", minHeight: 0 }}>
      <svg viewBox="0 0 1520 940" preserveAspectRatio="xMidYMid meet"
        style={{ width: "100%", height: "100%", display: "block" }}>
        <defs>
          <radialGradient id="coreGrad">
            <stop offset="0" stopColor="#0a3a3c" /><stop offset="1" stopColor="#04161a" />
          </radialGradient>
        </defs>
        {/* corner brackets */}
        {[[20,20,1,1],[1500,20,-1,1],[20,920,1,-1],[1500,920,-1,-1]].map((c, i) => (
          <path key={i} d={`M ${c[0]} ${c[1]+20*c[3]} L ${c[0]} ${c[1]} L ${c[0]+20*c[2]} ${c[1]}`}
            fill="none" stroke="rgba(47,230,230,0.3)" strokeWidth="1.5" />
        ))}
        {/* ── NORTH · Analyst Division (blue) cx=760 cy=155 rx=710 ry=120 ── */}
        <ellipse cx="760" cy="155" rx="710" ry="120"
          fill="rgba(74,158,255,0.04)" stroke="rgba(74,158,255,0.24)" strokeWidth="1.3" strokeDasharray="7 11" />
        <rect x="644" y="8" width="232" height="19" rx="4" fill="rgba(74,158,255,0.18)" />
        <text x="760" y="21" textAnchor="middle" fontSize="9.5" fill="rgba(74,158,255,0.92)"
          style={{ fontFamily: "monospace", letterSpacing: "0.15em", fontWeight: 700 }}>◈ ANALYST DIVISION</text>
        {/* ── WEST · Research Division (teal) cx=145 cy=450 rx=118 ry=178 ── */}
        <ellipse cx="145" cy="450" rx="118" ry="178"
          fill="rgba(38,212,200,0.04)" stroke="rgba(38,212,200,0.24)" strokeWidth="1.3" strokeDasharray="5 10" />
        <text x="20" y="450" textAnchor="middle" fontSize="9" fill="rgba(38,212,200,0.88)"
          transform="rotate(-90,20,450)" style={{ fontFamily: "monospace", letterSpacing: "0.14em", fontWeight: 700 }}>◈ RESEARCH</text>
        {/* ── SOUTH · Risk Division (amber) cx=760 cy=838 rx=580 ry=110 ── */}
        <ellipse cx="760" cy="838" rx="580" ry="110"
          fill="rgba(245,166,35,0.04)" stroke="rgba(245,166,35,0.24)" strokeWidth="1.3" strokeDasharray="5 10" />
        <rect x="640" y="918" width="240" height="17" rx="4" fill="rgba(245,166,35,0.18)" />
        <text x="760" y="930" textAnchor="middle" fontSize="9.5" fill="rgba(245,166,35,0.92)"
          style={{ fontFamily: "monospace", letterSpacing: "0.14em", fontWeight: 700 }}>◈ RISK DIVISION</text>
        {/* ── EAST · Trading Division (purple) cx=1375 cy=450 rx=118 ry=178 ── */}
        <ellipse cx="1375" cy="450" rx="118" ry="178"
          fill="rgba(155,116,245,0.04)" stroke="rgba(155,116,245,0.24)" strokeWidth="1.3" strokeDasharray="5 10" />
        <text x="1500" y="450" textAnchor="middle" fontSize="9" fill="rgba(155,116,245,0.88)"
          transform="rotate(90,1500,450)" style={{ fontFamily: "monospace", letterSpacing: "0.14em", fontWeight: 700 }}>◈ TRADING</text>
        {/* Links */}
        {LINK_DEFS.map((def, i) => (
          <FlowLink key={i} def={def}
            dim={!!selected && selected !== def.from && selected !== def.to} />
        ))}
        {/* CIO core */}
        <CIOCore conv={conv} />
        {/* Agent nodes */}
        {allAgents.map(a => (
          <AgentNode key={a.id} agent={a} selected={selected === a.id}
            onSelect={onSelect} dim={!!selected && selected !== a.id} />
        ))}
      </svg>

      <div style={{ position: "absolute", top: 10, left: 14, pointerEvents: "none" }}>
        <div className="eyebrow" style={{ color: "var(--tx-2)" }}>◇ Intelligence Network</div>
        <div className="mono faint" style={{ fontSize: 9, marginTop: 2 }}>
          {ALL_AGENTS.length} agents · 4 divisions · N/W/S/E layout · click any node to tune
        </div>
      </div>
      <div style={{ position: "absolute", bottom: 8, left: 14, display: "flex", gap: 16, pointerEvents: "none" }}>
        {[["Analyst → Dir","rgba(74,158,255,0.8)"], ["Risk → Dir","rgba(245,166,35,0.8)"], ["Research → Dir","rgba(38,212,200,0.8)"], ["Dir → CIO","rgba(74,158,255,0.5)"], ["CIO → Trading","rgba(155,116,245,0.8)"]].map(([l, c]) => (
          <span key={l} className="mono faint" style={{ fontSize: 8.5, display: "inline-flex", gap: 5, alignItems: "center" }}>
            <i style={{ width: 9, height: 1.5, background: c }} /> {l}
          </span>
        ))}
      </div>
    </div>
  );
}

/* ---- HQ widgets ---- */
function KpiTile({ label, value, accent, foot, footDir, ico }) {
  return (
    <div className="panel solid" style={{ padding: "12px 14px", display: "flex", flexDirection: "column", gap: 6 }}>
      <span className="lbl mono row gap6" style={{ fontSize: 9, letterSpacing: "0.12em", textTransform: "uppercase", color: "var(--tx-2)" }}>
        {ico && <Icon name={ico} size={12} />}{label}
      </span>
      <span className="mono" style={{ fontSize: 21, fontWeight: 500, color: accent || "var(--tx-0)", lineHeight: 1 }}>{value}</span>
      {foot && <span className={"mono " + (footDir === "up" ? "up-c" : footDir === "down" ? "down-c" : footDir === "warn" ? "warn-c" : "muted")} style={{ fontSize: 10.5 }}>{foot}</span>}
    </div>
  );
}

function HealthCard({ agent }) {
  const health = agent.health || {};
  const ok = health.status === "Online";
  const degraded = health.status === "Degraded";
  const mode = agent.tune?.status;
  return (
    <div style={{ padding: "9px 12px", borderBottom: "1px solid var(--line)" }}>
      <div className="row between" style={{ marginBottom: 5 }}>
        <span className="row gap7">
          <span style={{ color: agent.hex, fontFamily: "monospace", fontSize: 13 }}>{agent.glyph}</span>
          <b style={{ fontSize: 11.5 }}>{agent.name}</b>
          <span className="faint mono" style={{ fontSize: 8.5 }}>{agent.codename}</span>
        </span>
        <div className="row gap6">
          {mode && mode !== "Active" && <span className="tag" style={{ fontSize: 8, color: "var(--warn)", borderColor: "rgba(245,176,35,0.35)" }}>{mode.toUpperCase()}</span>}
          <Pill tone={ok ? "up" : degraded ? "warn" : ""} live={ok}>{(health.status || "Not Connected").toUpperCase()}</Pill>
        </div>
      </div>
      <div className="row" style={{ gap: 12, marginBottom: 6 }}>
        <span className="mono faint" style={{ fontSize: 9 }}>UP {health.uptime == null ? "—" : health.uptime + "%"}</span>
        <span className="mono faint" style={{ fontSize: 9 }}>{health.latency == null ? "—" : health.latency + "ms"}</span>
        <span className="mono faint" style={{ fontSize: 9 }}>CAL {health.calib == null ? "—" : health.calib}</span>
        <span className="mono faint" style={{ fontSize: 9, marginLeft: "auto" }}>{health.signalsToday == null ? "—" : health.signalsToday + " sig/d"}</span>
      </div>
      <div className="row gap8" style={{ alignItems: "center" }}>
        <span className="mono faint" style={{ fontSize: 8.5, width: 26 }}>LOAD</span>
        <div className="meter flx">
          <i style={{ width: (health.load || 0) + "%", background: (health.load || 0) > 75 ? "var(--warn)" : agent.hex }} />
        </div>
        <span className="mono" style={{ fontSize: 9.5, color: agent.hex, width: 32, textAlign: "right" }}>
          {typeof agent.confidence === "number" ? agent.confidence.toFixed(0) + "%" : "—"}
        </span>
      </div>
    </div>
  );
}

/* ---- Agent Console — works for ALL agents ---- */
const DEFAULT_CONTROLS = {
  toggles: {
    label: "Active Modules",
    keys: ["Primary Analysis", "Cross-Validation", "Historical Patterns", "Adaptive Logic"],
    on: ["Primary Analysis", "Adaptive Logic"],
  },
  sliders: [
    { key: "weight",      label: "CIO weight contribution",  min: 0,  max: 30,  val: 15, unit: "%" },
    { key: "sensitivity", label: "Signal sensitivity",        min: 0,  max: 100, val: 70, unit: ""  },
    { key: "threshold",   label: "Confidence threshold",      min: 40, max: 95,  val: 65, unit: "%" },
  ],
  segs: [
    { key: "mode",  label: "Risk appetite",  opts: ["Conservative", "Moderate", "Aggressive"], val: "Moderate" },
    { key: "speed", label: "Decision speed", opts: ["Slow", "Medium", "Fast"],                 val: "Medium"   },
  ],
  commands: ["Recalibrate", "Force Refresh", "Reset to Default", "Shadow Mode", "Pause Agent", "Boost Priority"],
};

function getControls(agent) {
  return (typeof AGENT_CONTROLS !== "undefined" && AGENT_CONTROLS[agent.id]) || DEFAULT_CONTROLS;
}

function Seg({ opts, val, onChange }) {
  return (
    <div className="seg">
      {opts.map(o => <button key={o} className={val === o ? "on" : ""} onClick={() => onChange(o)}>{o}</button>)}
    </div>
  );
}
function Slider({ label, min, max, val, unit, onChange, color = "var(--cyan-2)" }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <div className="row between" style={{ marginBottom: 6 }}>
        <span style={{ fontSize: 11.5 }}>{label}</span>
        <span className="mono" style={{ fontSize: 11, color }}>{val}{unit}</span>
      </div>
      <input type="range" className="rng" min={min} max={max} value={val} onChange={e => onChange(+e.target.value)} />
    </div>
  );
}

function AgentConsole({ agent, onClose, onTune, toast }) {
  const ctrl   = getControls(agent);
  // Read the PERSISTED config for this agent — this is the same object a
  // backend receives via ApexConfig.allAgents(); nothing here is throwaway UI state.
  const stored = ApexConfig.agent(agent.id);
  const init   = {
    ...stored,
    contribution: stored.contribution ?? agent.contribution ?? 15,
    toggles: (stored.toggles && stored.toggles.length) ? stored.toggles : ctrl.toggles.on.slice(),
    sliders: { ...Object.fromEntries(ctrl.sliders.map(s => [s.key, s.val])), ...stored.sliders },
    segs:    { ...Object.fromEntries(ctrl.segs.map(s    => [s.key, s.val])), ...stored.segs },
  };
  const [t, setT] = useState(init);
  const [cmd, setCmd] = useState("");

  const persist = next => {
    setT(next);
    ApexConfig.setAgent(agent.id, next);   // ← persisted + pushed to backend when wired
    if (onTune) onTune(agent.id, {
      tune: next, contribution: next.contribution,
      health: { status: next.status === "Paused" ? "Paused" : next.status === "Shadow" ? "Shadow" : agent.health?.status || "Not Connected" },
    });
  };
  const set      = patch => persist({ ...t, ...patch });
  const sendCmd  = text => {
    if (!text) return;
    const entry = { t: new Date().toLocaleTimeString("en-US", { hour12: false }).slice(0, 8), text };
    persist({ ...t, log: [entry, ...t.log].slice(0, 8) });
    toast && toast(`${agent.name}: "${text}"`);
    setCmd("");
  };
  const toggleSrc = k => set({ toggles: t.toggles.includes(k) ? t.toggles.filter(x => x !== k) : [...t.toggles, k] });

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <div className="drawer">
        <div className="panel-h" style={{ flex: "none" }}>
          <span style={{ color: agent.hex, fontFamily: "monospace", fontSize: 16 }}>{agent.glyph}</span>
          <span className="ttl">{agent.name} Console</span>
          <span className="sub">{agent.codename}</span>
          <div className="right">
            <button className="iconbtn" onClick={onClose}><Icon name="x" size={15} /></button>
          </div>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: 16 }}>
          <div className="mono faint" style={{ fontSize: 10.5, marginBottom: 10, lineHeight: 1.5 }}>
            {agent.role} · CIO weight <b style={{ color: agent.hex }}>{t.contribution}%</b>
          </div>
          <div style={{ padding: "7px 10px", borderRadius: 6, background: "var(--bg-2)", border: "1px solid var(--line)", marginBottom: 14 }}>
            <div className="row gap6" style={{ alignItems: "flex-start" }}>
              <Icon name="check" size={11} className="cyan-c" style={{ flex: "none", marginTop: 1 }} />
              <span className="faint" style={{ fontSize: 9.5, lineHeight: 1.5 }}>
                Every control below is saved to <b className="mono" style={{ color: "var(--tx-1)" }}>config.agents.{agent.id}</b> and survives reload.
                A wired backend reads it via <span className="mono">ApexConfig.allAgents()</span> and receives each change through <span className="mono">ApexConfig.backend.save()</span>.
              </span>
            </div>
          </div>

          <div className="eyebrow" style={{ marginBottom: 9 }}>Operating Mode</div>
          <div style={{ marginBottom: 14 }}>
            <Seg opts={["Active", "Shadow", "Paused"]} val={t.status} onChange={v => set({ status: v })} />
          </div>

          <div className="eyebrow" style={{ marginBottom: 9 }}>Characteristics</div>
          <div className="row between" style={{ marginBottom: 10 }}>
            <span style={{ fontSize: 11.5 }}>Risk appetite</span>
            <Seg opts={["Conservative", "Moderate", "Aggressive"]} val={t.risk} onChange={v => set({ risk: v })} />
          </div>
          <div className="row between" style={{ marginBottom: 14 }}>
            <span style={{ fontSize: 11.5 }}>Decision speed</span>
            <Seg opts={["Slow", "Medium", "Fast"]} val={t.speed} onChange={v => set({ speed: v })} />
          </div>
          <Slider label="Contribution weight" min={0} max={40} val={t.contribution} unit="%"
            color={agent.hex} onChange={v => set({ contribution: v })} />
          <Slider label="Signal sensitivity" min={0} max={100} val={t.sensitivity}
            onChange={v => set({ sensitivity: v })} />

          <div className="eyebrow" style={{ margin: "6px 0 9px" }}>{ctrl.toggles.label}</div>
          <div className="row wrap" style={{ gap: 6, marginBottom: 16 }}>
            {ctrl.toggles.keys.map(k => {
              const on = t.toggles.includes(k);
              return (
                <button key={k} onClick={() => toggleSrc(k)} className="row gap6"
                  style={{ border: "1px solid " + (on ? agent.hex + "66" : "var(--line)"),
                    background: on ? agent.hex + "14" : "transparent", borderRadius: 6,
                    padding: "4px 9px", cursor: "pointer",
                    color: on ? "var(--tx-0)" : "var(--tx-2)", fontFamily: "var(--sans)", fontSize: 11 }}>
                  <i style={{ width: 5, height: 5, borderRadius: 5, background: on ? agent.hex : "var(--tx-3)" }} />
                  {k}
                </button>
              );
            })}
          </div>
          {ctrl.sliders.map(s => (
            <Slider key={s.key} label={s.label} min={s.min} max={s.max}
              val={t.sliders[s.key] ?? s.val} unit={s.unit} color={agent.hex}
              onChange={v => set({ sliders: { ...t.sliders, [s.key]: v } })} />
          ))}
          {ctrl.segs.map(s => (
            <div key={s.key} className="row between" style={{ marginBottom: 14 }}>
              <span style={{ fontSize: 11.5 }}>{s.label}</span>
              <Seg opts={s.opts} val={t.segs[s.key] ?? s.val}
                onChange={v => set({ segs: { ...t.segs, [s.key]: v } })} />
            </div>
          ))}

          <div className="eyebrow" style={{ margin: "6px 0 9px" }}>Send Directive</div>
          <div className="row wrap" style={{ gap: 6, marginBottom: 10 }}>
            {ctrl.commands.map(c => (
              <button key={c} className="btn sm ghost" style={{ fontSize: 10.5, padding: "4px 9px" }}
                onClick={() => sendCmd(c)}>{c}</button>
            ))}
          </div>
          <div className="row gap6" style={{ marginBottom: 14 }}>
            <input value={cmd} onChange={e => setCmd(e.target.value)}
              onKeyDown={e => e.key === "Enter" && sendCmd(cmd.trim())}
              placeholder={`Command ${agent.name}…`}
              style={{ flex: 1, background: "var(--bg-2)", border: "1px solid var(--line)", borderRadius: 6,
                color: "var(--tx-0)", fontFamily: "var(--sans)", fontSize: 12, padding: "7px 10px" }} />
            <button className="btn sm primary" onClick={() => sendCmd(cmd.trim())}>
              <Icon name="bolt" size={12} />
            </button>
          </div>

          {t.log.length > 0 && (
            <>
              <div className="eyebrow" style={{ marginBottom: 7 }}>Directive Log</div>
              {t.log.map((e, i) => (
                <div key={i} className="row gap8" style={{ padding: "5px 0", borderBottom: "1px solid var(--line)" }}>
                  <span className="mono faint" style={{ fontSize: 9.5 }}>{e.t}</span>
                  <span style={{ fontSize: 11, color: "var(--tx-1)" }}>{e.text}</span>
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </>
  );
}

function CommandCenter({ agents, onRename, onOpenAgent, goWorkspace, onTune, toast, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const [sel, setSel]             = useState(null);
  const [consoleId, setConsoleId] = useState(null);
  // Real global Circuit Breaker state (APEXTR-INFRA-043/046) — meaningful even
  // with zero portfolio data, unlike a confidence/DIS/VaR-shaped tile would be.
  const { breaker: cbStatus } = useCircuitBreakerStatus();

  // Merge live AGENTS (ticking confidence) with static ALL_AGENTS for the network.
  // Directors/CIO/Risk/Trading agents aren't in the `agents` roster state (that
  // array is Analyst-specialist-shaped: confidence/contribution/tune), but
  // ApexAgentHealth (APEXTR-API-001) is keyed by plain agent_id/director_id and
  // covers them too — real status for a Director flows in the same way, without
  // needing them folded into `agents`.
  const allNetworkAgents = useMemo(() =>
    ALL_AGENTS.filter(a => a.id !== "cio_leader").map(a => {
      const live = agents.find(x => x.id === a.id);
      if (live) return { ...a, confidence: live.confidence, health: live.health, tune: live.tune };
      const realStatus = ApexAgentHealth.displayStatus(a.id);
      return realStatus === "Not Connected" ? a : { ...a, health: { ...a.health, status: realStatus } };
    }),
  [agents]);

  const wsum     = agents.reduce((s, a) => s + a.contribution, 0);
  const haveConf = agents.some(a => typeof a.confidence === "number");
  const sysConf  = haveConf ? Math.round(agents.reduce((s, a) => s + (a.confidence || 0) * a.contribution, 0) / wsum) : null;
  const aligned  = agents.filter(a => a.confidence >= 60).length;

  // Research Confidence (Phase 2 M5, per Phase 1 M8's standing commitment):
  // mirrors Analyst Confidence's shape, but averaged across Bull/Bear's own
  // real AgentRun.output.confidence for the currently focused run — equal
  // weight, since the two are co-equal division members by design (the same
  // 50/50 normalize_weights split the backend itself uses absent any other
  // signal). Null (never 0/fabricated) until at least one has completed.
  const researchRuns = (pipeline.agentRuns || []).filter(a =>
    (a.agent_id === "bull_researcher" || a.agent_id === "bear_researcher") && typeof a.output?.confidence === "number");
  const researchConf = researchRuns.length
    ? Math.round(researchRuns.reduce((s, a) => s + a.output.confidence, 0) / researchRuns.length)
    : null;

  const consoleAgent = allNetworkAgents.find(a => a.id === consoleId);
  const handleSelect = id => { setSel(id); setConsoleId(id); };

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx">
          <div className="crumb">Operations / Strategic Headquarters</div>
          <h1>Command Center</h1>
        </div>
        <div className="row gap8">
          <Pill>SIMULATED MARKET DATA</Pill>
          <button className="btn primary sm" onClick={goWorkspace}><Icon name="command" size={13} />CIO Workspace</button>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope={`All ${ALL_AGENTS.length} agents`} />

      {/* KPI strip */}
      <div className="grid" style={{ gridTemplateColumns: "repeat(8,1fr)" }}>
        <KpiTile label="Analyst Confidence" value={sysConf == null ? "—" : sysConf + "%"} accent="var(--cyan-2)" foot="Awaiting agent connection" ico="brain" />
        <KpiTile label="Research Confidence" value={researchConf == null ? "—" : researchConf + "%"} accent="var(--cyan-2)" foot={researchRuns.length ? "Bull/Bear, current run" : "Not connected"} ico="war" />
        <KpiTile label="Circuit Breaker" value={cbStatus ? cbStatus.status : "—"}
          accent={cbStatus?.status === "HALTED" ? "var(--down)" : cbStatus?.status === "ACTIVE" ? "var(--up)" : undefined}
          foot={cbStatus ? (cbStatus.status === "HALTED" ? "Trading halted" : "No active halt") : "Not connected"} ico="shield" />
        <KpiTile label="Analyst Consensus" value={"— / " + agents.length} foot="No live signal yet" ico="agents" />
        <KpiTile label="Total Agents" value={ALL_AGENTS.length} foot="across 4 divisions" ico="flow" />
        <KpiTile label="Signals Today" value="—" foot="not connected" ico="bolt" />
        <KpiTile label="System Focus" value={focusSymbol || "None set"} accent={focusSymbol ? "var(--cyan-2)" : undefined} foot="system-wide analysis target" ico="scope" />
        <KpiTile label="Opportunities" value={OPPORTUNITIES.length} foot="none detected" ico="scope" />
      </div>

      {/* Network + Health */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 310px" }}>
        <Panel className="solid" noBody style={{ display: "flex", flexDirection: "column" }}>
          <div className="panel-h">
            <span className="ttl">Intelligence Network</span>
            <span className="sub">All {ALL_AGENTS.length} agents · click any node to tune</span>
            <div className="right">
              {sel && (
                <>
                  <button className="btn sm primary" onClick={() => setConsoleId(sel)}>
                    <Icon name="settings" size={11} />Console
                  </button>
                  {agents.find(a => a.id === sel) && (
                    <button className="btn sm ghost" onClick={() => onOpenAgent(sel)}>
                      Workspace <Icon name="chevron" size={11} />
                    </button>
                  )}
                </>
              )}
              <button className="iconbtn" style={{ width: 26, height: 26 }}><Icon name="maximize" size={13} /></button>
            </div>
          </div>
          <div style={{ flex: 1, minHeight: 540 }}>
            <Bridge allAgents={allNetworkAgents} selected={sel} onSelect={handleSelect} conv={sysConf} />
          </div>
        </Panel>

        <Panel className="solid" title="Agent Health" sub="All 4 divisions · click to tune"
          right={<Pill>{allNetworkAgents.filter(a => a.health?.status === "Online").length + "/" + ALL_AGENTS.length + " ONLINE"}</Pill>}
          bodyStyle={{ padding: 0, maxHeight: 530, overflowY: "auto" }}>
          {TEAMS.map((team, ti) => (
            <React.Fragment key={team.id}>
              <div style={{ padding: "5px 12px", background: "var(--bg-2)",
                borderTop: ti > 0 ? "1px solid var(--line-2)" : "none",
                borderBottom: "1px solid var(--line)" }}>
                <span className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", letterSpacing: "0.1em" }}>
                  ◦ {team.name.toUpperCase()}
                </span>
              </div>
              <div onClick={() => handleSelect(team.leader.id)} style={{ cursor: "pointer" }}>
                <HealthCard agent={{ ...team.leader, ...allNetworkAgents.find(x => x.id === team.leader.id) }} />
              </div>
              {team.members.map(m => (
                <div key={m.id} onClick={() => handleSelect(m.id)} style={{ cursor: "pointer", paddingLeft: 8 }}>
                  <HealthCard agent={{ ...m, ...allNetworkAgents.find(x => x.id === m.id) }} />
                </div>
              ))}
            </React.Fragment>
          ))}
          <div className="row between" style={{ padding: "10px 12px" }}>
            <span className="lbl mono" style={{ fontSize: 9 }}>ANALYST DIV · MEAN CAL</span>
            <span className="mono faint" style={{ fontSize: 13 }}>—</span>
          </div>
        </Panel>
      </div>

      {/* Opportunity radar + threats */}
      <div className="grid" style={{ gridTemplateColumns: "1.35fr 1fr" }}>
        <Panel className="solid" title="Market Opportunity Radar" sub="CIO Ranked"
          right={<button className="btn sm ghost" onClick={goWorkspace}>Trade <Icon name="chevron" size={11} /></button>}
          bodyStyle={{ padding: 0 }}>
          {OPPORTUNITIES.length ? (
            <table className="dt">
              <thead><tr><th>Symbol</th><th>Bias</th><th>Analysts</th><th style={{ width: 150 }}>Conviction</th><th>Thesis</th></tr></thead>
              <tbody>
                {OPPORTUNITIES.map((o, i) => (
                  <tr key={i} style={{ cursor: "pointer" }} onClick={goWorkspace}>
                    <td style={{ color: "var(--tx-0)", fontWeight: 600 }}>{o.tkr}</td>
                    <td><span className={o.dir === "CALL" ? "up-c" : "down-c"}>{o.dir}</span></td>
                    <td className="faint">{o.by.length}/4</td>
                    <td className="mono">{o.conv}%</td>
                    <td className="faint" style={{ fontSize: 10.5 }}>{o.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <EmptyState icon="scope" text="No opportunities detected — Analyst Division is not connected to a backend or model yet." />}
        </Panel>

        <Panel className="solid" title="Threat Detection" sub="Risk Radar"
          right={<Pill>{THREATS.length} ACTIVE</Pill>} bodyStyle={{ padding: 0 }}>
          {THREATS.length ? THREATS.map((t, i) => {
            const col = t.sev === "high" ? "var(--down)" : t.sev === "med" ? "var(--warn)" : "var(--tx-2)";
            return (
              <div key={i} className="row gap10"
                style={{ padding: "11px 14px", borderBottom: i < THREATS.length - 1 ? "1px solid var(--line)" : "none", alignItems: "flex-start" }}>
                <i style={{ width: 8, height: 8, borderRadius: 2, background: col, marginTop: 3, flex: "none", boxShadow: `0 0 7px ${col}` }} />
                <div className="flx">
                  <div style={{ fontSize: 12, fontWeight: 500 }}>{t.label}</div>
                  <div className="faint" style={{ fontSize: 10.5 }}>{t.detail}</div>
                </div>
                <span className="mono" style={{ fontSize: 8.5, color: col, textTransform: "uppercase" }}>{t.sev}</span>
              </div>
            );
          }) : <EmptyState icon="risk" text="No threats detected — Risk Division is not connected to a backend or model yet." />}
        </Panel>
      </div>

      {/* Regime + system conf + digital twin */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr 1fr" }}>
        <Panel className="solid" title="Market Regime Monitor" sub="Detected">
          <EmptyState icon="trend" text="Not detected — Macro Analyst is not connected to a backend or model yet." />
        </Panel>

        <Panel className="solid" title="Analyst Division Confidence" sub="Analyst division · calibration">
          <div className="row gap12" style={{ alignItems: "center", marginBottom: 12 }}>
            <RadialGauge value={sysConf} size={68} label="Aggregate" color="var(--cyan)" thick={6} />
            <div className="flx">
              <div className="lbl mono" style={{ fontSize: 8, color: "var(--tx-2)", marginBottom: 6 }}>ANALYST DIVISION (CIO FEED)</div>
              {agents.map(a => (
                <div key={a.id} style={{ marginBottom: 6 }}>
                  <div className="row between" style={{ marginBottom: 2 }}>
                    <span className="row gap5" style={{ fontSize: 10.5 }}>
                      <span style={{ color: a.hex, fontFamily: "monospace", fontSize: 10 }}>{a.glyph}</span>{a.name}
                    </span>
                    <span className="mono faint" style={{ fontSize: 10 }}>—</span>
                  </div>
                  <div className="meter" style={{ height: 3 }}><i style={{ width: "0%", background: a.hex }} /></div>
                </div>
              ))}
            </div>
          </div>
          <div style={{ paddingTop: 10, borderTop: "1px solid var(--line)" }}>
            <div className="lbl mono" style={{ fontSize: 8, color: "var(--tx-2)", marginBottom: 8 }}>TEAM LEADERS</div>
            {[RESEARCH_DIRECTOR_AGENT, RISK_DIRECTOR_AGENT, CIO_LEADER].map(leader => {
              // Real per-Director confidence (Phase 2/3) — a Director with no
              // DirectorSynthesis row for the current run (CIO never writes one;
              // it persists CioRecommendation instead) correctly stays "—".
              const synthesis = (pipeline.directorSyntheses || []).find(s => s.director_id === leader.id);
              return (
                <div key={leader.id} className="row between" style={{ marginBottom: 6 }}>
                  <span className="row gap6" style={{ fontSize: 10.5 }}>
                    <span style={{ color: leader.hex, fontFamily: "monospace", fontSize: 10 }}>{leader.glyph}</span>
                    {leader.name}
                  </span>
                  <span className="mono faint" style={{ fontSize: 10.5 }}>{synthesis ? synthesis.confidence + "%" : "—"}</span>
                </div>
              );
            })}
          </div>
        </Panel>

        <Panel className="solid" title="Digital Twin" sub="48h Scenarios">
          <EmptyState icon="scope" text="No scenario projections — Digital Twin engine is not connected to a backend or model yet." />
        </Panel>
      </div>

      {consoleAgent && (
        <AgentConsole key={consoleAgent.id} agent={consoleAgent}
          onClose={() => setConsoleId(null)} onTune={onTune} toast={toast} />
      )}
    </div>
  );
}

Object.assign(window, { CommandCenter, KpiTile });
