/* ============================================================
   ApexTrade — Options Desk
   Live option chain · order ticket · positions blotter · account
   ============================================================ */

const money = (n, d = 2) => (n < 0 ? "−$" : "$") + Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const optPx = v => v == null ? "—" : v.toFixed(2);

// ---- compact symbol picker (search universe + custom) ----
function SymbolPicker({ sym, setSym, placeholder }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const empty = !sym;
  const meta = symMeta(sym || ""), cm = CLASS_META[meta.class];
  const results = searchUniverse(q).slice(0, 10);
  return (
    <div style={{ position: "relative" }}>
      <button className="btn ghost" onClick={() => { setOpen(o => !o); setQ(""); }} style={{ gap: 8, minWidth: 180, justifyContent: "flex-start" }}>
        <i style={{ width: 7, height: 7, borderRadius: 7, background: empty ? "var(--tx-3)" : cm.color }} />
        {empty
          ? <span className="faint" style={{ fontSize: 12 }}>{placeholder || "Select symbol"}</span>
          : <>
              <span className="mono" style={{ fontWeight: 600, color: "var(--tx-0)", fontSize: 14 }}>{sym}</span>
              <span className="faint" style={{ fontSize: 10.5, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{meta.name}</span>
            </>}
        <Icon name="chevdown" size={13} style={{ marginLeft: "auto" }} />
      </button>
      {open && (
        <>
          <div style={{ position: "fixed", inset: 0, zIndex: 30 }} onClick={() => setOpen(false)} />
          <div className="panel solid" style={{ position: "absolute", top: "100%", left: 0, zIndex: 31, marginTop: 4, width: 300, maxHeight: 340, overflowY: "auto", boxShadow: "var(--sh-2)" }}>
            <label className="tb-search" style={{ maxWidth: "none", margin: 8 }}>
              <Icon name="search" size={13} />
              <input autoFocus value={q} onChange={e => setQ(e.target.value)} placeholder="Search stocks & crypto…" style={{ fontSize: 12 }}
                onKeyDown={e => { if (e.key === "Enter" && q.trim()) { setSym(q.trim().toUpperCase()); setOpen(false); } }} />
            </label>
            {results.map(s => {
              const c = CLASS_META[s.class];
              return (
                <div key={s.sym} className="row between wl-row" onClick={() => { setSym(s.sym); setOpen(false); }} style={{ padding: "7px 11px", cursor: "pointer", borderTop: "1px solid var(--line)" }}>
                  <span className="row gap8"><i style={{ width: 6, height: 6, borderRadius: 6, background: c.color }} /><span className="mono" style={{ fontSize: 12, fontWeight: 600, color: "var(--tx-0)" }}>{s.sym}</span><span className="faint" style={{ fontSize: 10 }}>{s.name}</span></span>
                  <span className="mono faint" style={{ fontSize: 10.5 }}>{optPx(s.px)}</span>
                </div>
              );
            })}
            {!results.length && q && <div className="muted" style={{ padding: 12, fontSize: 11, textAlign: "center" }}>Press Enter to load “{q.toUpperCase()}”.</div>}
          </div>
        </>
      )}
    </div>
  );
}

function OptionsDesk({ toast, focus, goWorkspace, focusSymbol, setFocusSymbol, pipeline, runPipeline }) {
  const pf = usePortfolio();
  const [sym, setSym] = useState(() => focus?.sym || "NVDA");
  const [expIdx, setExpIdx] = useState(1);
  const [ticket, setTicket] = useState(null); // {type, strike, side, price, ...}
  const [qty, setQty] = useState(1);
  const [otype, setOtype] = useState("Limit");
  const [limit, setLimit] = useState(0);
  const [tab, setTab] = useState("positions"); // positions | activity
  const [editingCash, setEditingCash] = useState(false);
  const [cashInput, setCashInput] = useState("");
  const ladderRef = useRef(null);

  useEffect(() => { if (focus?.sym) setSym(focus.sym); }, [focus]);

  const expiries = useMemo(() => buildExpiries(sym), [sym]);
  const exp = expiries[Math.min(expIdx, expiries.length - 1)];
  const spot = pf.spot(sym);
  const chain = useMemo(() => buildChain(sym, spot, exp), [sym, exp, Math.round(spot * 20)]);
  const meta = symMeta(sym);

  // center ladder on ATM once per symbol/expiry
  useEffect(() => {
    const el = ladderRef.current; if (!el) return;
    const atmRow = el.querySelector("[data-atm='1']");
    if (atmRow) el.scrollTop = atmRow.offsetTop - el.clientHeight / 2 + 16;
  }, [sym, expIdx]);

  const pickLeg = (type, side, row) => {
    const leg = row[type];
    const q = side === "buy" ? leg.ask : leg.bid;
    setTicket({ type, side, strike: row.K, iv: row.iv, greeks: leg, price: q });
    setLimit(Math.round(q * 100) / 100);
    setQty(q2 => q2 || 1);
  };
  const flipSide = () => setTicket(t => t ? { ...t, side: t.side === "buy" ? "sell" : "buy" } : t);

  const fillPrice = otype === "Market"
    ? (ticket ? (ticket.side === "buy" ? ticket.greeks.ask : ticket.greeks.bid) : 0)
    : limit;
  const contracts = Math.max(1, Math.floor(qty));
  const notional = fillPrice * contracts * 100;
  const isBuy = ticket?.side === "buy";
  const maxRisk = ticket ? (isBuy ? notional : (ticket.type === "put" ? (ticket.strike - fillPrice) * contracts * 100 : Infinity)) : 0;
  const breakeven = ticket ? (ticket.type === "call" ? ticket.strike + fillPrice : ticket.strike - fillPrice) : 0;

  const place = () => {
    if (!ticket) return;
    pf.place({ sym, type: ticket.type, side: ticket.side, strike: ticket.strike, qty: contracts, price: Math.round(fillPrice * 100) / 100, days: exp.days, T: exp.T, iv: ticket.iv, expLabel: exp.label });
    toast && toast(`${ticket.side === "buy" ? "Bought" : "Sold"} ${contracts} ${sym} ${exp.label} ${ticket.strike}${ticket.type === "call" ? "C" : "P"} @ ${fillPrice.toFixed(2)}`);
  };

  const st = pf.get();
  const netLiq = pf.netLiq(), openPnL = pf.openPnL();
  const greeks = st.positions.reduce((g, p) => ({ d: g.d + (p.delta || 0) * p.qty * 100, t: g.t + (p.theta || 0) * p.qty * 100, v: g.v + (p.vega || 0) * p.qty * 100 }), { d: 0, t: 0, v: 0 });
  const dayChg = (spot - meta.px) / meta.px * 100;

  return (
    <div className="page enter" style={{ height: "100%", display: "flex", flexDirection: "column", gap: 12, boxSizing: "border-box" }}>
      <div className="row between" style={{ flexWrap: "wrap", gap: 10 }}>
        <div><div className="crumb">Operations / Derivatives Trading</div><h1 style={{ fontSize: 18 }}>Options Desk</h1></div>
        <div className="row gap8">
          <SymbolPicker sym={sym} setSym={setSym} />
          <div className="panel solid row gap10" style={{ padding: "6px 12px", alignItems: "center" }}>
            <span className="mono" style={{ fontSize: 16, color: "var(--tx-0)" }}>{optPx(spot)}</span>
            <span className={"mono " + (dayChg >= 0 ? "up-c" : "down-c")} style={{ fontSize: 12 }}>{fmtPct(dayChg)}</span>
            <span className="tag" style={{ fontSize: 8.5 }}>IV {(baseIV(sym) * 100).toFixed(0)}%</span>
          </div>
          <button className="btn ghost sm" onClick={() => goWorkspace && goWorkspace(sym)} title="Open chart"><Icon name="market" size={13} />Chart</button>
          <button className={"btn sm " + (focusSymbol === sym ? "primary" : "ghost")} title="Point the whole system at this symbol" onClick={() => { setFocusSymbol && setFocusSymbol(sym); toast && toast(`System focus set to ${sym}`); }}><Icon name="scope" size={12} />{focusSymbol === sym ? "Focused" : "Focus"}</button>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Derivatives" note="Chain browses freely; the CIO scores the focused symbol" />

      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "minmax(0,1fr) 360px", gap: 12, minHeight: 0 }}>
        {/* CHAIN */}
        <Panel className="solid" noBody style={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
          <div className="panel-h">
            <Icon name="grid2" size={15} className="cyan-c" /><span className="ttl">Option Chain</span>
            <div className="right row gap6" style={{ flexWrap: "wrap" }}>
              {expiries.map((e, i) => (
                <button key={e.days} className={"seg-pill" + (i === expIdx ? " on" : "")} onClick={() => setExpIdx(i)}
                  style={{ fontFamily: "var(--mono)", fontSize: 10, padding: "3px 8px", borderRadius: 6, cursor: "pointer", border: "1px solid " + (i === expIdx ? "var(--line-cyan)" : "var(--line)"), background: i === expIdx ? "var(--cyan-soft)" : "transparent", color: i === expIdx ? "var(--cyan-2)" : "var(--tx-2)" }}>
                  {e.label}<span style={{ opacity: 0.6, marginLeft: 4 }}>{e.days}d</span>
                </button>
              ))}
            </div>
          </div>
          <div className="row" style={{ padding: "5px 0", borderBottom: "1px solid var(--line)", background: "var(--bg-2)" }}>
            <div className="flx center mono" style={{ fontSize: 9.5, color: "var(--up)", letterSpacing: "0.14em" }}>CALLS</div>
            <div style={{ width: 78 }} />
            <div className="flx center mono" style={{ fontSize: 9.5, color: "var(--down)", letterSpacing: "0.14em" }}>PUTS</div>
          </div>
          <div className="chain-head mono">
            <span>Δ</span><span>IV</span><span>OI</span><span className="r">Bid</span><span className="r">Ask</span>
            <span className="k">Strike</span>
            <span>Bid</span><span>Ask</span><span>OI</span><span>IV</span><span className="r">Δ</span>
          </div>
          <div ref={ladderRef} style={{ flex: 1, overflowY: "auto", minHeight: 0 }}>
            {chain.map(row => {
              const atm = Math.abs(row.K - spot) < (chain[1].K - chain[0].K) / 2;
              const callItm = row.K < spot, putItm = row.K > spot;
              const sel = ticket && ticket.strike === row.K;
              return (
                <div key={row.K} data-atm={atm ? 1 : 0} className="chain-row mono" style={{ background: atm ? "rgba(47,230,230,0.06)" : "transparent" }}>
                  <span style={{ color: "var(--tx-2)" }}>{row.call.delta.toFixed(2)}</span>
                  <span style={{ color: "var(--tx-3)" }}>{(row.iv * 100).toFixed(0)}</span>
                  <span style={{ color: "var(--tx-3)" }}>{(row.call.oi / 1000).toFixed(1)}k</span>
                  <button className="cq bid" onClick={() => pickLeg("call", "sell", row)} title="Sell call">{optPx(row.call.bid)}</button>
                  <button className={"cq ask" + (sel && ticket.type === "call" ? " sel" : "")} onClick={() => pickLeg("call", "buy", row)} title="Buy call" style={{ background: callItm ? "rgba(43,217,142,0.05)" : "transparent" }}>{optPx(row.call.ask)}</button>
                  <span className="k" style={{ color: atm ? "var(--cyan-2)" : "var(--tx-0)", fontWeight: atm ? 700 : 500 }}>{row.K}</span>
                  <button className="cq bid" onClick={() => pickLeg("put", "sell", row)} title="Sell put">{optPx(row.put.bid)}</button>
                  <button className={"cq ask" + (sel && ticket.type === "put" ? " sel" : "")} onClick={() => pickLeg("put", "buy", row)} title="Buy put" style={{ background: putItm ? "rgba(255,90,82,0.05)" : "transparent" }}>{optPx(row.put.ask)}</button>
                  <span style={{ color: "var(--tx-3)" }}>{(row.put.oi / 1000).toFixed(1)}k</span>
                  <span style={{ color: "var(--tx-3)" }}>{(row.iv * 100).toFixed(0)}</span>
                  <span className="r" style={{ color: "var(--tx-2)" }}>{row.put.delta.toFixed(2)}</span>
                </div>
              );
            })}
          </div>
          <div className="row between mono" style={{ padding: "6px 12px", borderTop: "1px solid var(--line)", fontSize: 9.5, color: "var(--tx-3)" }}>
            <span>Click <b style={{ color: "var(--up)" }}>Ask</b> to buy · <b style={{ color: "var(--down)" }}>Bid</b> to sell</span>
            <span>{exp.label} · {exp.days}d to expiry · {chain.length} strikes</span>
          </div>
        </Panel>

        {/* RIGHT: account + ticket + blotter */}
        <div className="col" style={{ gap: 12, minHeight: 0, overflowY: "auto" }}>
          {/* account */}
          <Panel className="solid" title="Account" sub="Simulated" right={<div className="row gap6"><button className="iconbtn" title="Reset paper account" onClick={() => { pf.reset(); toast && toast("Paper account reset"); }}><Icon name="backtest" size={13} /></button><Pill>SANDBOX</Pill></div>}>
            <div className="row between" style={{ alignItems: "flex-end", marginBottom: 10 }}>
              <div><div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)" }}>NET LIQUIDATION</div><div className="mono" style={{ fontSize: 24, fontWeight: 600, lineHeight: 1.1 }}>{money(netLiq, 0)}</div></div>
              <div className={"mono " + (openPnL >= 0 ? "up-c" : "down-c")} style={{ fontSize: 13 }}>{openPnL >= 0 ? "▲" : "▼"} {money(Math.abs(openPnL), 0)}</div>
            </div>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
              <div className="stat">
                <span className="lbl" style={{ fontFamily: "var(--mono)", fontSize: 9.5, letterSpacing: "0.13em", textTransform: "uppercase", color: "var(--tx-2)" }}>Cash <button className="iconbtn" style={{ width: 15, height: 15, display: "inline-grid" }} title="Edit cash balance" onClick={() => { setCashInput(String(Math.round(st.cash))); setEditingCash(true); }}><Icon name="edit" size={9} /></button></span>
                {editingCash ? (
                  <div className="row gap6">
                    <input autoFocus value={cashInput} onChange={e => setCashInput(e.target.value.replace(/[^0-9]/g, ""))}
                      onKeyDown={e => { if (e.key === "Enter") { const v = pf.setCash(cashInput); setEditingCash(false); toast && toast(`Cash set to ${money(v, 0)}`); } if (e.key === "Escape") setEditingCash(false); }}
                      style={{ width: 80, background: "var(--bg-2)", border: "1px solid var(--line-cyan)", borderRadius: 5, color: "var(--tx-0)", fontFamily: "var(--mono)", fontSize: 13, padding: "2px 5px" }} />
                    <button className="iconbtn" style={{ width: 20, height: 20 }} onClick={() => { const v = pf.setCash(cashInput); setEditingCash(false); toast && toast(`Cash set to ${money(v, 0)}`); }}><Icon name="check" size={11} /></button>
                  </div>
                ) : <span className="val sm">{money(st.cash, 0)}</span>}
              </div>
              <Stat label="Open P&L" value={money(openPnL, 0)} sm accent={openPnL >= 0 ? "var(--up)" : "var(--down)"} />
              <Stat label="Positions" value={st.positions.length} sm />
            </div>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr 1fr", gap: 8, marginTop: 8, paddingTop: 8, borderTop: "1px solid var(--line)" }}>
              <Stat label="Net Δ" value={(greeks.d / 100).toFixed(1)} sm accent={greeks.d >= 0 ? "var(--up)" : "var(--down)"} />
              <Stat label="Net Θ/day" value={money(greeks.t, 0)} sm accent="var(--down)" />
              <Stat label="Net Vega" value={money(greeks.v, 0)} sm accent="var(--up)" />
            </div>
          </Panel>

          {/* order ticket */}
          <Panel className="solid" title="Order Ticket" sub={ticket ? sym : "Select a contract"} right={ticket && <button className="iconbtn" onClick={() => setTicket(null)} title="Clear"><Icon name="x" size={13} /></button>}>
            {!ticket ? (
              <div className="muted" style={{ fontSize: 11.5, padding: "10px 0", lineHeight: 1.5, textAlign: "center" }}>Click a <b style={{ color: "var(--up)" }}>bid</b> or <b style={{ color: "var(--up)" }}>ask</b> in the chain to build an order.</div>
            ) : (
              <>
                <div className="row between" style={{ marginBottom: 10 }}>
                  <div className="row gap8">
                    <span className="tag" style={{ color: ticket.type === "call" ? "var(--up)" : "var(--down)", borderColor: "var(--line-2)", fontSize: 10 }}>{ticket.type === "call" ? "CALL" : "PUT"}</span>
                    <span className="mono" style={{ fontSize: 15, fontWeight: 600 }}>{sym} {ticket.strike}</span>
                    <span className="faint mono" style={{ fontSize: 10.5 }}>{exp.label}</span>
                  </div>
                  <div className="seg">
                    <button className={ticket.side === "buy" ? "on" : ""} onClick={() => setTicket(t => ({ ...t, side: "buy", price: t.greeks.ask }))}>BUY</button>
                    <button className={ticket.side === "sell" ? "on" : ""} onClick={() => setTicket(t => ({ ...t, side: "sell", price: t.greeks.bid }))}>SELL</button>
                  </div>
                </div>
                <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
                  <div>
                    <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 4 }}>QUANTITY</div>
                    <div className="row" style={{ border: "1px solid var(--line)", borderRadius: 7, overflow: "hidden" }}>
                      <button className="iconbtn" style={{ width: 30, height: 30, borderRadius: 0 }} onClick={() => setQty(q => Math.max(1, q - 1))}><Icon name="x" size={10} style={{ transform: "rotate(45deg)" }} /></button>
                      <input value={contracts} onChange={e => setQty(Math.max(1, parseInt(e.target.value) || 1))} style={{ flex: 1, minWidth: 0, textAlign: "center", background: "var(--bg-2)", border: "none", color: "var(--tx-0)", fontFamily: "var(--mono)", fontSize: 13 }} />
                      <button className="iconbtn" style={{ width: 30, height: 30, borderRadius: 0 }} onClick={() => setQty(q => q + 1)}><Icon name="plus" size={11} /></button>
                    </div>
                  </div>
                  <div>
                    <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 4 }}>ORDER TYPE</div>
                    <div className="seg" style={{ width: "100%" }}>
                      {["Market", "Limit"].map(t => <button key={t} className={otype === t ? "on" : ""} style={{ flex: 1 }} onClick={() => setOtype(t)}>{t}</button>)}
                    </div>
                  </div>
                </div>
                {otype === "Limit" && (
                  <div style={{ marginBottom: 10 }}>
                    <div className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", marginBottom: 4 }}>LIMIT PRICE</div>
                    <div className="row" style={{ border: "1px solid var(--line)", borderRadius: 7, overflow: "hidden" }}>
                      <button className="iconbtn" style={{ width: 30, height: 30, borderRadius: 0 }} onClick={() => setLimit(l => Math.max(0.01, Math.round((l - 0.05) * 100) / 100))}><Icon name="x" size={10} style={{ transform: "rotate(45deg)" }} /></button>
                      <input value={limit} onChange={e => setLimit(Math.max(0.01, parseFloat(e.target.value) || 0))} style={{ flex: 1, minWidth: 0, textAlign: "center", background: "var(--bg-2)", border: "none", color: "var(--tx-0)", fontFamily: "var(--mono)", fontSize: 13 }} />
                      <button className="iconbtn" style={{ width: 30, height: 30, borderRadius: 0 }} onClick={() => setLimit(l => Math.round((l + 0.05) * 100) / 100)}><Icon name="plus" size={11} /></button>
                    </div>
                  </div>
                )}
                <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: "7px 12px", padding: "10px 0", borderTop: "1px solid var(--line)", borderBottom: "1px solid var(--line)", marginBottom: 10 }}>
                  <Stat label={isBuy ? "Est. Cost" : "Est. Credit"} value={money(notional, 0)} sm accent={isBuy ? "var(--tx-0)" : "var(--up)"} />
                  <Stat label="Max Risk" value={maxRisk === Infinity ? "Undefined" : money(maxRisk, 0)} sm accent="var(--down)" />
                  <Stat label="Breakeven" value={optPx(breakeven)} sm />
                  <Stat label="Δ / contract" value={ticket.greeks.delta.toFixed(2)} sm />
                </div>
                <button className="btn primary" style={{ width: "100%", justifyContent: "center", background: isBuy ? undefined : "transparent", borderColor: isBuy ? undefined : "var(--down)", color: isBuy ? undefined : "var(--down)" }} onClick={place}>
                  <Icon name="bolt" size={13} />{ticket.side === "buy" ? "Buy to Open" : "Sell to Open"} · {contracts} ×
                </button>
              </>
            )}
          </Panel>

          {/* positions / activity */}
          <Panel className="solid" noBody>
            <div className="panel-h">
              <span className="ttl">Book</span>
              <div className="right seg">
                <button className={tab === "positions" ? "on" : ""} onClick={() => setTab("positions")}>Positions</button>
                <button className={tab === "activity" ? "on" : ""} onClick={() => setTab("activity")}>Activity</button>
              </div>
            </div>
            {tab === "positions" ? (
              <div style={{ maxHeight: 360, overflowY: "auto" }}>
                {st.positions.length === 0 && <div className="muted" style={{ padding: 20, fontSize: 11.5, textAlign: "center" }}>No open positions. Build an order from the chain.</div>}
                {st.positions.map(p => {
                  const pnl = (p.mark - p.entry) * p.qty * 100;
                  const cm = CLASS_META[symMeta(p.sym).class];
                  return (
                    <div key={p.id} className="row between" style={{ padding: "9px 12px", borderBottom: "1px solid var(--line)" }}>
                      <div style={{ minWidth: 0 }}>
                        <div className="row gap6">
                          <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: "var(--tx-0)" }}>{p.sym}</span>
                          <span className="mono" style={{ fontSize: 11, color: p.type === "call" ? "var(--up)" : "var(--down)" }}>{p.strike}{p.type === "call" ? "C" : "P"}</span>
                          <span className="tag" style={{ fontSize: 8, padding: "0 4px" }}>{p.qty > 0 ? "+" : ""}{p.qty}</span>
                        </div>
                        <div className="faint mono" style={{ fontSize: 9.5, marginTop: 2 }}>{p.expLabel} · entry {optPx(p.entry)} · mark <LiveNum value={p.mark} fmt={optPx} /></div>
                      </div>
                      <div className="row gap10">
                        <div className="col" style={{ alignItems: "flex-end", gap: 1 }}>
                          <LiveNum value={pnl} fmt={v => money(v, 0)} className={pnl >= 0 ? "up-c" : "down-c"} />
                          <span className="faint mono" style={{ fontSize: 9 }}>{((p.mark / p.entry - 1) * 100 * (p.qty >= 0 ? 1 : -1)).toFixed(0)}%</span>
                        </div>
                        <button className="btn ghost sm" style={{ padding: "3px 8px" }} onClick={() => { pf.close(p.id); toast && toast(`Closed ${p.sym} ${p.strike}${p.type[0].toUpperCase()} · ${money(pnl, 0)}`); }}>Close</button>
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div style={{ maxHeight: 360, overflowY: "auto" }}>
                {(!st.orders || !st.orders.length) && <div className="muted" style={{ padding: 20, fontSize: 11.5, textAlign: "center" }}>No activity yet.</div>}
                {(st.orders || []).map(o => (
                  <div key={o.id} className="row between" style={{ padding: "8px 12px", borderBottom: "1px solid var(--line)" }}>
                    <div>
                      <div className="row gap6"><span className="mono" style={{ fontSize: 8.5, color: o.side === "buy" ? "var(--up)" : "var(--down)", border: "1px solid var(--line-2)", borderRadius: 3, padding: "0 3px" }}>{o.side.toUpperCase()}</span><span className="mono" style={{ fontSize: 11.5, color: "var(--tx-0)" }}>{o.sym} {o.strike}{o.type === "call" ? "C" : "P"}</span><span className="faint mono" style={{ fontSize: 9.5 }}>×{o.qty}</span></div>
                      <div className="faint mono" style={{ fontSize: 9, marginTop: 2 }}>{new Date(o.ts).toLocaleTimeString("en-US", { hour12: false })} · {o.expLabel}</div>
                    </div>
                    <div className="col" style={{ alignItems: "flex-end" }}><span className="mono" style={{ fontSize: 11, color: "var(--tx-0)" }}>@ {optPx(o.price)}</span><span className="tag" style={{ fontSize: 8, color: "var(--up)", borderColor: "var(--line-2)" }}>{o.status}</span></div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { OptionsDesk, SymbolPicker });
