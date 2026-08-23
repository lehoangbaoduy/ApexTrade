/* ============================================================
   ApexTrade — Quant engine
   UT Bot Alerts · ZigZag · Harmonic Pattern detection · Symbol universe
   (depends on data.jsx: atr, ema, hashBase, genCandles, rng)
   ============================================================ */

/* ---------------------------------------------------------
   UT BOT ALERTS  (ATR trailing-stop signal system)
   key  = sensitivity multiplier  · atrPeriod = ATR length
   returns { stop:[…], pos:[…], signals:[{i,type,price}] }
   --------------------------------------------------------- */
function utBot(candles, key = 1, atrPeriod = 10) {
  const a = atr(candles, atrPeriod);
  const stop = [], posArr = [], signals = [];
  let prevStop = candles[0].c, prevPos = 0;
  for (let i = 0; i < candles.length; i++) {
    const src = candles[i].c;
    const prevSrc = i ? candles[i - 1].c : src;
    const nLoss = key * a[i];
    let s;
    if (src > prevStop && prevSrc > prevStop) s = Math.max(prevStop, src - nLoss);
    else if (src < prevStop && prevSrc < prevStop) s = Math.min(prevStop, src + nLoss);
    else if (src > prevStop) s = src - nLoss;
    else s = src + nLoss;

    let pos = prevPos;
    if (prevSrc < prevStop && src > s) pos = 1;
    else if (prevSrc > prevStop && src < s) pos = -1;

    if (pos === 1 && prevPos !== 1) signals.push({ i, type: "buy", price: candles[i].l });
    else if (pos === -1 && prevPos !== -1) signals.push({ i, type: "sell", price: candles[i].h });

    stop.push(s); posArr.push(pos);
    prevStop = s; prevPos = pos;
  }
  return { stop, pos: posArr, signals };
}

/* ---------------------------------------------------------
   ZIGZAG pivots — alternating swing highs / lows
   --------------------------------------------------------- */
function zigzag(candles, depth = 4) {
  const n = candles.length, raw = [];
  for (let i = depth; i < n - depth; i++) {
    let isH = true, isL = true;
    for (let j = i - depth; j <= i + depth; j++) {
      if (j === i) continue;
      if (candles[j].h >= candles[i].h) isH = false;
      if (candles[j].l <= candles[i].l) isL = false;
    }
    if (isH) raw.push({ i, price: candles[i].h, type: "H" });
    else if (isL) raw.push({ i, price: candles[i].l, type: "L" });
  }
  const out = [];
  for (const p of raw) {
    const last = out[out.length - 1];
    if (!last) { out.push(p); continue; }
    if (last.type === p.type) {
      if ((p.type === "H" && p.price > last.price) || (p.type === "L" && p.price < last.price)) out[out.length - 1] = p;
    } else out.push(p);
  }
  return out;
}

/* ---------------------------------------------------------
   HARMONIC PATTERNS — XABCD detection + PRZ / entry / targets
   --------------------------------------------------------- */
const HARMONIC_TEMPLATES = [
  { name: "Gartley",   key: "gartley",   b: 0.618, d: 0.786, glyph: "⬡" },
  { name: "Bat",       key: "bat",       b: 0.450, d: 0.886, glyph: "⬠" },
  { name: "Butterfly", key: "butterfly", b: 0.786, d: 1.272, glyph: "✦" },
  { name: "Crab",      key: "crab",      b: 0.450, d: 1.618, glyph: "✺" },
  { name: "Shark",     key: "shark",     b: 0.500, d: 1.130, glyph: "◆" },
  { name: "Cypher",    key: "cypher",    b: 0.450, d: 0.786, glyph: "⬢" },
];

