/* ============================================================
   ApexTrade — Authentication (Sign in / Forgot password / Reset)
   Gates the app shell. Same neon-quant theme. Talks to the real
   backend session (see js/api.jsx) — no local/demo auth path.
   ============================================================ */

function AuthScreen({ onAuth }) {
  const initialToken = new URLSearchParams(window.location.search).get("token");
  const [view, setView] = useState(initialToken ? "reset" : "signin"); // signin | forgot | reset
  const [email, setEmail] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const goto = (next) => { setView(next); setErr(""); setNotice(""); };

  const submitSignIn = async (e) => {
    e && e.preventDefault();
    setErr("");
    if (!email.trim() || !email.includes("@")) { setErr("Enter a valid email."); return; }
    if (!pw) { setErr("Enter your password."); return; }
    setBusy(true);
    try {
      const user = await ApexAuth.login(email.trim(), pw);
      if (!user) { setErr("Invalid email or password."); return; }
      onAuth(user);
    } catch (e2) {
      setErr(e2.message || "Invalid email or password.");
    } finally {
      setBusy(false);
    }
  };

  const submitForgot = async (e) => {
    e && e.preventDefault();
    setErr("");
    if (!email.trim() || !email.includes("@")) { setErr("Enter a valid email."); return; }
    setBusy(true);
    try {
      await ApexAuth.forgotPassword(email.trim());
      setNotice("If that email has an account, a reset link has been sent.");
    } catch (e2) {
      setErr(e2.message || "Could not submit reset request.");
    } finally {
      setBusy(false);
    }
  };

  const submitReset = async (e) => {
    e && e.preventDefault();
    setErr("");
    if (pw.length < 12) { setErr("Password must be at least 12 characters."); return; }
    if (pw !== pw2) { setErr("Passwords do not match."); return; }
    setBusy(true);
    try {
      await ApexAuth.resetPassword(initialToken, pw);
      window.history.replaceState({}, "", window.location.pathname);
      setPw(""); setPw2("");
      goto("signin");
      setNotice("Password updated. Sign in with your new password.");
    } catch (e2) {
      setErr(e2.message || "Could not reset password.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ position: "fixed", inset: 0, display: "grid", gridTemplateColumns: "1.05fr 0.95fr", background: "var(--bg-0)", overflow: "hidden" }}>
      <div className="app-bg" />
      {/* LEFT — brand */}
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
          <div className="mono" style={{ fontSize: 10, letterSpacing: "0.2em", color: "var(--cyan-2)", marginBottom: 16 }}>SEVEN ANALYSTS · ONE CIO · ZERO HESITATION</div>
          <h1 style={{ fontSize: 34, lineHeight: 1.15, margin: "0 0 16px", fontWeight: 600, letterSpacing: "-0.02em" }}>
            Institutional options intelligence,<br /><span style={{ color: "var(--cyan-2)" }}>synthesized in real time.</span>
          </h1>
          <p className="muted" style={{ fontSize: 13.5, lineHeight: 1.6, margin: 0 }}>Real equity and ETF data, paper-trading execution only — no crypto, no live capital at risk.</p>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 28, maxWidth: 380 }}>
            {[(typeof ALL_AGENTS !== "undefined" ? ALL_AGENTS.length : 23) + " specialist agents", "4 divisions", "Paper trading only", "US equities & ETFs only"].map(l => (
              <div key={l} className="panel" style={{ padding: "12px 14px", background: "var(--bg-2)" }}>
                <div className="faint" style={{ fontSize: 11.5 }}>{l}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel solid" style={{ padding: "10px 14px" }}>
          <span className="mono" style={{ fontSize: 8.5, color: "var(--tx-2)", letterSpacing: "0.14em" }}>PAPER TRADING · NO LIVE CAPITAL</span>
        </div>
      </div>

      {/* RIGHT — form */}
      <div style={{ display: "grid", placeItems: "center", padding: 40, position: "relative", minWidth: 0 }}>
        {view === "signin" && (
          <form onSubmit={submitSignIn} className="panel solid enter" style={{ width: "100%", maxWidth: 392, padding: 30 }}>
            <h2 style={{ fontSize: 19, margin: "0 0 4px", fontWeight: 600 }}>Welcome back</h2>
            <p className="muted" style={{ fontSize: 12, margin: "0 0 20px" }}>Sign in to your trading desk.</p>

            <div style={{ marginBottom: 12 }}><Field label="Email" value={email} onChange={setEmail} placeholder="you@fund.com" type="email" autoFocus /></div>
            <div style={{ marginBottom: 14 }}>
              <Field label="Password" value={pw} onChange={setPw} placeholder="••••••••" type="password"
                hint={<a href="#" onClick={e => { e.preventDefault(); goto("forgot"); }} style={{ color: "var(--cyan-2)", fontSize: 10.5, textDecoration: "none" }}>Forgot?</a>} />
            </div>

            {notice && <div style={{ marginBottom: 14, padding: "8px 11px", borderRadius: 8, background: "rgba(47,230,230,0.08)", border: "1px solid rgba(47,230,230,0.25)", color: "var(--cyan-2)", fontSize: 11.5 }}>{notice}</div>}
            {err && <div className="row gap8" style={{ marginBottom: 14, padding: "8px 11px", borderRadius: 8, background: "rgba(255,90,82,0.08)", border: "1px solid rgba(255,90,82,0.25)", color: "var(--down)", fontSize: 11.5 }}><Icon name="alert" size={13} />{err}</div>}

            <button type="submit" className="btn primary" disabled={busy} style={{ width: "100%", justifyContent: "center", padding: "10px 0", opacity: busy ? 0.7 : 1 }}>
              {busy ? <span className="row gap8"><span className="spin" />Signing in…</span> : <><Icon name="bolt" size={14} />Sign in to desk</>}
            </button>
          </form>
        )}

        {view === "forgot" && (
          <form onSubmit={submitForgot} className="panel solid enter" style={{ width: "100%", maxWidth: 392, padding: 30 }}>
            <h2 style={{ fontSize: 19, margin: "0 0 4px", fontWeight: 600 }}>Reset password</h2>
            <p className="muted" style={{ fontSize: 12, margin: "0 0 20px" }}>We'll email you a reset link if the account exists.</p>

            <div style={{ marginBottom: 14 }}><Field label="Email" value={email} onChange={setEmail} placeholder="you@fund.com" type="email" autoFocus /></div>

            {notice && <div style={{ marginBottom: 14, padding: "8px 11px", borderRadius: 8, background: "rgba(47,230,230,0.08)", border: "1px solid rgba(47,230,230,0.25)", color: "var(--cyan-2)", fontSize: 11.5 }}>{notice}</div>}
            {err && <div className="row gap8" style={{ marginBottom: 14, padding: "8px 11px", borderRadius: 8, background: "rgba(255,90,82,0.08)", border: "1px solid rgba(255,90,82,0.25)", color: "var(--down)", fontSize: 11.5 }}><Icon name="alert" size={13} />{err}</div>}

            <button type="submit" className="btn primary" disabled={busy} style={{ width: "100%", justifyContent: "center", padding: "10px 0", opacity: busy ? 0.7 : 1 }}>
              {busy ? <span className="row gap8"><span className="spin" />Sending…</span> : "Send reset link"}
            </button>
            <button type="button" className="btn ghost" style={{ width: "100%", justifyContent: "center", marginTop: 8 }} onClick={() => goto("signin")}>Back to sign in</button>
          </form>
        )}

        {view === "reset" && (
          <form onSubmit={submitReset} className="panel solid enter" style={{ width: "100%", maxWidth: 392, padding: 30 }}>
            <h2 style={{ fontSize: 19, margin: "0 0 4px", fontWeight: 600 }}>Set a new password</h2>
            <p className="muted" style={{ fontSize: 12, margin: "0 0 20px" }}>Minimum 12 characters.</p>

            <div style={{ marginBottom: 12 }}><Field label="New password" value={pw} onChange={setPw} placeholder="••••••••••••" type="password" autoFocus /></div>
            <div style={{ marginBottom: 14 }}><Field label="Confirm password" value={pw2} onChange={setPw2} placeholder="••••••••••••" type="password" /></div>

            {err && <div className="row gap8" style={{ marginBottom: 14, padding: "8px 11px", borderRadius: 8, background: "rgba(255,90,82,0.08)", border: "1px solid rgba(255,90,82,0.25)", color: "var(--down)", fontSize: 11.5 }}><Icon name="alert" size={13} />{err}</div>}

            <button type="submit" className="btn primary" disabled={busy} style={{ width: "100%", justifyContent: "center", padding: "10px 0", opacity: busy ? 0.7 : 1 }}>
              {busy ? <span className="row gap8"><span className="spin" />Updating…</span> : "Update password"}
            </button>
          </form>
        )}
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
