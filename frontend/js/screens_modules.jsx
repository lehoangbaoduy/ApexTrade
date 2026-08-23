/* ============================================================
   ApexTrade — Alert Center
   No alerts have fired yet — nothing is connected to a backend
   or model, so there is no live intelligence to surface here.
   (Risk Center / Correlation Shield panels live in screens_risk.jsx,
   which loads after this file and is the version actually used.)
   ============================================================ */

const ALERTS = [];
const ALERT_RULES = [
  { k: "Trade generated", on: true }, { k: "Trade closed", on: true }, { k: "Consensus reached", on: true },
  { k: "Confidence spike", on: false }, { k: "Breaking news", on: true }, { k: "Earnings event", on: true },
  { k: "Risk breach", on: true }, { k: "Agent feed degraded", on: true },
];
const CAT_META = { Critical: ["var(--down)", "alert"], Opportunity: ["var(--up)", "bolt"], Risk: ["var(--warn)", "risk"], Information: ["var(--cyan)", "news"] };

function AlertCenter({ agents, toast, notify }) {
  const cfgApi = useApexConfig();
  const cfg = cfgApi.get();
  const [items, setItems] = useState(ALERTS);
  const [filter, setFilter] = useState("All");
  const ruleState = ALERT_RULES.map(r => ({ ...r, on: cfg.notify.rules?.[r.k] ?? r.on }));
  const setRule = (k, on) => ApexConfig.update({ notify: { rules: { ...(cfg.notify.rules || {}), [k]: on } } });
  const shown = items.filter(a => filter === "All" || a.cat === filter);
  const unread = items.filter(a => !a.read).length;
  const counts = Object.keys(CAT_META).reduce((m, c) => (m[c] = items.filter(a => a.cat === c).length, m), {});

  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="page-h" style={{ marginBottom: 0 }}>
        <div className="flx"><div className="crumb">System / Notifications</div><h1>Alert Center</h1></div>
        <div className="row gap8">
          {notify && !notify.inApp && <Pill>IN-APP ALERTS OFF IN SETTINGS</Pill>}
          <Pill>{unread} UNREAD</Pill><button className="btn ghost sm" onClick={() => { setItems(i => i.map(a => ({ ...a, read: true }))); toast && toast("All alerts marked read"); }}>Mark all read</button>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)" }}>
        {Object.keys(CAT_META).map(c => (
          <div key={c} className="panel solid" style={{ padding: "12px 14px", cursor: "pointer", borderColor: filter === c ? CAT_META[c][0] + "66" : "var(--line)" }} onClick={() => setFilter(filter === c ? "All" : c)}>
            <div className="row between"><span className="row gap8"><Icon name={CAT_META[c][1]} size={14} style={{ color: CAT_META[c][0] }} /><span style={{ fontSize: 12, fontWeight: 500 }}>{c}</span></span><span className="mono" style={{ fontSize: 17, color: CAT_META[c][0] }}>{counts[c]}</span></div>
          </div>
        ))}
      </div>

      <div className="grid" style={{ gridTemplateColumns: "1fr 300px", alignItems: "start" }}>
        <Panel className="solid" title="Alert Stream" sub={filter === "All" ? "All categories" : filter} bodyStyle={{ padding: 0 }}>
          {shown.map((a, i) => { const [col, ico] = CAT_META[a.cat];
            return (
              <div key={a.id} className="row gap12" style={{ padding: "12px 14px", borderBottom: i < shown.length - 1 ? "1px solid var(--line)" : "none", alignItems: "flex-start", background: a.read ? "transparent" : "rgba(47,230,230,0.02)", opacity: a.read ? 0.66 : 1 }}>
                <div style={{ width: 30, height: 30, borderRadius: 8, flex: "none", display: "grid", placeItems: "center", background: col + "16", border: "1px solid " + col + "33", color: col }}><Icon name={ico} size={15} /></div>
                <div className="flx" style={{ minWidth: 0 }}>
                  <div className="row gap8" style={{ marginBottom: 3 }}>
                    <span style={{ fontSize: 12.5, fontWeight: 600 }}>{a.title}</span>
                    {!a.read && <i style={{ width: 6, height: 6, borderRadius: 6, background: "var(--cyan)", boxShadow: "0 0 6px var(--cyan)" }} />}
                  </div>
                  <div className="faint" style={{ fontSize: 11, lineHeight: 1.45, marginBottom: 5 }}>{a.body}</div>
                  <div className="row gap8"><span className="mono faint" style={{ fontSize: 9.5 }}>{a.t}</span><span className="tag" style={{ fontSize: 9, color: col, borderColor: col + "33" }}>{a.cat}</span></div>
                </div>
                {!a.read && <button className="iconbtn" style={{ width: 22, height: 22, flex: "none" }} title="Mark read" onClick={() => setItems(its => its.map(x => x.id === a.id ? { ...x, read: true } : x))}><Icon name="check" size={12} /></button>}
              </div>
            );
          })}
          {!shown.length && <EmptyState text="No alerts — nothing is connected to a backend or model yet." />}
        </Panel>

        <Panel className="solid" title="Alert Rules" sub="Saved to config · read by your backend">
          {ruleState.map((r, i) => (
            <div key={r.k} className="row between" style={{ padding: "7px 0", borderBottom: i < ruleState.length - 1 ? "1px solid var(--line)" : "none" }}>
              <span style={{ fontSize: 11.5 }}>{r.k}</span>
              <div className={"sw" + (r.on ? " on" : "")} onClick={() => { setRule(r.k, !r.on); toast && toast(`${r.k} alerts ${r.on ? "off" : "on"}`); }} />
            </div>
          ))}
          <div className="faint" style={{ fontSize: 10, marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line)", lineHeight: 1.5 }}>
            Rules persist to <span className="mono">config.notify.rules</span>. Your backend reads them via <span className="mono">ApexConfig.get()</span> to decide which events to emit. Delivery channels live in Settings → Notifications.
          </div>
        </Panel>
      </div>
    </div>
  );
}

Object.assign(window, { AlertCenter });