function detectHarmonic(candles) {
  const piv = zigzag(candles, 4);
  if (piv.length < 5) return null;
  const pts = piv.slice(-5);
  const [X, A, B, C, D] = pts;
  const XA = Math.abs(A.price - X.price);
  if (XA < 1e-6) return null;
  const AB = Math.abs(B.price - A.price), BC = Math.abs(C.price - B.price);
  const CD = Math.abs(D.price - C.price), AD = Math.abs(D.price - A.price);
  const abr = AB / XA, adr = AD / XA, bcr = AB ? BC / AB : 0, cdr = BC ? CD / BC : 0;

  let best = null;
  HARMONIC_TEMPLATES.forEach(t => {
    const err = Math.abs(abr - t.b) * 1.0 + Math.abs(adr - t.d) * 1.4;
    if (!best || err < best.err) best = { ...t, err };
  });
  const score = Math.max(58, Math.min(99, Math.round(100 - best.err * 70)));
  const bull = D.type === "L"; // completion at a swing low → bullish reversal
  const przHalf = XA * 0.05;
  const prz = { lo: D.price - przHalf, hi: D.price + przHalf };
  const entry = D.price;
  const stop = bull ? X.price - XA * 0.02 : X.price + XA * 0.02;
  const t1 = bull ? D.price + AD * 0.382 : D.price - AD * 0.382;
  const t2 = bull ? D.price + AD * 0.618 : D.price - AD * 0.618;
  return {
    name: best.name, key: best.key, glyph: best.glyph, bull, score,
    points: { X, A, B, C, D },
    ratios: { ab: abr, bc: bcr, cd: cdr, ad: adr },
    prz, entry, stop, t1, t2,
  };
}

// deterministic per-symbol historical performance table (like TV's stats box)
function harmonicStats(sym) {
  const r = rng(hashBase(sym) * 7 + 13);
  let totP = 0, totT = 0, w1 = 0, w2 = 0, ret = 0;
  const rows = HARMONIC_TEMPLATES.map(t => {
    const patterns = 1 + Math.floor(r() * 46);
    const trades = Math.max(1, patterns - Math.floor(r() * 2));
    const t1s = Math.round((30 + r() * 45) * 10) / 10;
    const t2s = Math.round((18 + r() * 30) * 10) / 10;
    const avg = Math.round((r() * 1.2 - 0.1) * 100) / 100;
    totP += patterns; totT += trades; w1 += t1s * trades; w2 += t2s * trades; ret += avg * trades;
    return { ...t, patterns, trades, t1s, t2s, avg };
  });
  return {
    rows,
    total: { patterns: totP, trades: totT, t1s: Math.round(w1 / totT * 10) / 10, t2s: Math.round(w2 / totT * 10) / 10, avg: Math.round(ret / totT * 100) / 100 },
  };
}

/* ---------------------------------------------------------
   REAL SYMBOL UNIVERSE — searchable stocks · ETFs · crypto
   class: eq | etf | crypto   ·  px = reference last price
   --------------------------------------------------------- */
