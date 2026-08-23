/* ============================================================
   ApexTrade — Neural Market Map
   Constellation of the tradable universe grouped by sector.
   No agent lens is connected yet, so nodes are shown neutrally —
   sizing/coloring by signal strength returns once an agent
   backend is wired up.
   ============================================================ */

const LENSES = [
  { id: "consensus", name: "Consensus", ico: "command", agent: "cio", hex: "#2fe6e6" },
  { id: "momentum", name: "Momentum", ico: "trend", agent: "tech", hex: "#5aa0ff" },
  { id: "flow", name: "Options Flow", ico: "flow", agent: "flow", hex: "#b07cff" },
  { id: "news", name: "News Pulse", ico: "news", agent: "news", hex: "#f0a830" },
  { id: "macro", name: "Macro Risk", ico: "risk", agent: "macro", hex: "#33d98e" },
];

function buildMap(W, H) {
  const sectors = {};
  UNIVERSE.forEach(s => { (sectors[s.sector] = sectors[s.sector] || []).push(s); });
  const names = Object.keys(sectors);
  const cx = W / 2, cy = H / 2, R = Math.min(W, H) * 0.34;
  const nodes = [];
  names.forEach((sec, si) => {
    const ang = si / names.length * Math.PI * 2 - Math.PI / 2;
    const bx = cx + Math.cos(ang) * R, by = cy + Math.sin(ang) * R * 0.82;
    sectors[sec].forEach((s, i) => {
      const h = hashBase(s.sym + sec);
      const a2 = (h % 360) / 360 * Math.PI * 2;
      const rad = 14 + ((h * 31) % 100) / 100 * 40;
      nodes.push({ ...s, sector: sec, x: bx + Math.cos(a2) * rad, y: by + Math.sin(a2) * rad, bx, by });
    });
  });
  const edges = [];
  names.forEach(sec => {
    const g = nodes.filter(n => n.sector === sec);
    for (let i = 1; i < g.length; i++) edges.push([g[0], g[i], 0.6]);
  });
  return { nodes, edges, sectors: names };
}

