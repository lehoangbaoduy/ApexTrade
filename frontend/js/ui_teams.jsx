/* ============================================================
   ApexTrade — TeamAccordion shared component
   Loaded right after data.jsx so all screen files can use it.
   ============================================================ */

function TeamAccordion({ team, defaultOpen = false, onOpenAgent, compact = false }) {
  const [open, setOpen] = useState(defaultOpen);
  const leader = team.leader;
  const col = leader.hex;
  const connected = leader.health?.status === "Online";

  return (
    <div style={{ border: "1px solid " + (open ? col + "33" : "var(--line)"), borderRadius: 10, overflow: "hidden", transition: "border-color .2s" }}>

      {/* ── Leader row (always visible) ── */}
      <div onClick={() => setOpen(o => !o)} style={{ padding: "12px 14px", cursor: "pointer", background: open ? col + "07" : "transparent" }}>
        <div className="row between" style={{ marginBottom: 8 }}>
          <div className="row gap10">
            <div style={{ width: 38, height: 38, borderRadius: 9, display: "grid", placeItems: "center", flex: "none",
              background: col + "16", border: "1px solid " + col + "44", color: col, fontFamily: "monospace", fontSize: 18 }}>
              {leader.glyph}
            </div>
            <div>
              <div className="row gap8" style={{ marginBottom: 3 }}>
                <span style={{ fontSize: 13, fontWeight: 600 }}>{leader.name}</span>
                <span className="tag" style={{ fontSize: 8.5 }}>{leader.codename}</span>
                <i style={{ width: 6, height: 6, borderRadius: 6, flex: "none",
                  background: connected ? "var(--up)" : "var(--tx-3)" }} />
              </div>
              <div className="mono faint" style={{ fontSize: 9.5 }}>{leader.role}</div>
            </div>
          </div>
          <div className="row gap10" style={{ alignItems: "center" }}>
            <span className="mono" style={{ fontSize: 16, fontWeight: 600, color: leader.confidence == null ? "var(--tx-3)" : col }}>{leader.confidence == null ? "—" : leader.confidence + "%"}</span>
            <div className="iconbtn" style={{ width: 22, height: 22 }}>
              <Icon name={open ? "chevdown" : "chevron"} size={12} />
            </div>
          </div>
        </div>

        {/* Leader synthesis */}
        <div style={{ padding: "7px 10px", borderRadius: 7, background: "var(--bg-2)", marginBottom: compact ? 0 : 8 }}>
          <div className="row gap7" style={{ alignItems: "flex-start" }}>
            <Icon name="copilot" size={11} className="faint" style={{ flex: "none", marginTop: 1 }} />
            <span style={{ fontSize: 10.5, color: "var(--tx-2)", lineHeight: 1.45 }}>{leader.synthesis || "Not available — agent not connected to a backend or model yet."}</span>
          </div>
        </div>

        {/* Leader outputs grid */}
        {!compact && (leader.outputs && leader.outputs.length > 0 ? (
          <div className="grid" style={{ gridTemplateColumns: "repeat(4,1fr)", gap: "5px 8px" }}>
            {leader.outputs.map((o, i) => (
              <div key={i} style={{ textAlign: "center", padding: "5px 4px", background: "var(--bg-2)", borderRadius: 5 }}>
                <div className="mono" style={{ fontSize: 11, fontWeight: 600,
                  color: o.state === "bull" ? "var(--up)" : o.state === "bear" ? "var(--down)" : o.state === "warn" ? "var(--warn)" : "var(--tx-0)" }}>
                  {o.value}
                </div>
                <div className="lbl mono" style={{ fontSize: 7, color: "var(--tx-2)", lineHeight: 1.3 }}>{o.name.toUpperCase()}</div>
              </div>
            ))}
          </div>
        ) : null)}
      </div>

      {/* ── Member agents (expanded) ── */}
      {open && team.members.map((member, i) => {
        const hasNav = !!onOpenAgent;
        const memberOk = member.health?.status === "Online";
        return (
          <div key={member.id} onClick={() => onOpenAgent && onOpenAgent(member.id)}
            style={{ padding: "10px 14px", borderTop: "1px solid var(--line)",
              background: "rgba(0,0,0,0.15)", cursor: hasNav ? "pointer" : "default" }}>
            <div className="row between" style={{ marginBottom: 6 }}>
              <div className="row gap10">
                <div style={{ width: 30, height: 30, borderRadius: 7, display: "grid", placeItems: "center", flex: "none",
                  background: member.hex + "14", border: "1px solid " + member.hex + "33", color: member.hex,
                  fontFamily: "monospace", fontSize: 14 }}>{member.glyph}</div>
                <div>
                  <div className="row gap6" style={{ marginBottom: 2 }}>
                    <span style={{ fontSize: 12, fontWeight: 600 }}>{member.name}</span>
                    <span className="mono faint" style={{ fontSize: 9 }}>{member.codename}</span>
                    <i style={{ width: 5, height: 5, borderRadius: 5, flex: "none",
                      background: memberOk ? "var(--up)" : "var(--tx-3)" }} />
                  </div>
                  <div className="mono faint" style={{ fontSize: 9.5 }}>{member.role}</div>
                </div>
              </div>
              <div className="col" style={{ alignItems: "flex-end", gap: 3 }}>
                <span className="mono" style={{ fontSize: 13, color: member.confidence == null ? "var(--tx-3)" : member.hex }}>{member.confidence == null ? "—" : member.confidence + "%"}</span>
                {hasNav && <span className="mono faint" style={{ fontSize: 8 }}>open →</span>}
              </div>
            </div>
            {member.outputs && member.outputs.length > 0 ? (
              <div className="row wrap" style={{ gap: 5, marginBottom: 5 }}>
                {member.outputs.slice(0, 3).map((o, j) => (
                  <span key={j} className="tag" style={{ fontSize: 9,
                    color: o.state === "bull" ? "var(--up)" : o.state === "bear" ? "var(--down)" : o.state === "warn" ? "var(--warn)" : "var(--tx-2)" }}>
                    {o.name}: {o.value}
                  </span>
                ))}
              </div>
            ) : <div className="faint" style={{ fontSize: 9.5, marginBottom: 5 }}>Not available</div>}
            <div className="meter" style={{ height: 2 }}>
              <i style={{ width: (member.confidence || 0) + "%", background: member.hex }} />
            </div>
          </div>
        );
      })}
      {open && team.members.length === 0 && (
        <div className="muted" style={{ padding: "10px 14px", borderTop: "1px solid var(--line)", fontSize: 11, textAlign: "center" }}>
          Sub-agents reported via dedicated Risk panels.
        </div>
      )}
    </div>
  );
}

Object.assign(window, { TeamAccordion });
