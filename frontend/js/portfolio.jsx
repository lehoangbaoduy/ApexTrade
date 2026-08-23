/* ============================================================
   ApexTrade — Options simulation engine
   Black-Scholes pricing · live spot engine · portfolio store
   (depends on data.jsx, quant.jsx)
   ============================================================ */

const RISK_FREE = 0.045;

// ---- normal CDF / PDF (Abramowitz–Stegun) ----
function normCdf(x) {
  const t = 1 / (1 + 0.2316419 * Math.abs(x));
  const d = 0.3989422804 * Math.exp(-x * x / 2);
  let p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
  return x > 0 ? 1 - p : p;
}
const normPdf = x => 0.3989422804 * Math.exp(-x * x / 2);

// ---- Black-Scholes price + greeks (per-share; T in years) ----
function bs(S, K, T, sig, type) {
  const r = RISK_FREE;
  if (T <= 0 || sig <= 0) {
    const intr = type === "call" ? Math.max(0, S - K) : Math.max(0, K - S);
    return { price: intr, delta: type === "call" ? (S > K ? 1 : 0) : (S < K ? -1 : 0), gamma: 0, theta: 0, vega: 0 };
  }
  const sq = Math.sqrt(T);
  const d1 = (Math.log(S / K) + (r + sig * sig / 2) * T) / (sig * sq);
  const d2 = d1 - sig * sq;
  const Nd1 = normCdf(d1), Nd2 = normCdf(d2), pdf = normPdf(d1);
  let price, delta;
  if (type === "call") { price = S * Nd1 - K * Math.exp(-r * T) * Nd2; delta = Nd1; }
  else { price = K * Math.exp(-r * T) * normCdf(-d2) - S * normCdf(-d1); delta = Nd1 - 1; }
  const gamma = pdf / (S * sig * sq);
  const vega = S * pdf * sq / 100; // per 1 vol point
  const theta = (-(S * pdf * sig) / (2 * sq) - (type === "call" ? 1 : -1) * r * K * Math.exp(-r * T) * (type === "call" ? Nd2 : normCdf(-d2))) / 365;
  return { price: Math.max(0.01, price), delta, gamma, vega, theta };
}

// ---- base implied vol per instrument class ----
function baseIV(sym) {
  const m = symMeta(sym);
  const r = rng(hashBase(sym) + 99);
  if (m.class === "crypto") return 0.62 + r() * 0.5;
  if (m.class === "etf") return 0.13 + r() * 0.12;
  return 0.32 + r() * 0.38;
}

// ---- expiries: weeklies + monthlies from "now" ----
function buildExpiries(sym) {
  const days = [3, 7, 14, 21, 35, 63];
  const now = Date.now();
  return days.map(d => {
    const dt = new Date(now + d * 86400000);
    const label = dt.toLocaleDateString("en-US", { month: "short", day: "2-digit" });
    return { days: d, T: d / 365, label, weekly: d <= 21 };
  });
}

// ---- full option chain for a symbol+expiry ----
function buildChain(sym, spot, expiry) {
  const iv0 = baseIV(sym);
  const step = spot < 5 ? 0.25 : spot < 20 ? 0.5 : spot < 60 ? 1 : spot < 150 ? 2.5 : spot < 400 ? 5 : spot < 1000 ? 10 : 25;
  const atm = Math.round(spot / step) * step;
  const strikes = [];
  for (let i = -8; i <= 8; i++) strikes.push(Math.round((atm + i * step) * 100) / 100);
  const r = rng(hashBase(sym + expiry.days));
  return strikes.filter(k => k > 0).map(K => {
    const moneyness = Math.log(K / spot);
    const skew = 0.18 * Math.abs(moneyness) + (moneyness < 0 ? 0.06 : 0); // smile + put skew
    const iv = Math.max(0.05, iv0 + skew + (r() - 0.5) * 0.02);
    const call = bs(spot, K, expiry.T, iv, "call");
    const put = bs(spot, K, expiry.T, iv, "put");
    const spr = v => Math.max(0.02, v * 0.012 + 0.02);
    const oi = Math.round((2000 + r() * 18000) * Math.exp(-Math.abs(moneyness) * 6));
    const vol = Math.round(oi * (0.1 + r() * 0.6));
    return {
      K, iv,
      call: { ...call, bid: Math.max(0.01, call.price - spr(call.price)), ask: call.price + spr(call.price), oi, vol: Math.round(vol * 1.1) },
      put: { ...put, bid: Math.max(0.01, put.price - spr(put.price)), ask: put.price + spr(put.price), oi: Math.round(oi * 0.9), vol },
    };
  });
}

/* ---------------------------------------------------------
   PORTFOLIO STORE  (module singleton + pub/sub + localStorage)
   --------------------------------------------------------- */
const NAV_BASE = 12_700_000;