const UNIVERSE = [
  // Mega-cap tech / equities
  { sym: "NVDA",  name: "NVIDIA Corp.",            class: "eq",  sector: "Semiconductors",  px: 184.42 },
  { sym: "AAPL",  name: "Apple Inc.",              class: "eq",  sector: "Hardware",        px: 227.34 },
  { sym: "MSFT",  name: "Microsoft Corp.",         class: "eq",  sector: "Software",        px: 438.90 },
  { sym: "TSLA",  name: "Tesla Inc.",              class: "eq",  sector: "Auto / EV",       px: 251.07 },
  { sym: "AMD",   name: "Advanced Micro Devices",  class: "eq",  sector: "Semiconductors",  px: 168.55 },
  { sym: "META",  name: "Meta Platforms",          class: "eq",  sector: "Internet",        px: 591.20 },
  { sym: "AMZN",  name: "Amazon.com Inc.",         class: "eq",  sector: "E-commerce",      px: 201.66 },
  { sym: "GOOGL", name: "Alphabet Inc. Cl A",      class: "eq",  sector: "Internet",        px: 176.12 },
  { sym: "AVGO",  name: "Broadcom Inc.",           class: "eq",  sector: "Semiconductors",  px: 178.33 },
  { sym: "NFLX",  name: "Netflix Inc.",            class: "eq",  sector: "Media",           px: 712.40 },
  { sym: "COIN",  name: "Coinbase Global",         class: "eq",  sector: "Crypto / Fintech",px: 312.78 },
  { sym: "MSTR",  name: "MicroStrategy",           class: "eq",  sector: "Crypto / Software",px: 1742.5 },
  { sym: "PLTR",  name: "Palantir Technologies",   class: "eq",  sector: "Software / AI",   px: 78.41 },
  { sym: "ORCL",  name: "Oracle Corp.",            class: "eq",  sector: "Software",        px: 142.90 },
  { sym: "CRM",   name: "Salesforce Inc.",         class: "eq",  sector: "Software",        px: 318.20 },
  { sym: "JPM",   name: "JPMorgan Chase",          class: "eq",  sector: "Banks",           px: 248.55 },
  { sym: "GS",    name: "Goldman Sachs",           class: "eq",  sector: "Banks",           px: 612.30 },
  { sym: "XOM",   name: "Exxon Mobil",             class: "eq",  sector: "Energy",          px: 118.74 },
  { sym: "UNH",   name: "UnitedHealth Group",      class: "eq",  sector: "Healthcare",      px: 528.10 },
  { sym: "LLY",   name: "Eli Lilly & Co.",         class: "eq",  sector: "Pharma",          px: 792.60 },
  // ETFs / index
  { sym: "SPY",   name: "SPDR S&P 500 ETF",        class: "etf", sector: "US Large Cap",    px: 548.21 },
  { sym: "QQQ",   name: "Invesco QQQ Trust",       class: "etf", sector: "Nasdaq 100",      px: 471.88 },
  { sym: "IWM",   name: "iShares Russell 2000",    class: "etf", sector: "US Small Cap",    px: 224.13 },
  { sym: "DIA",   name: "SPDR Dow Jones ETF",      class: "etf", sector: "US Large Cap",    px: 432.07 },
  { sym: "GLD",   name: "SPDR Gold Shares",        class: "etf", sector: "Commodities",     px: 241.55 },
  { sym: "TLT",   name: "iShares 20+ Yr Treasury", class: "etf", sector: "Bonds",           px: 92.34 },
  { sym: "SMH",   name: "VanEck Semiconductor",    class: "etf", sector: "Semiconductors",  px: 268.90 },
  { sym: "ARKK",  name: "ARK Innovation ETF",      class: "etf", sector: "Growth / Tech",   px: 58.22 },
  // Crypto (vs USD)
  { sym: "BTCUSD",  name: "Bitcoin",      class: "crypto", sector: "Layer 1",       px: 96420.0 },
  { sym: "ETHUSD",  name: "Ethereum",     class: "crypto", sector: "Smart Contract",px: 3642.5 },
  { sym: "SOLUSD",  name: "Solana",       class: "crypto", sector: "Layer 1",       px: 214.80 },
  { sym: "AVAXUSD", name: "Avalanche",    class: "crypto", sector: "Layer 1",       px: 8.21 },
  { sym: "BNBUSD",  name: "BNB",          class: "crypto", sector: "Exchange",      px: 712.40 },
  { sym: "XRPUSD",  name: "XRP",          class: "crypto", sector: "Payments",      px: 2.34 },
  { sym: "ADAUSD",  name: "Cardano",      class: "crypto", sector: "Layer 1",       px: 1.08 },
  { sym: "DOGEUSD", name: "Dogecoin",     class: "crypto", sector: "Meme",          px: 0.382 },
  { sym: "LINKUSD", name: "Chainlink",    class: "crypto", sector: "Oracle",        px: 24.60 },
  { sym: "MATICUSD",name: "Polygon",      class: "crypto", sector: "Scaling",       px: 0.612 },
  { sym: "DOTUSD",  name: "Polkadot",     class: "crypto", sector: "Interop",       px: 8.92 },
  { sym: "LTCUSD",  name: "Litecoin",     class: "crypto", sector: "Payments",      px: 118.40 },
];
const UNIV_MAP = Object.fromEntries(UNIVERSE.map(s => [s.sym, s]));
const symMeta = sym => UNIV_MAP[sym] || { sym, name: sym, class: "eq", sector: "—", px: hashBase(sym) };
const CLASS_META = {
  eq:     { label: "Stock",  short: "EQ",  color: "#5aa0ff" },
  etf:    { label: "ETF",    short: "ETF", color: "#33d98e" },
  crypto: { label: "Crypto", short: "CX",  color: "#f0a830" },
};

function searchUniverse(q) {
  q = (q || "").trim().toLowerCase();
  if (!q) return UNIVERSE;
  return UNIVERSE.filter(s => s.sym.toLowerCase().includes(q) || s.name.toLowerCase().includes(q) || s.sector.toLowerCase().includes(q));
}

Object.assign(window, {
  utBot, zigzag, detectHarmonic, harmonicStats, HARMONIC_TEMPLATES,
  UNIVERSE, UNIV_MAP, symMeta, CLASS_META, searchUniverse,
});
