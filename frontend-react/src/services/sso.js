/**
 * Klient sesji SSO MARCIN PLATFORM (Market Status).
 * Komunikuje się z centralnym backendem sesji (@marcin-platform/sso-backend)
 * za pośrednictwem ciasteczka HttpOnly (credentials: include).
 *
 * Zmienna środowiskowa: VITE_SSO_BACKEND_URL (np. https://sso.marcin-platform.example)
 * Ustawiana w GitHub Secrets / .env. Nie przechowuje sekretów w kodzie.
 */
const BACKEND_URL = (import.meta.env.VITE_SSO_BACKEND_URL || '').replace(/\/$/, '');

export const ssoClient = {
  backendUrl: BACKEND_URL,
  configured: !!BACKEND_URL,

  async request(path, opts = {}) {
    if (!BACKEND_URL) {
      throw new Error('Backend SSO nie jest skonfigurowany (VITE_SSO_BACKEND_URL).');
    }
    const res = await fetch(BACKEND_URL + path, {
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
      ...opts,
    });
    return res;
  },

  async verify() {
    try {
      const res = await this.request('/api/session/verify', { method: 'GET' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async customToken() {
    try {
      const res = await this.request('/api/session/custom-token', { method: 'POST' });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  async logout() {
    try { await this.request('/api/session/logout', { method: 'POST' }); } catch {}
    try { await this.request('/api/session/global-logout', { method: 'POST' }); } catch {}
  },
};