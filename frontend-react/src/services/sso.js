/**
 * Klient sesji SSO MARCIN PLATFORM (Market Status).
 *
 * Architektura bez third-party cookies:
 *  - Wszystkie aplikacje ekosystemu korzystają z JEDNEGO centralnego projektu Firebase
 *    (`marcin-dom`) do uwierzytelniania. Firebase Auth przechowuje sesję w IndexedDB
 *    na tym samym originie (`marcink0408-hue.github.io`), więc sesja jest automatycznie
 *    współdzielona między wszystkimi aplikacjami — bez ciasteczek cross-origin.
 *  - Backend SSO (@marcin-platform/sso-backend) służy wyłącznie do globalnego wylogowania:
 *    wywołuje `revokeRefreshTokens(uid)` we wszystkich skonfigurowanych projektach Firebase,
 *    unieważniając sesje i odświeżanie tokenów we wszystkich aplikacjach.
 *  - Komunikacja z backendem odbywa się przez nagłówek `Authorization: Bearer <idToken>`
 *    (nie przez ciasteczka HttpOnly SameSite=None).
 *
 * Zmienna środowiskowa: VITE_SSO_BACKEND_URL (np. https://marcin-platform-sso.onrender.com)
 * Ustawiana w GitHub Secrets / .env. Nie przechowuje sekretów w kodzie.
 */
const BACKEND_URL = (import.meta.env.VITE_SSO_BACKEND_URL || 'https://marcin-platform-sso.onrender.com').replace(/\/$/, '');

let csrfToken = null;

async function ensureCsrfToken(backendUrl) {
  if (csrfToken) return csrfToken;
  try {
    const res = await fetch(backendUrl + '/api/session/csrf-token', {
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
    });
    if (res.ok) {
      const data = await res.json();
      csrfToken = data.csrfToken || null;
    }
  } catch { /* ignore */ }
  return csrfToken;
}

async function currentIdToken(getIdToken) {
  try {
    return await getIdToken();
  } catch {
    return null;
  }
}

async function bearerRequest(backendUrl, path, idToken, opts = {}) {
  if (!backendUrl) {
    throw new Error('Backend SSO nie jest skonfigurowany (VITE_SSO_BACKEND_URL).');
  }
  const headers = { ...(opts.headers || {}) };
  if (idToken) headers['Authorization'] = 'Bearer ' + idToken;
  if (opts.method === 'POST' && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  const isPost = (opts.method || 'GET').toUpperCase() === 'POST';
  if (isPost) {
    const token = await ensureCsrfToken(backendUrl);
    if (token) headers['X-CSRF-Token'] = token;
  }
  const res = await fetch(backendUrl + path, {
    credentials: 'include',
    headers,
    ...opts,
  });
  return res;
}

export const ssoClient = {
  backendUrl: BACKEND_URL,
  configured: !!BACKEND_URL,

  /** Ustanawia sesję SSO w backendzie na podstawie Firebase ID tokena (po zalogowaniu przez Google). */
  async loginWithIdToken(idToken) {
    try {
      const res = await bearerRequest(BACKEND_URL, '/api/session/login', idToken, {
        method: 'POST',
        body: JSON.stringify({ idToken }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        console.warn('[SSO] Backend odpowiedział błędem:', res.status, errData?.error || 'nieznany błąd');
        return { ok: false, status: res.status, error: errData?.error || 'Błąd backendu SSO' };
      }
      const data = await res.json();
      console.log('[SSO] Sesja SSO w backendzie ustanowiona pomyślnie.');
      return { ok: true, data };
    } catch (err) {
      console.warn('[SSO] Błąd połączenia z backendem SSO:', err.message);
      return { ok: false, error: err.message || 'Błąd połączenia z backendem SSO' };
    }
  },

  /** Wylogowuje globalnie (wszystkie aplikacje) – wywołuje backend global-logout z Bearer idToken. */
  async logout(getIdToken) {
    const token = await currentIdToken(getIdToken);
    try {
      if (token) await bearerRequest(BACKEND_URL, '/api/session/global-logout', token, { method: 'POST' });
    } catch {}
    try {
      if (token) await bearerRequest(BACKEND_URL, '/api/session/logout', token, { method: 'POST' });
    } catch {}
  },

  /** Wystawia Firebase Custom Token dla użytkownika z aktywną sesją SSO (opcjonalnie). */
  async customToken(idToken, projectId) {
    if (!BACKEND_URL || !idToken) return null;
    try {
      const res = await bearerRequest(BACKEND_URL, '/api/session/custom-token', idToken, {
        method: 'POST',
        body: JSON.stringify({ projectId }),
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },
};