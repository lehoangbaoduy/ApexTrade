/* ============================================================
   ApexTrade — Authentication (Sign in / Sign up)
   Gates the app shell. Same neon-quant theme.
   ============================================================ */

function AuthScreen({ onAuth }) {
  const [mode, setMode] = useState("signin"); // signin | signup
  const [email, setEmail] = useState("jordan.donovan@apexcapital.ai");
  const [pw, setPw] = useState("");
  const [name, setName] = useState("");
  const [firm, setFirm] = useState("");
  const [remember, setRemember] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const submit = (e) => {
    e && e.preventDefault();
    setErr("");
    if (mode === "signup" && !name.trim()) { setErr("Enter your name to create an account."); return; }
    if (!email.trim() || !email.includes("@")) { setErr("Enter a valid work email."); return; }
    if (pw.length < 4) { setErr("Password must be at least 4 characters."); return; }
    setBusy(true);
    setTimeout(() => {
      const user = { name: mode === "signup" ? name.trim() : "J. Donovan", email: email.trim(), firm: firm.trim() || "Apex Capital", initials: (mode === "signup" ? name.trim() : "J Donovan").split(/\s+/).map(s => s[0]).slice(0, 2).join("").toUpperCase() };
      try { if (remember) localStorage.setItem("apex_user", JSON.stringify(user)); } catch {}
      onAuth(user);
    }, 750);
  };

  const MARKET = [["NVDA", 184.42, 3.18], ["BTCUSD", 96420, 1.42], ["TSLA", 251.07, -1.42], ["COIN", 312.78, 4.61], ["SPY", 548.21, 0.62]];

  return (
    <div style={{ position: "fixed", inset: 0, display: "grid", gridTemplateColumns: "1.05fr 0.95fr", background: "var(--bg-0)", overflow: "hidden" }}>
      <div className="app-bg" />
      {/* LEFT — brand / proof */}
      <div style={{ position: "relative", padding: "48px 56px", display: "flex", flexDirection: "column", justifyContent: "space-between", borderRight: "1px solid var(--line)", background: "linear-gradient(155deg, rgba(47,230,230,0.06), transparent 46%)", minWidth: 0 }}>
        <div className="brand" style={{ padding: 0, border: "none" }}>
          <div className="brand-mark">
            <svg viewBox="0 0 32 32" width="34" height="34">
              <defs><radialGradient id="abm"><stop offset="0" stopColor="#2fe6e6" /><stop offset="1" stopColor="#0a6f72" /></radialGradient></defs>
              <path d="M16 2 L28 9 V23 L16 30 L4 23 V9 Z" fill="none" stroke="url(#abm)" strokeWidth="1.4" />
              <path d="M16 9 L22 12.5 V19 L16 22.5 L10 19 V12.5 Z" fill="#2fe6e6" opacity="0.12" stroke="#2fe6e6" strokeWidth="1" />
              <circle cx="16" cy="16" r="2.4" fill="#2fe6e6" style={{ filter: "drop-shadow(0 0 4px #2fe6e6)" }} />
            </svg>
          </div>
          <div>
            <div className="brand-name" style={{ fontSize: 17 }}>Apex<b>Trade</b></div>
            <div className="brand-sub">AI Hedge Fund OS</div>
          </div>
        </div>

        <div style={{ maxWidth: 440 }}>
          <div className="mono" style={{ fontSize: 10, letterSpacing: "0.2em", color: "var(--cyan-2)", marginBottom: 16 }}>FOUR AGENTS · ONE CIO · ZERO HESITATION</div>
          <h1 style={{ fontSize: 34, lineHeight: 1.15, margin: "0 0 16px", fontWeight: 600, letterSpacing: "-0.02em" }}>
            Institutional options intelligence,<br /><span style={{ color: "var(--cyan-2)" }}>synthesized in real time.</span>
          </h1>
          <p className="muted" style={{ fontSize: 13.5, lineHeight: 1.6, margin: 0 }}>News, technicals, options flow and macro — four specialist AIs feed a single Chief Investment Officer that sizes, hedges and routes every trade. No backend or model is connected yet in this preview.</p>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 28, maxWidth: 380 }}>
            {[(typeof ALL_AGENTS !== "undefined" ? ALL_AGENTS.length : 23) + " specialist agents", "4 divisions", "Simulated paper trading", "Not yet connected to a model"].map(l => (
              <div key={l} className="panel" style={{ padding: "12px 14px", background: "var(--bg-2)" }}>
                <div className="faint" style={{ fontSize: 11.5 }}>{l}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel solid" style={{ padding: "10px 14px", display: "flex", gap: 18, alignItems: "center", maxWidth: 440 }}>
          <span className="mono" style={{ fontSize: 8.5, color: "var(--tx-2)", letterSpacing: "0.14em", flex: "none" }}>SIMULATED</span>
          <div className="row" style={{ gap: 16, overflow: "hidden" }}>
            {MARKET.map(([s, p, c]) => (
              <span key={s} className="row gap6" style={{ flex: "none" }}>
                <span className="mono" style={{ fontSize: 10.5, color: "var(--tx-1)" }}>{s.replace("USD", "")}</span>
                <span className={"mono " + (c >= 0 ? "up-c" : "down-c")} style={{ fontSize: 10 }}>{c >= 0 ? "▲" : "▼"}{Math.abs(c)}%</span>
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* RIGHT — form */}
      <div style={{ display: "grid", placeItems: "center", padding: 40, position: "relative", minWidth: 0 }}>
        <form onSubmit={submit} className="panel solid enter" style={{ width: "100%", maxWidth: 392, padding: 30 }}>
          <div className="seg" style={{ width: "100%", marginBottom: 22 }}>
            <button type="button" className={mode === "signin" ? "on" : ""} style={{ flex: 1, padding: "7px 0" }} onClick={() => { setMode("signin"); setErr(""); }}>Sign in</button>
            <button type="button" className={mode === "signup" ? "on" : ""} style={{ flex: 1, padding: "7px 0" }} onClick={() => { setMode("signup"); setErr(""); }}>Create account</button>
          </div>

          <h2 style={{ fontSize: 19, margin: "0 0 4px", fontWeight: 600 }}>{mode === "signin" ? "Welcome back" : "Request desk access"}</h2>
          <p className="muted" style={{ fontSize: 12, margin: "0 0 20px" }}>{mode === "signin" ? "Sign in to your trading desk." : "Spin up a simulated fund in seconds."}</p>

          {mode === "signup" && (
            <div className="row gap10" style={{ marginBottom: 12 }}>
              <Field label="Full name" value={name} onChange={setName} placeholder="Alex Rivera" autoFocus />
              <Field label="Firm" value={firm} onChange={setFirm} placeholder="Optional" />
            </div>
          )}
          <div style={{ marginBottom: 12 }}><Field label="Work email" value={email} onChange={setEmail} placeholder="you@fund.com" type="email" autoFocus={mode === "signin"} /></div>
          <div style={{ marginBottom: 14 }}>
            <Field label="Password" value={pw} onChange={setPw} placeholder="••••••••" type="password"
              hint={mode === "signin" ? <a href="#" onClick={e => { e.preventDefault(); }} style={{ color: "var(--cyan-2)", fontSize: 10.5, textDecoration: "none" }}>Forgot?</a> : null} />
          </div>

          <div className="row between" style={{ marginBottom: 16 }}>
            <label className="row gap8" style={{ cursor: "pointer", fontSize: 11.5, color: "var(--tx-1)" }}>
              <span className={"sw" + (remember ? " on" : "")} onClick={() => setRemember(r => !r)} />Keep me signed in
            </label>
            <span className="mono faint" style={{ fontSize: 9.5 }}>SOC 2 · 2FA</span>
          </div>

          {err && <div className="row gap8" style={{ marginBottom: 14, padding: "8px 11px", borderRadius: 8, background: "rgba(255,90,82,0.08)", border: "1px solid rgba(255,90,82,0.25)", color: "var(--down)", fontSize: 11.5 }}><Icon name="alert" size={13} />{err}</div>}

          <button type="submit" className="btn primary" disabled={busy} style={{ width: "100%", justifyContent: "center", padding: "10px 0", opacity: busy ? 0.7 : 1 }}>
            {busy ? <span className="row gap8"><span className="spin" />Authenticating…</span> : <><Icon name="bolt" size={14} />{mode === "signin" ? "Sign in to desk" : "Create account"}</>}
          </button>

          <div className="row gap10" style={{ margin: "16px 0", alignItems: "center" }}>
            <div style={{ flex: 1, height: 1, background: "var(--line)" }} /><span className="mono faint" style={{ fontSize: 9.5 }}>OR</span><div style={{ flex: 1, height: 1, background: "var(--line)" }} />
          </div>
          <button type="button" className="btn ghost" style={{ width: "100%", justifyContent: "center", marginBottom: 8 }} onClick={() => { setBusy(true); setTimeout(() => onAuth({ name: "Guest Trader", email: "guest@apextrade.ai", firm: "Apex Capital", initials: "GT" }), 500); }}>
            <Icon name="scope" size={14} />Continue as guest (demo)
          </button>
          <p className="muted" style={{ fontSize: 10.5, textAlign: "center", margin: "10px 0 0", lineHeight: 1.5 }}>Simulated environment for paper trading. By continuing you agree to the ApexTrade demo terms.</p>
        </form>
      </div>
    </div>
  );
}

function Field({ label, value, onChange, placeholder, type = "text", autoFocus, hint }) {
  return (
    <label style={{ display: "block", flex: 1, minWidth: 0 }}>
      <div className="row between" style={{ marginBottom: 5 }}>
        <span className="lbl mono" style={{ fontSize: 8.5, color: "var(--tx-2)", letterSpacing: "0.12em" }}>{label.toUpperCase()}</span>
        {hint}
      </div>
      <input type={type} value={value} autoFocus={autoFocus} onChange={e => onChange(e.target.value)} placeholder={placeholder}
        style={{ width: "100%", boxSizing: "border-box", background: "var(--bg-2)", border: "1px solid var(--line)", borderRadius: 8, color: "var(--tx-0)", fontFamily: type === "password" ? "var(--mono)" : "var(--sans)", fontSize: 13, padding: "9px 11px", outline: "none" }}
        onFocus={e => e.target.style.borderColor = "var(--line-cyan)"} onBlur={e => e.target.style.borderColor = "var(--line)"} />
    </label>
  );
}

Object.assign(window, { AuthScreen });