function seedPositions() {
  // Paper-trading sandbox starts empty — no pre-filled demo trades.
  return [];
}

const Portfolio = (() => {
  const KEY = "apex_portfolio_v2";
  let state;
  try { const raw = localStorage.getItem(KEY); state = raw ? JSON.parse(raw) : null; } catch { state = null; }
  if (!state || !state.positions) {
    state = { cash: 0, positions: seedPositions(), closed: [], orders: [] };
    // set cash so net liq starts ≈ NAV_BASE + open value
    const mv = state.positions.reduce((s, p) => s + p.mark * p.qty * 100, 0);
    state.cash = NAV_BASE;
  }
  // live spots seeded from universe
  const spots = {};
  state.positions.forEach(p => { if (spots[p.sym] == null) spots[p.sym] = symMeta(p.sym).px; });

  const subs = new Set();
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch {} };
  const emit = () => { persist(); subs.forEach(f => f()); };

  const reprice = () => {
    state.positions.forEach(p => {
      if (spots[p.sym] == null) spots[p.sym] = symMeta(p.sym).px;
      const g = bs(spots[p.sym], p.strike, p.T, p.iv, p.type);
      p.mark = Math.round(g.price * 100) / 100;
      p.delta = g.delta; p.gamma = g.gamma; p.theta = g.theta; p.vega = g.vega;
      p.under = spots[p.sym];
    });
  };
  reprice();

  // live engine: jiggle spots, decay theta, reprice
  setInterval(() => {
    if (!state.positions.length) return;
    Object.keys(spots).forEach(s => {
      const vol = symMeta(s).class === "crypto" ? 0.0016 : 0.0009;
      spots[s] = Math.max(0.01, spots[s] * (1 + (Math.random() - 0.5) * vol * 2));
    });
    reprice();
    emit();
  }, 1500);

  const api = {
    get: () => state,
    spot: (s) => spots[s] != null ? spots[s] : (spots[s] = symMeta(s).px),
    subscribe: (f) => { subs.add(f); return () => subs.delete(f); },
    netLiq: () => state.cash + state.positions.reduce((s, p) => s + p.mark * p.qty * 100, 0),
    openPnL: () => state.positions.reduce((s, p) => s + (p.mark - p.entry) * p.qty * 100, 0),
    place: (o) => {
      // o: { sym, type, side:'buy'|'sell', strike, qty(+), price, days, T, iv, expLabel }
      const signed = o.side === "buy" ? o.qty : -o.qty;
      const cost = o.price * signed * 100; // debit if buy
      state.cash -= cost;
      if (spots[o.sym] == null) spots[o.sym] = symMeta(o.sym).px;
      // merge into existing identical leg
      const ex = state.positions.find(p => p.sym === o.sym && p.type === o.type && p.strike === o.strike && p.expLabel === o.expLabel);
      if (ex) {
        const newQty = ex.qty + signed;
        if (newQty === 0) { state.positions = state.positions.filter(p => p !== ex); }
        else { ex.entry = (ex.entry * ex.qty + o.price * signed) / newQty; ex.qty = newQty; }
      } else {
        state.positions.unshift({
          id: "P" + Date.now().toString(36), sym: o.sym, type: o.type, strike: o.strike, qty: signed,
          days: o.days, T: o.T, iv: o.iv, entry: o.price, mark: o.price, expLabel: o.expLabel, opened: Date.now(),
        });
      }
      state.orders.unshift({ id: "O" + Date.now().toString(36), ...o, signed, ts: Date.now(), status: "Filled" });
      if (state.orders.length > 40) state.orders.pop();
      reprice(); emit();
      return true;
    },
    close: (id) => {
      const p = state.positions.find(x => x.id === id); if (!p) return;
      const proceeds = p.mark * p.qty * 100; state.cash += proceeds;
      const pnl = (p.mark - p.entry) * p.qty * 100;
      state.closed.unshift({ ...p, closedAt: Date.now(), exit: p.mark, pnl });
      if (state.closed.length > 40) state.closed.pop();
      state.positions = state.positions.filter(x => x.id !== id);
      reprice(); emit();
    },
    reset: () => {
      state = { cash: NAV_BASE, positions: seedPositions(), closed: [], orders: [] };
      Object.keys(spots).forEach(k => delete spots[k]);
      state.positions.forEach(p => { spots[p.sym] = symMeta(p.sym).px; });
      reprice(); emit();
    },
    setCash: (amount) => {
      const v = Math.max(0, Math.round(Number(amount) || 0));
      state.cash = v;
      emit();
      return v;
    },
  };
  return api;
})();

function usePortfolio() {
  const [, force] = useReducer(x => x + 1, 0);
  useEffect(() => Portfolio.subscribe(force), []);
  return Portfolio;
}

Object.assign(window, { bs, normCdf, baseIV, buildExpiries, buildChain, Portfolio, usePortfolio, RISK_FREE, NAV_BASE });