function NeuralMarketMap({ agents, goWorkspace, toast, setFocusSymbol, focusSymbol, pipeline, runPipeline }) {
  const W = 1000, H = 660;
  const [lens, setLens] = useState("consensus");
  const [sel, setSel] = useState("NVDA");
  const [showEdges, setShowEdges] = useState(true);
  const [hover, setHover] = useState(null);
  const map = useMemo(() => buildMap(W, H), []);
  const lensMeta = LENSES.find(l => l.id === lens);
  const byId = Object.fromEntries(map.nodes.map(n => [n.sym, n]));
  const selN = byId[sel];
  const neutral = "#7d8aa0";

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14, height: "100%", boxSizing: "border-box" }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx"><div className="crumb">Intelligence / Market Cartography</div><h1>Neural Market Map</h1></div>
        <div className="row gap8">
          <div className="seg">{LENSES.map(l => <button key={l.id} className={lens === l.id ? "on" : ""} onClick={() => setLens(l.id)}>{l.name}</button>)}</div>
          <button className={"btn sm " + (showEdges ? "primary" : "ghost")} onClick={() => setShowEdges(!showEdges)}><Icon name="layers" size={12} />Links</button>
        </div>
      </div>

      <SystemFocusBar focusSymbol={focusSymbol} setFocusSymbol={setFocusSymbol} pipeline={pipeline} runPipeline={runPipeline} scope="Cartography" note="Click a node, then Focus to point the system at it" />

      <div className="grid" style={{ gridTemplateColumns: "repeat(5,1fr)", flex: "none" }}>
        <KpiTile label="Field Lens" value={lensMeta.name} accent={lensMeta.hex} foot={"via " + (agents.find(a => a.id === lensMeta.agent)?.name || "Apex CIO") + " · not connected"} ico={lensMeta.ico} />
        <KpiTile label="Avg Signal" value="—" foot="Not connected" />
        <KpiTile label="Breadth" value="—" foot="Not connected" />
        <KpiTile label="Clusters" value={map.sectors.length} foot="sector groupings" />
        <KpiTile label="Regime" value="—" foot="Not detected" />
      </div>

      <div style={{ flex: 1, display: "grid", gridTemplateColumns: "1fr 312px", gap: 14, minHeight: 0 }}>
        <Panel className="solid" noBody style={{ display: "flex", flexDirection: "column", minHeight: 0, overflow: "hidden" }}>
          <div className="panel-h">
            <Icon name="brain" size={15} className="faint" /><span className="ttl">Constellation</span>
            <span className="sub">node = instrument · grouped by sector</span>
            <div className="right"><Pill>NOT CONNECTED</Pill></div>
          </div>
          <div style={{ flex: 1, minHeight: 0, position: "relative" }}>
            <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}>
              {map.sectors.map((sec) => {
                const g = map.nodes.filter(n => n.sector === sec);
                const bx = g[0].bx, by = g[0].by;
                return <text key={sec} x={bx} y={by - 56} fill="var(--tx-3)" fontSize="10" fontFamily="var(--mono)" textAnchor="middle" style={{ letterSpacing: "0.1em", textTransform: "uppercase" }}>{sec}</text>;
              })}
              {showEdges && map.edges.map(([a, b], i) => {
                const na = byId[a.sym], nb = byId[b.sym];
                const lit = sel === a.sym || sel === b.sym || hover === a.sym || hover === b.sym;
                return <line key={i} x1={na.x} y1={na.y} x2={nb.x} y2={nb.y} stroke={lit ? "rgba(140,165,200,0.4)" : "rgba(140,165,200,0.10)"} strokeWidth={lit ? 1.4 : 0.6} />;
              })}
              {map.nodes.map(n => {
                const r = 8;
                const on = sel === n.sym, hov = hover === n.sym;
                return (
                  <g key={n.sym} style={{ cursor: "pointer" }} onClick={() => setSel(n.sym)} onMouseEnter={() => setHover(n.sym)} onMouseLeave={() => setHover(null)}>
                    {(on || hov) && <circle cx={n.x} cy={n.y} r={r + 6} fill="none" stroke={neutral} strokeWidth="1" opacity="0.5" />}
                    <circle cx={n.x} cy={n.y} r={r} fill={neutral + (on ? "aa" : "44")} stroke={neutral} strokeWidth={on ? 2 : 1} />
                    <text x={n.x} y={n.y + r + 11} fill={on ? "var(--tx-0)" : "var(--tx-2)"} fontSize="9" fontFamily="var(--mono)" textAnchor="middle" fontWeight={on ? 600 : 400}>{n.sym.replace("USD", "")}</text>
                  </g>
                );
              })}
            </svg>
          </div>
        </Panel>

        {/* detail rail */}
        <div className="col" style={{ gap: 14, minHeight: 0, overflowY: "auto" }}>
          {selN && (
            <Panel className="solid" title="Node Detail" sub={symMeta(selN.sym).class === "crypto" ? "Crypto" : symMeta(selN.sym).class === "etf" ? "ETF" : "Equity"} right={<Pill>NOT CONNECTED</Pill>}>
              <div className="row between" style={{ marginBottom: 10 }}>
                <div><div className="mono" style={{ fontSize: 22, fontWeight: 600 }}>{selN.sym}</div><div className="faint" style={{ fontSize: 10.5 }}>{symMeta(selN.sym).name}</div></div>
                <RadialGauge value={null} size={58} label={lensMeta.name} color={neutral} thick={5} />
              </div>
              <EmptyState sm text="No agent backing available — connect a backend or model to score this symbol." />
              <button className="btn primary sm" style={{ width: "100%", justifyContent: "center", marginTop: 12 }} onClick={() => { setFocusSymbol && setFocusSymbol(selN.sym); toast && toast(`System focus set to ${selN.sym}`); goWorkspace && goWorkspace(); }}><Icon name="market" size={12} />Focus &amp; open in Workspace</button>
            </Panel>
          )}
          <Panel className="solid" title="Strongest Signals" sub={lensMeta.name}>
            <EmptyState sm text="Not connected." />
          </Panel>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { NeuralMarketMap });
