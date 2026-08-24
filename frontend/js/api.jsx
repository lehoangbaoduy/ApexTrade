/* ============================================================
   ApexTrade — Backend API adapter layer
   Thin fetch wrappers over the real FastAPI backend (see
   docs/ENGINEERING_HANDOFF_FINAL.md §5). Loaded before every other
   frontend script so config.jsx / app.jsx can reference these globals
   at module-evaluation time.

   Session model (CONST-SEC-004): the access token lives only in this
   module's memory, never in localStorage. The only thing that survives
   a reload is the HttpOnly `apex_refresh` cookie the server set on
   login — recovering a session after reload means calling /api/auth/refresh
   first, then /api/me, not reading anything back out of the browser.
   ============================================================ */

let _accessToken = null;

function _readCsrfCookie() {
  const match = document.cookie.match(/(?:^|; )apex_csrf=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : null;
}

async function _rawFetch(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  if (opts.csrf) {
    const csrf = _readCsrfCookie();
    if (csrf) headers["X-CSRF-Token"] = csrf;
  }
  if (opts.auth && _accessToken) headers["Authorization"] = `Bearer ${_accessToken}`;
  return fetch(path, { ...opts, headers, credentials: "include" });
}

async function _parseErrorDetail(res, fallback) {
  try {
    const body = await res.json();
    if (body && typeof body.detail === "string") return body.detail;
  } catch {}
  return fallback;
}

const ApexAuth = {
  async login(email, password) {
    const res = await _rawFetch("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    if (!res.ok) throw new Error(await _parseErrorDetail(res, "Invalid email or password."));
    const body = await res.json();
    _accessToken = body.access_token;
    return this.me();
  },

  async refresh() {
    const res = await _rawFetch("/api/auth/refresh", { method: "POST", csrf: true });
    if (!res.ok) {
      _accessToken = null;
      return false;
    }
    const body = await res.json();
    _accessToken = body.access_token;
    return true;
  },

  async logout() {
    try {
      await _rawFetch("/api/auth/logout", { method: "POST", csrf: true });
    } catch {}
    _accessToken = null;
  },

  async forgotPassword(email) {
    const res = await _rawFetch("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
    if (!res.ok) throw new Error(await _parseErrorDetail(res, "Could not submit reset request."));
    return true;
  },

  async resetPassword(token, newPassword) {
    const res = await _rawFetch("/api/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    });
    if (!res.ok) throw new Error(await _parseErrorDetail(res, "Could not reset password."));
    return true;
  },

  async me() {
    let res = await _rawFetch("/api/me", { auth: true });
    if (res.status === 401) {
      const refreshed = await this.refresh();
      if (!refreshed) return null;
      res = await _rawFetch("/api/me", { auth: true });
    }
    if (!res.ok) return null;
    return res.json();
  },

  // Called once on app boot. Not a login — just an attempt to recover a
  // session from the refresh cookie a prior login left behind.
  async restoreSession() {
    const refreshed = await this.refresh();
    if (!refreshed) return null;
    return this.me();
  },

  getAccessToken() {
    return _accessToken;
  },
};

// Shared authenticated JSON request helper for the other adapters
// (ApexUserPrefs, ApexConfig, market, ...) — retries once through
// ApexAuth.refresh() on a 401 so a mid-session access-token expiry
// (15 minute TTL) doesn't surface as a user-visible error.
async function apiRequest(path, opts = {}) {
  const requestOpts = { auth: true, csrf: !!opts.body, ...opts };
  let res = await _rawFetch(path, requestOpts);
  if (res.status === 401) {
    const refreshed = await ApexAuth.refresh();
    if (refreshed) res = await _rawFetch(path, requestOpts);
  }
  return res;
}

Object.assign(window, { ApexAuth, apiRequest });
