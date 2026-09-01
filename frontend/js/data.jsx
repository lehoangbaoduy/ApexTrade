/* ============================================================
   ApexTrade — data model (AI Investment Committee architecture)
   Agents = specialist intelligence providers → Apex CIO decides
   NOTE: No backend/model is wired up yet. All agent metrics,
   health, outputs, synthesis and portfolio-intelligence content
   are intentionally empty/null — the UI renders "Not available"
   until real data is connected. Only structural identity (name,
   role, glyph, color) and simulated-market math utilities remain.
   ============================================================ */

const NA = "—"; // compact inline "no value"
const NA_TEXT = "Not available"; // prose placeholder

function rng(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function genCandles(n, seed, base, vol) {
  const r = rng(seed); const out = []; let price = base; let t = Date.now() - n * 60000;
  for (let i = 0; i < n; i++) {
    const drift = (r() - 0.47) * vol; const o = price; const c = Math.max(1, o + drift * o);
    const hi = Math.max(o, c) + r() * vol * o * 0.6; const lo = Math.min(o, c) - r() * vol * o * 0.6;
    out.push({ t: t + i * 60000, o, h: hi, l: lo, c, v: Math.round((0.5 + r()) * 1e6) }); price = c;
  }
  return out;
}
function ema(data, period) {
  const k = 2 / (period + 1); const out = []; let prev;
  data.forEach((d, i) => { prev = i === 0 ? d.c : d.c * k + prev * (1 - k); out.push(prev); });
  return out;
}
function rsiSeries(data, period) {
  const out = []; let g = 0, l = 0;
  for (let i = 1; i < data.length; i++) {
    const ch = data[i].c - data[i - 1].c; const up = Math.max(ch, 0), dn = Math.max(-ch, 0);
    if (i <= period) { g += up; l += dn; out.push(50); if (i === period) { g /= period; l /= period; } }
    else { g = (g * (period - 1) + up) / period; l = (l * (period - 1) + dn) / period;
      const rs = l === 0 ? 100 : g / l; out.push(100 - 100 / (1 + rs)); }
  }
  return [50, ...out];
}

// ---- additional indicator math ----
function sma(data, period) {
  const out = []; let sum = 0;
  data.forEach((d, i) => { sum += d.c; if (i >= period) sum -= data[i - period].c; out.push(i >= period - 1 ? sum / period : null); });
  return out;
}
function vwap(data) {
  const out = []; let pv = 0, vv = 0;
  data.forEach((d, i) => { const tp = (d.h + d.l + d.c) / 3; pv += tp * d.v; vv += d.v; out.push(pv / vv); });
  return out;
}
function stddev(data, period) {
  const m = sma(data, period); const out = [];
  data.forEach((d, i) => {
    if (i < period - 1) { out.push(null); return; }
    let s = 0; for (let k = i - period + 1; k <= i; k++) s += (data[k].c - m[i]) ** 2;
    out.push(Math.sqrt(s / period));
  });
  return out;
}
function bollinger(data, period = 20, mult = 2) {
  const m = sma(data, period), sd = stddev(data, period);
  return { mid: m, upper: m.map((v, i) => v == null ? null : v + mult * sd[i]), lower: m.map((v, i) => v == null ? null : v - mult * sd[i]) };
}
function atr(data, period = 14) {
  const tr = data.map((d, i) => i === 0 ? d.h - d.l : Math.max(d.h - d.l, Math.abs(d.h - data[i - 1].c), Math.abs(d.l - data[i - 1].c)));
  const out = []; let prev;
  tr.forEach((t, i) => { prev = i === 0 ? t : (prev * (period - 1) + t) / period; out.push(prev); });
  return out;
}
function supertrend(data, period = 10, mult = 3) {
  const a = atr(data, period); const out = []; let dir = 1, st = data[0].c;
  data.forEach((d, i) => {
    const hl = (d.h + d.l) / 2; const up = hl - mult * a[i], dn = hl + mult * a[i];
    if (d.c > st) dir = 1; else if (d.c < st) dir = -1;
    st = dir === 1 ? Math.max(up, i ? (out[i - 1]?.dir === 1 ? out[i - 1].v : up) : up) : Math.min(dn, i ? (out[i - 1]?.dir === -1 ? out[i - 1].v : dn) : dn);
    out.push({ v: st, dir });
  });
  return out;
}
function macd(data, fast = 12, slow = 26, sig = 9) {
  const ef = ema(data, fast), es = ema(data, slow);
  const line = ef.map((v, i) => v - es[i]);
  const sigArr = []; let prev; const k = 2 / (sig + 1);
  line.forEach((v, i) => { prev = i === 0 ? v : v * k + prev * (1 - k); sigArr.push(prev); });
  return { line, signal: sigArr, hist: line.map((v, i) => v - sigArr[i]) };
}
function stochastic(data, period = 14, smooth = 3) {
  const kArr = data.map((d, i) => {
    const s = Math.max(0, i - period + 1); let hi = -Infinity, lo = Infinity;
    for (let j = s; j <= i; j++) { hi = Math.max(hi, data[j].h); lo = Math.min(lo, data[j].l); }
    return hi === lo ? 50 : (d.c - lo) / (hi - lo) * 100;
  });
  const dArr = kArr.map((_, i) => { const s = Math.max(0, i - smooth + 1); let sum = 0, n = 0; for (let j = s; j <= i; j++) { sum += kArr[j]; n++; } return sum / n; });
  return { k: kArr, d: dArr };
}

// ---- empty health/telemetry shape (agent not wired to a backend/model yet) ----
const NO_HEALTH = { status: "Not Connected", uptime: null, latency: null, signalsToday: null, calib: null, load: null };

// ---- SPECIALIST INTELLIGENCE AGENTS (identity only — no live output yet) ----
// Contribution weights below are rescaled (largest-remainder rounding) so
// the full 7-member ANALYST_AGENTS roster sums to exactly 100 — see Phase 1
// M8 in docs/IMPLEMENTATION_PLAN.md. The original 4-member AGENTS-only
// weights (22/31/29/18) summed to 100 by construction; EXTRA_ANALYSTS'
// weights (14/11/18) were never rescaled to fit alongside them.
const AGENTS = [
  { id: "news", name: "News Analyst", codename: "INTEL-01", glyph: "◢", role: "News Momentum Intelligence", color: "var(--news)", hex: "#56c2f8",
    blurb: "Breaking news, catalysts, analyst actions, SEC filings & social sentiment acceleration.",
    confidence: null, contribution: 15, health: { ...NO_HEALTH }, outputs: [], indicators: [], synthesis: null },
  { id: "tech", name: "Tech Analyst", codename: "INTEL-02", glyph: "◣", role: "Technical Analysis Intelligence", color: "var(--tech)", hex: "#4d7ee8",
    blurb: "Trend, momentum, structure, multi-timeframe patterns, support/resistance & entry zones.",
    confidence: null, contribution: 22, health: { ...NO_HEALTH }, outputs: [], indicators: [], synthesis: null },
  { id: "flow", name: "Flow Analyst", codename: "INTEL-03", glyph: "◤", role: "Options Flow Intelligence", color: "var(--flow)", hex: "#7b8fe8",
    blurb: "Unusual activity, dark pools, gamma exposure, OI, dealer positioning & volatility.",
    confidence: null, contribution: 20, health: { ...NO_HEALTH }, outputs: [], indicators: [], synthesis: null },
  { id: "macro", name: "Macro Analyst", codename: "INTEL-04", glyph: "◥", role: "Macro & Earnings Intelligence", color: "var(--macro)", hex: "#29b6f6",
    blurb: "Economic events, Fed, CPI/GDP, earnings strength, sector rotation & market regime.",
    confidence: null, contribution: 13, health: { ...NO_HEALTH }, outputs: [], indicators: [], synthesis: null },
];

const EXTRA_ANALYSTS = [
  { id: "fundamental", name: "Fundamental Analyst", codename: "INTEL-05", glyph: "◑", role: "Fundamental Analysis Intelligence", color: "var(--news)", hex: "#3388ff",
    blurb: "Earnings quality, valuation multiples, balance sheet strength, insider activity & institutional ownership.",
    confidence: null, contribution: 10, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "sentiment", name: "Sentiment Analyst", codename: "INTEL-06", glyph: "◐", role: "Market Sentiment Intelligence", color: "var(--news)", hex: "#5bc0eb",
    blurb: "Social sentiment, analyst consensus, retail flow, short interest & market psychology.",
    confidence: null, contribution: 8, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "tech_scanner", name: "Technical Scanner", codename: "INTEL-07", glyph: "◓", role: "Multi-Symbol Technical Scan", color: "var(--tech)", hex: "#6699ff",
    blurb: "Cross-market screening for breakouts, momentum divergence, relative strength & high-quality setups.",
    confidence: null, contribution: 12, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
];

const CIO = { id: "cio", name: "Apex CIO", codename: "CORE", role: "Chief Investment Officer AI", color: "var(--cio)", hex: "#2fe6e6" };

// ---- EXTENDED AGENT OBJECTS: Team Leaders + Research / Risk / Trading specialists ----
const ANALYST_DIRECTOR = {
  id: "analyst_dir", name: "Analyst Director", codename: "TEAM-01", glyph: "⬡",
  role: "Analyst Division Lead · synthesizes specialist feeds", color: "var(--tx-0)", hex: "#4a9eff",
  confidence: null, contribution: 100, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};

const ANALYST_AGENTS = [...AGENTS, ...EXTRA_ANALYSTS];

const RESEARCH_DIRECTOR_AGENT = {
  id: "research_dir", name: "Research Director", codename: "TEAM-02", glyph: "◉",
  role: "Research Division Lead · arbitrates Bull vs Bear thesis", color: "var(--cyan)", hex: "#26d4c8",
  confidence: null, contribution: 100, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const BULL_RESEARCHER_AGENT = {
  id: "bull_researcher", name: "Bull Researcher", codename: "INTEL-BULL", glyph: "▲",
  role: "Bullish thesis construction · adversarial balance", color: "var(--up)", hex: "#22d4a0",
  confidence: null, contribution: 50, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const BEAR_RESEARCHER_AGENT = {
  id: "bear_researcher", name: "Bear Researcher", codename: "INTEL-BEAR", glyph: "▼",
  role: "Bearish thesis construction · adversarial balance", color: "var(--down)", hex: "#1fc8e0",
  confidence: null, contribution: 50, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};

const RISK_DIRECTOR_AGENT = {
  id: "risk_dir", name: "Risk Director", codename: "TEAM-03", glyph: "⬢",
  role: "Risk Division Lead · 6 risk agents · veto authority", color: "var(--warn)", hex: "#f5b023",
  confidence: null, contribution: 100, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const RISK_AGENTS = [
  { id: "pos_risk", name: "Position Risk Agent", codename: "RISK-01", glyph: "▸", role: "Individual position exposure monitoring", color: "var(--warn)", hex: "#f5a030",
    confidence: null, contribution: 20, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "port_risk", name: "Portfolio Risk Agent", codename: "RISK-02", glyph: "▹", role: "Portfolio-level risk metrics & VaR", color: "var(--warn)", hex: "#f0b840",
    confidence: null, contribution: 22, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "event_risk", name: "Event Risk Agent", codename: "RISK-03", glyph: "◇", role: "Upcoming event detection & risk flagging", color: "var(--warn)", hex: "#e88c18",
    confidence: null, contribution: 16, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "opts_risk", name: "Options Risk Agent", codename: "RISK-04", glyph: "⬦", role: "Options Greeks & volatility risk monitoring", color: "var(--warn)", hex: "#f5c050",
    confidence: null, contribution: 18, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "compliance", name: "Compliance & Guardrail", codename: "RISK-05", glyph: "▪", role: "Rule enforcement · concentration limits · guardrails", color: "var(--warn)", hex: "#e07820",
    confidence: null, contribution: 14, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
  { id: "corr_shield_ag", name: "Correlation Shield", codename: "RISK-06", glyph: "◫", role: "Correlation matrix · cluster analysis · DIS scoring", color: "var(--warn)", hex: "#f5d465",
    confidence: null, contribution: 10, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [] },
];

const CIO_LEADER = {
  id: "cio_leader", name: "Apex CIO", codename: "CORE", glyph: "◈",
  role: "Chief Investment Officer AI · final decision + execution", color: "var(--cyan-2)", hex: "#7c5cbf",
  confidence: null, contribution: 100, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const STRATEGY_ARCHITECT_AGENT = {
  id: "strategy_arch", name: "Strategy Architect", codename: "TRADE-01", glyph: "◆",
  role: "Trade construction · position sizing · risk management", color: "var(--cyan-2)", hex: "#9b74f5",
  confidence: null, contribution: 60, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const TRADE_AUDITOR_AGENT = {
  id: "trade_auditor", name: "Trade Auditor", codename: "TRADE-02", glyph: "◧",
  role: "Post-execution audit · alpha decay · agent reliability", color: "var(--tx-2)", hex: "#b899f7",
  confidence: null, contribution: 40, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const TRADER_AGENT = {
  id: "trader", name: "Trader Agent", codename: "TRADE-03", glyph: "◎",
  role: "Execution & order management · optimal fill", color: "var(--cyan-2)", hex: "#c87df7",
  confidence: null, contribution: 25, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};
const TRADING_DIRECTOR_AGENT = {
  id: "trading_dir", name: "Trading Director", codename: "TEAM-04", glyph: "◬",
  role: "Trading Division Lead · execution oversight · CIO directive fulfilment", color: "var(--cyan-2)", hex: "#8a5cf5",
  confidence: null, contribution: 100, health: { ...NO_HEALTH }, synthesis: null, outputs: [], indicators: [],
};

// ---- FULL TEAMS STRUCTURE ----
const TEAMS = [
  { id: "analyst", name: "Analyst Division", stage: "Analysis", color: "#4a9eff", leader: ANALYST_DIRECTOR, members: ANALYST_AGENTS },
  { id: "research", name: "Research Division", stage: "Research Debate", color: "#26d4c8", leader: RESEARCH_DIRECTOR_AGENT, members: [BULL_RESEARCHER_AGENT, BEAR_RESEARCHER_AGENT] },
  { id: "risk", name: "Risk Division", stage: "Risk Approval", color: "#f5b023", leader: RISK_DIRECTOR_AGENT, members: RISK_AGENTS },
  { id: "trading", name: "Trading Division", stage: "CIO Review", color: "#9b74f5", leader: TRADING_DIRECTOR_AGENT, members: [STRATEGY_ARCHITECT_AGENT, TRADER_AGENT, TRADE_AUDITOR_AGENT] },
];

const ALL_AGENTS = [
  ANALYST_DIRECTOR, ...ANALYST_AGENTS,
  RESEARCH_DIRECTOR_AGENT, BULL_RESEARCHER_AGENT, BEAR_RESEARCHER_AGENT,
  RISK_DIRECTOR_AGENT, ...RISK_AGENTS,
  CIO_LEADER, TRADING_DIRECTOR_AGENT, STRATEGY_ARCHITECT_AGENT, TRADER_AGENT, TRADE_AUDITOR_AGENT,
];

// ---- Per-agent tunable controls (admin-configurable defaults, not live output) ----
const AGENT_CONTROLS = {
  news: {
    toggles: { label: "News Sources", keys: ["Reuters", "Bloomberg", "SEC Filings", "X / Social", "Reddit"], on: ["Reuters", "Bloomberg", "SEC Filings", "X / Social"] },
    sliders: [{ key: "catalyst", label: "Catalyst threshold", min: 0, max: 100, val: 65, unit: "" }, { key: "decay", label: "Signal decay window", min: 5, max: 120, val: 30, unit: "m" }],
    segs: [{ key: "window", label: "Sentiment window", opts: ["15m", "1H", "1D"], val: "1H" }],
    commands: ["Re-scan news now", "Prioritize earnings", "Boost catalyst weight", "Mute low-impact"],
  },
  tech: {
    toggles: { label: "Indicator Set", keys: ["RSI", "MACD", "EMA", "VWAP", "Bollinger", "Volume"], on: ["RSI", "MACD", "EMA", "VWAP"] },
    sliders: [{ key: "pattern", label: "Pattern sensitivity", min: 0, max: 100, val: 58, unit: "" }, { key: "lookback", label: "Trend lookback", min: 10, max: 200, val: 50, unit: "bars" }],
    segs: [{ key: "focus", label: "Timeframe focus", opts: ["Scalp", "Swing", "Position"], val: "Swing" }],
    commands: ["Recompute levels", "Scan breakouts", "Redraw S/R", "Tighten stops"],
  },
  flow: {
    toggles: { label: "Flow Filters", keys: ["Sweeps", "Blocks", "Dark Pool", "Gamma", "OI Δ"], on: ["Sweeps", "Blocks", "Dark Pool", "Gamma"] },
    sliders: [{ key: "minprem", label: "Min premium", min: 100, max: 5000, val: 1000, unit: "K" }, { key: "whale", label: "Whale threshold", min: 1, max: 50, val: 10, unit: "M" }],
    segs: [{ key: "model", label: "Dealer model", opts: ["Naive", "Vanna", "Full Greeks"], val: "Full Greeks" }],
    commands: ["Re-scan flow", "Track whale", "Recompute gamma", "Flag unusual"],
  },
  macro: {
    toggles: { label: "Event Focus", keys: ["CPI", "FOMC", "GDP", "Earnings", "Geopolitical"], on: ["CPI", "FOMC", "Earnings"] },
    sliders: [{ key: "aversion", label: "Risk aversion", min: 0, max: 100, val: 72, unit: "" }, { key: "horizon", label: "Macro horizon", min: 1, max: 90, val: 30, unit: "d" }],
    segs: [{ key: "lens", label: "Sector lens", opts: ["Broad", "Sector", "Single"], val: "Sector" }],
    commands: ["Refresh macro", "Run stress test", "Flag CPI risk", "Rotate defensive"],
  },
};

// ---- CIO FINAL RECOMMENDATION — none until the CIO model is connected ----
const RECO = null;

// ---- Intelligence timeline — empty until agents are wired to a backend ----
const INTEL = [];

// ---- 5-STAGE DECISION PIPELINE ----
// `backendKey` matches app/pipeline/service.py's ALL_STAGES exactly, in the
// same order — the real per-stage status a run reports (QUEUED/RUNNING/
// COMPLETED/FAILED/SKIPPED/NOT_IMPLEMENTED) is looked up by this key, never
// inferred from array position (see ApexPipeline.run in config.jsx: three
// of these five stages are permanently NOT_IMPLEMENTED this phase, so a
// plain progress index would misrepresent them as "pending" rather than
// "not built yet").
const FLOW_STAGES = [
  { k: "Analysis", backendKey: "ANALYSIS", sub: "Analyst Division · 3 active specialists", ico: "agents" },
  { k: "Research Debate", backendKey: "RESEARCH_DEBATE", sub: "Bull vs Bear Researchers", ico: "war" },
  { k: "Risk Approval", backendKey: "RISK_APPROVAL", sub: "6 risk agents · veto authority", ico: "risk" },
  { k: "Trade Construction", backendKey: "TRADE_CONSTRUCTION", sub: "Strategy Architect · sizing", ico: "flow" },
  { k: "CIO Review", backendKey: "CIO_REVIEW", sub: "Final review — informational only this phase", ico: "command" },
];

// ---- No AI-generated opportunities / threats / regime detection yet ----
const OPPORTUNITIES = [];
const THREATS = [];
const REGIMES = [];

// ---- Correlation Matrix Shield — no analysis until Risk agents are connected ----
const CORR_SHIELD = null;

// ---- Post-Trade Auditor data — no trades audited yet ----
const AUDIT_TRADES = [];
const AGENT_RELIABILITY = [];

// ---- Research Division bull/bear debate — not available ----
const RESEARCH = null;

const fmtUSD = (n, d = 0) => n == null ? NA : (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtSign = (n, d = 2) => n == null ? NA : (n >= 0 ? "+" : "−") + Math.abs(n).toFixed(d);
const fmtPct = (n, d = 1) => n == null ? NA : (n >= 0 ? "+" : "−") + Math.abs(n).toFixed(d) + "%";
const agentById = id => ALL_AGENTS.find(a => a.id === id) || CIO;

Object.assign(window, {
  NA, NA_TEXT,
  rng, genCandles, ema, rsiSeries, sma, vwap, stddev, bollinger, atr, supertrend, macd, stochastic,
  AGENTS, CIO, AGENT_CONTROLS, RECO, INTEL, FLOW_STAGES, OPPORTUNITIES, THREATS, REGIMES,
  CORR_SHIELD, AUDIT_TRADES, AGENT_RELIABILITY, RESEARCH,
  ANALYST_DIRECTOR, RESEARCH_DIRECTOR_AGENT, BULL_RESEARCHER_AGENT, BEAR_RESEARCHER_AGENT,
  RISK_DIRECTOR_AGENT, CIO_LEADER, STRATEGY_ARCHITECT_AGENT, TRADE_AUDITOR_AGENT,
  EXTRA_ANALYSTS, ANALYST_AGENTS, RISK_AGENTS, TRADER_AGENT, TRADING_DIRECTOR_AGENT,
  TEAMS, ALL_AGENTS,
  fmtUSD, fmtSign, fmtPct, agentById,
});
