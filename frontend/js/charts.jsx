/* ============================================================
   ApexTrade — chart engine (canvas candles + gauges)
   ============================================================ */

// Heikin-Ashi transform
function heikin(c) {
  const out = []; let pо, pc;
  c.forEach((d, i) => {
    const close = (d.o + d.h + d.l + d.c) / 4;
    const open = i === 0 ? (d.o + d.c) / 2 : (pо + pc) / 2;
    out.push({ ...d, o: open, c: close, h: Math.max(d.h, open, close), l: Math.min(d.l, open, close) });
    pо = open; pc = close;
  });
  return out;
}

function rr(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function CandleChart({ candles, type = "candles", emas = [], overlays = [], bands = [], showVol = true, accent = "#2fe6e6", live, layers, geomRef, signals = [], utStop = null, harmonic = null }) {
  const wrap = useRef(null), cv = useRef(null);
  const [hover, setHover] = useState(null);
  const dataRef = useRef(candles);
  dataRef.current = type === "heikin" ? heikin(candles) : candles;

  const draw = () => {
    const canvas = cv.current, box = wrap.current;
    if (!canvas || !box) return;
    const dpr = window.devicePixelRatio || 1;
    const W = box.clientWidth, H = box.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    canvas.style.width = W + "px"; canvas.style.height = H + "px";
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    const data = dataRef.current;
    if (!data || !data.length) return;
    const padR = 56, padT = 8, padB = 18;
    const volH = showVol ? 46 : 0;
    const plotW = W - padR, plotH = H - padT - padB - volH;

    let min = Infinity, max = -Infinity;
    data.forEach(d => { min = Math.min(min, d.l); max = Math.max(max, d.h); });
    const pad = (max - min) * 0.08; min -= pad; max += pad;
    const yOf = v => padT + (1 - (v - min) / (max - min)) * plotH;
    const xOf = i => (i + 0.5) / data.length * plotW;
    if (geomRef) geomRef.current = { padR, padT, padB, volH, plotW, plotH, min, max, W, H, n: data.length };

    // grid
    ctx.strokeStyle = "rgba(140,165,200,0.07)"; ctx.lineWidth = 1;
    ctx.font = '10px "IBM Plex Mono", monospace'; ctx.fillStyle = "rgba(125,138,160,0.8)";
    ctx.textAlign = "left"; ctx.textBaseline = "middle";
    for (let g = 0; g <= 4; g++) {
      const y = padT + g / 4 * plotH;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(plotW, y); ctx.stroke();
      const val = max - g / 4 * (max - min);
      ctx.fillText(val.toFixed(2), plotW + 6, y);
    }
    // time labels
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    for (let g = 0; g <= 4; g++) {
      const i = Math.floor(g / 4 * (data.length - 1));
      const dt = new Date(data[i].t);
      const lbl = dt.getHours().toString().padStart(2, "0") + ":" + dt.getMinutes().toString().padStart(2, "0");
      ctx.fillText(lbl, Math.max(14, Math.min(plotW - 14, xOf(i))), padT + plotH + 4);
    }

    // ---- Agent intelligence layers: zones + price levels (behind price) ----
    if (layers) {
      (layers.zones || []).forEach(z => {
        const y0 = yOf(z.to), y1 = yOf(z.from);
        ctx.fillStyle = z.color + "14";
        ctx.fillRect(0, Math.min(y0, y1), plotW, Math.abs(y1 - y0));
        ctx.strokeStyle = z.color + "33"; ctx.setLineDash([4, 4]); ctx.lineWidth = 1;
        ctx.strokeRect(0, Math.min(y0, y1), plotW, Math.abs(y1 - y0)); ctx.setLineDash([]);
        if (z.label) { ctx.fillStyle = z.color; ctx.font = '9px "IBM Plex Mono", monospace'; ctx.textAlign = "left"; ctx.textBaseline = "top"; ctx.fillText(z.label, 6, Math.min(y0, y1) + 3); }
      });
      (layers.hlines || []).forEach(h => {
        const y = yOf(h.price);
        ctx.strokeStyle = h.color; ctx.lineWidth = 1; ctx.setLineDash(h.dash || [6, 4]);
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(plotW, y); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = h.color + "22"; ctx.fillRect(plotW, y - 7, padR, 14);
        ctx.fillStyle = h.color; ctx.font = '9px "IBM Plex Mono", monospace'; ctx.textAlign = "left"; ctx.textBaseline = "middle";
        ctx.fillText(h.label || h.price.toFixed(1), plotW + 4, y);
      });
    }

    // EMAs
    emas.forEach(e => {
      const series = ema(data, e.period);
      ctx.beginPath(); ctx.strokeStyle = e.color; ctx.lineWidth = 1.3;
      series.forEach((v, i) => { const x = xOf(i), y = yOf(v); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.stroke();
    });

    // Indicator bands (Bollinger / Keltner) — drawn behind overlay lines
    bands.forEach(b => {
      ctx.fillStyle = b.color + "10";
      ctx.beginPath();
      b.upper.forEach((v, i) => { const x = xOf(i), y = yOf(v); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      for (let i = b.lower.length - 1; i >= 0; i--) { const x = xOf(i), y = yOf(b.lower[i]); ctx.lineTo(x, y); }
      ctx.closePath(); ctx.fill();
      [b.upper, b.lower].forEach(arr => {
        ctx.beginPath(); ctx.strokeStyle = b.color + "99"; ctx.lineWidth = 1; ctx.setLineDash([4, 3]);
        arr.forEach((v, i) => { const x = xOf(i), y = yOf(v); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
        ctx.stroke(); ctx.setLineDash([]);
      });
      if (b.mid) { ctx.beginPath(); ctx.strokeStyle = b.color + "66"; ctx.lineWidth = 1;
        b.mid.forEach((v, i) => { const x = xOf(i), y = yOf(v); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.stroke(); }
    });

    // Indicator overlay lines (SMA/EMA/VWAP/Supertrend/etc)
    overlays.forEach(o => {
      ctx.beginPath(); ctx.strokeStyle = o.color; ctx.lineWidth = o.width || 1.4;
      if (o.dash) ctx.setLineDash(o.dash);
      let started = false;
      o.data.forEach((v, i) => { if (v == null || isNaN(v)) { started = false; return; } const x = xOf(i), y = yOf(v); started ? ctx.lineTo(x, y) : ctx.moveTo(x, y); started = true; });
      ctx.stroke(); ctx.setLineDash([]);
      if (o.label) { const li = o.data.length - 1; ctx.fillStyle = o.color; ctx.font = '9px "IBM Plex Mono", monospace'; ctx.textAlign = "right"; ctx.textBaseline = "bottom"; ctx.fillText(o.label, plotW - 4, yOf(o.data[li]) - 2); }
    });

    const cw = Math.max(1.5, plotW / data.length * 0.62);
    const up = "#2bd98e", dn = "#ff5a52";

    if (type === "line" || type === "area") {
      const grad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
      grad.addColorStop(0, accent + "44"); grad.addColorStop(1, accent + "02");
      ctx.beginPath();
      data.forEach((d, i) => { const x = xOf(i), y = yOf(d.c); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      if (type === "area") {
        ctx.save(); ctx.lineTo(xOf(data.length - 1), padT + plotH); ctx.lineTo(xOf(0), padT + plotH); ctx.closePath();
        ctx.fillStyle = grad; ctx.fill(); ctx.restore();
      }
      ctx.beginPath();
      data.forEach((d, i) => { const x = xOf(i), y = yOf(d.c); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.strokeStyle = accent; ctx.lineWidth = 1.6; ctx.stroke();
    } else {
      // candles
      data.forEach((d, i) => {
        const x = xOf(i), col = d.c >= d.o ? up : dn;
        ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(x, yOf(d.h)); ctx.lineTo(x, yOf(d.l)); ctx.stroke();
        const yo = yOf(d.o), yc = yOf(d.c);
        const top = Math.min(yo, yc), bh = Math.max(1, Math.abs(yc - yo));
        if (d.c >= d.o) { ctx.globalAlpha = 0.85; ctx.fillRect(x - cw / 2, top, cw, bh); ctx.globalAlpha = 1; }
        else ctx.fillRect(x - cw / 2, top, cw, bh);
      });
    }

    // ---- UT Bot trailing stop (optional faint amber step line) ----
    if (utStop) {
      ctx.beginPath(); ctx.strokeStyle = "rgba(245,176,35,0.55)"; ctx.lineWidth = 1.1;
      let started = false;
      utStop.forEach((v, i) => { if (v == null) { started = false; return; } const x = xOf(i), y = yOf(v); started ? ctx.lineTo(x, y) : ctx.moveTo(x, y); started = true; });
      ctx.stroke();
    }

    // ---- Harmonic pattern: XABCD structure + PRZ + entry / stop / targets ----
    if (harmonic) {
      const h = harmonic, P = h.points;
      const col = h.bull ? "#2bd98e" : "#ff5a52";
      const rgb = h.bull ? "43,217,142" : "255,90,82";
      const px = pt => xOf(pt.i), py = pt => yOf(pt.price);
      const seq = [P.X, P.A, P.B, P.C, P.D];
      // filled body
      ctx.beginPath(); seq.forEach((pt, i) => i ? ctx.lineTo(px(pt), py(pt)) : ctx.moveTo(px(pt), py(pt)));
      ctx.closePath(); ctx.fillStyle = `rgba(${rgb},0.08)`; ctx.fill();
      // crossing guide lines
      ctx.setLineDash([3, 3]); ctx.strokeStyle = `rgba(${rgb},0.45)`; ctx.lineWidth = 1;
      [[P.X, P.B], [P.B, P.D], [P.A, P.C], [P.A, P.D]].forEach(([p, q]) => { ctx.beginPath(); ctx.moveTo(px(p), py(p)); ctx.lineTo(px(q), py(q)); ctx.stroke(); });
      ctx.setLineDash([]);
      // primary connectors
      ctx.beginPath(); ctx.strokeStyle = col; ctx.lineWidth = 1.5;
      seq.forEach((pt, i) => i ? ctx.lineTo(px(pt), py(pt)) : ctx.moveTo(px(pt), py(pt)));
      ctx.stroke();
      // PRZ zone (D → right edge)
      const xD = px(P.D);
      const yHi = yOf(h.prz.hi), yLo = yOf(h.prz.lo);
      ctx.fillStyle = `rgba(${rgb},0.16)`;
      ctx.fillRect(xD, Math.min(yHi, yLo), plotW - xD, Math.abs(yLo - yHi));
      ctx.strokeStyle = `rgba(${rgb},0.45)`; ctx.lineWidth = 1;
      ctx.strokeRect(xD, Math.min(yHi, yLo), plotW - xD, Math.abs(yLo - yHi));
      // target zone (entry → T1) — favorable green
      const yE = yOf(h.entry), yT1 = yOf(h.t1);
      ctx.fillStyle = "rgba(43,217,142,0.07)";
      ctx.fillRect(xD, Math.min(yE, yT1), plotW - xD, Math.abs(yT1 - yE));
      // level lines
      const dec = h.entry < 10 ? 4 : 2;
      const lvl = (price, label, c) => {
        const y = yOf(price);
        ctx.strokeStyle = c; ctx.lineWidth = 1; ctx.setLineDash([5, 3]);
        ctx.beginPath(); ctx.moveTo(xD, y); ctx.lineTo(plotW, y); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = c; ctx.font = '9px "IBM Plex Mono", monospace'; ctx.textAlign = "right"; ctx.textBaseline = "bottom";
        ctx.fillText(label + " " + price.toFixed(dec), plotW - 4, y - 2);
      };
      lvl(h.stop, "Stop", "#ff5a52");
      lvl(h.t1, "T1", "#2bd98e");
      // point labels
      ctx.font = '700 10px "IBM Plex Mono", monospace'; ctx.textBaseline = "middle"; ctx.textAlign = "center";
      [["X", P.X], ["A", P.A], ["B", P.B], ["C", P.C], ["D", P.D]].forEach(([lab, pt]) => {
        ctx.fillStyle = col; ctx.fillText(lab, px(pt), py(pt) + (pt.type === "H" ? -12 : 12));
      });
      // completion-score badge near D
      const by = py(P.D) + (P.D.type === "H" ? -24 : 24);
      ctx.fillStyle = col; rr(ctx, xD - 24, by - 8, 48, 16, 4); ctx.fill();
      ctx.fillStyle = "#03110f"; ctx.font = '700 9px "IBM Plex Mono", monospace'; ctx.textBaseline = "middle";
      ctx.fillText(h.score.toFixed(1) + " ✓", xD, by);
    }

    // ---- UT Bot Buy / Sell signal labels ----
    if (signals && signals.length) {
      ctx.font = '700 9px "IBM Plex Mono", monospace';
      signals.forEach(s => {
        const x = xOf(s.i), buy = s.type === "buy", c = buy ? "#2bd98e" : "#ff5a52";
        const yB = buy ? yOf(s.price) + 13 : yOf(s.price) - 13;
        const label = buy ? "Buy" : "Sell";
        const w = ctx.measureText(label).width + 9;
        ctx.fillStyle = c; rr(ctx, x - w / 2, yB - 7, w, 14, 3); ctx.fill();
        ctx.beginPath();
        if (buy) { ctx.moveTo(x, yB - 7); ctx.lineTo(x - 3.5, yB - 11); ctx.lineTo(x + 3.5, yB - 11); }
        else { ctx.moveTo(x, yB + 7); ctx.lineTo(x - 3.5, yB + 11); ctx.lineTo(x + 3.5, yB + 11); }
        ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#03110f"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(label, x, yB);
      });
    }

    // volume
    if (showVol) {
      const vmax = Math.max(...data.map(d => d.v));
      const vy0 = padT + plotH + padB + volH;
      data.forEach((d, i) => {
        const x = xOf(i), vh = d.v / vmax * volH;
        ctx.fillStyle = (d.c >= d.o ? up : dn) + "33";
        ctx.fillRect(x - cw / 2, vy0 - vh, cw, vh);
      });
    }

    // ---- Agent intelligence layers: event markers (on top) ----
    if (layers && layers.markers) {
      layers.markers.forEach(m => {
        const x = xOf(m.i);
        ctx.strokeStyle = m.color + "66"; ctx.setLineDash([2, 3]); ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + plotH); ctx.stroke(); ctx.setLineDash([]);
        const my = padT + 9;
        ctx.fillStyle = m.color;
        ctx.beginPath(); ctx.moveTo(x, my + 6); ctx.lineTo(x - 5, my - 2); ctx.lineTo(x + 5, my - 2); ctx.closePath(); ctx.fill();
        ctx.font = '700 8px "IBM Plex Mono", monospace'; ctx.fillStyle = "#03110f"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(m.tag, x, my - 8.5 + 0.5);
        ctx.fillStyle = m.color; ctx.fillRect(x - 7, my - 14, 14, 9);
        ctx.fillStyle = "#03110f"; ctx.fillText(m.tag, x, my - 9.5);
      });
    }

    // last price line
    const last = data[data.length - 1];
    const ly = yOf(last.c); const lcol = last.c >= last.o ? up : dn;
    ctx.setLineDash([3, 3]); ctx.strokeStyle = lcol + "99"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(0, ly); ctx.lineTo(plotW, ly); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = lcol; ctx.fillRect(plotW, ly - 8, padR, 16);
    ctx.fillStyle = "#03110f"; ctx.font = '600 10px "IBM Plex Mono", monospace';
    ctx.textAlign = "left"; ctx.textBaseline = "middle"; ctx.fillText(last.c.toFixed(2), plotW + 5, ly);

    // crosshair
    if (hover != null) {
      const i = Math.max(0, Math.min(data.length - 1, hover));
      const x = xOf(i); const d = data[i];
      ctx.strokeStyle = "rgba(160,185,220,0.35)"; ctx.setLineDash([2, 3]); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, padT + plotH); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = accent; ctx.beginPath(); ctx.arc(x, yOf(d.c), 2.5, 0, 7); ctx.fill();
    }
  };

  useLayoutEffect(() => {
    draw();
    const ro = new ResizeObserver(draw); if (wrap.current) ro.observe(wrap.current);
    return () => ro.disconnect();
  });

  const onMove = e => {
    const box = wrap.current; if (!box) return;
    const r = box.getBoundingClientRect();
    const data = dataRef.current; const plotW = r.width - 56;
    const i = Math.round((e.clientX - r.left) / plotW * data.length - 0.5);
    setHover(i);
  };

  const data = dataRef.current;
  const hd = hover != null && data ? data[Math.max(0, Math.min(data.length - 1, hover))] : null;

  return (
    <div ref={wrap} style={{ position: "relative", width: "100%", height: "100%", cursor: "crosshair" }}
      onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
      <canvas ref={cv} style={{ display: "block" }} />
      {hd && (
        <div className="mono" style={{ position: "absolute", top: 6, left: 8, fontSize: 10, color: "var(--tx-1)",
          background: "rgba(6,9,14,0.85)", border: "1px solid var(--line)", borderRadius: 6, padding: "4px 8px",
          display: "flex", gap: 10, pointerEvents: "none" }}>
          <span>O<b style={{ color: "var(--tx-0)", marginLeft: 3 }}>{hd.o.toFixed(2)}</b></span>
          <span>H<b style={{ color: "var(--up)", marginLeft: 3 }}>{hd.h.toFixed(2)}</b></span>
          <span>L<b style={{ color: "var(--down)", marginLeft: 3 }}>{hd.l.toFixed(2)}</b></span>
          <span>C<b style={{ color: "var(--tx-0)", marginLeft: 3 }}>{hd.c.toFixed(2)}</b></span>
        </div>
      )}
    </div>
  );
}

// ---- Radial confidence gauge ----
function RadialGauge({ value, size = 96, label, color = "var(--cyan)", thick = 7 }) {
  const known = typeof value === "number" && !isNaN(value);
  const r = (size - thick) / 2 - 2, c = 2 * Math.PI * r, cx = size / 2;
  const gcolor = known ? color : "var(--tx-3)";
  const off = known ? c * (1 - value / 100) : c;
  return (
    <div style={{ position: "relative", width: size, height: size }}>
      <svg width={size} height={size} style={{ transform: "rotate(-90deg)" }}>
        <circle cx={cx} cy={cx} r={r} fill="none" stroke="rgba(140,165,200,0.12)" strokeWidth={thick} />
        <circle cx={cx} cy={cx} r={r} fill="none" stroke={gcolor} strokeWidth={thick} strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={off}
          style={{ transition: "stroke-dashoffset 0.7s cubic-bezier(.4,0,.2,1)", filter: known ? `drop-shadow(0 0 5px ${color})` : "none" }} />
      </svg>
      <div style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", textAlign: "center" }}>
        <div>
          <div className="mono" style={{ fontSize: known ? size * 0.24 : size * 0.19, fontWeight: 500, lineHeight: 1, color: known ? "var(--tx-0)" : "var(--tx-3)" }}>
            {known ? <>{Math.round(value)}<span style={{ fontSize: size * 0.12, color: "var(--tx-2)" }}>%</span></> : "—"}
          </div>
          {label && <div className="mono" style={{ fontSize: 8.5, letterSpacing: "0.14em", color: "var(--tx-2)", textTransform: "uppercase", marginTop: 3 }}>{label}</div>}
        </div>
      </div>
    </div>
  );
}

// ---- Sentiment semicircle gauge ----
function SentimentGauge({ value }) { // 0..100 bearish->bullish
  const size = 220, cx = size / 2, cy = size / 2 + 10, r = 86;
  const ang = Math.PI * (1 - value / 100);
  const nx = cx + Math.cos(ang) * r, ny = cy - Math.sin(ang) * r;
  const arc = (a0, a1, col) => {
    const x0 = cx + Math.cos(a0) * r, y0 = cy - Math.sin(a0) * r;
    const x1 = cx + Math.cos(a1) * r, y1 = cy - Math.sin(a1) * r;
    return <path d={`M${x0} ${y0} A ${r} ${r} 0 0 1 ${x1} ${y1}`} fill="none" stroke={col} strokeWidth="11" strokeLinecap="round" />;
  };
  const state = value > 62 ? ["BULLISH", "var(--up)"] : value < 38 ? ["BEARISH", "var(--down)"] : ["NEUTRAL", "var(--warn)"];
  return (
    <div style={{ position: "relative", width: size, height: cy + 8 }}>
      <svg width={size} height={cy + 14}>
        {arc(Math.PI, Math.PI * 0.62, "var(--down)")}
        {arc(Math.PI * 0.6, Math.PI * 0.42, "var(--warn)")}
        {arc(Math.PI * 0.4, 0, "var(--up)")}
        <line x1={cx} y1={cy} x2={nx} y2={ny} stroke={state[1]} strokeWidth="2.5" strokeLinecap="round"
          style={{ transition: "all 0.8s cubic-bezier(.4,0,.2,1)", filter: `drop-shadow(0 0 6px ${state[1]})` }} />
        <circle cx={cx} cy={cy} r="6" fill="var(--bg-3)" stroke={state[1]} strokeWidth="2" />
      </svg>
      <div style={{ position: "absolute", bottom: 2, left: 0, right: 0, textAlign: "center" }}>
        <div className="mono" style={{ fontSize: 26, fontWeight: 500, color: state[1] }}>{Math.round(value)}</div>
        <div className="mono" style={{ fontSize: 10, letterSpacing: "0.2em", color: state[1] }}>{state[0]}</div>
      </div>
    </div>
  );
}

Object.assign(window, { CandleChart, RadialGauge, SentimentGauge, heikin });
