import { createContext, useContext, useState, useEffect } from 'react';
import {
  initializeApp,
  getApps,
} from 'firebase/app';
import {
  getAuth,
  GoogleAuthProvider,
  signInWithCustomToken,
  signInWithPopup,
  signOut,
  onAuthStateChanged,
} from 'firebase/auth';
import { ssoClient } from '../services/sso';

// Wspólna konfiguracja Firebase Auth dla całego ekosystemu MARCIN PLATFORM.
// Wszystkie aplikacje używają tego samego projektu Firebase do uwierzytelniania,
// aby ermöglichen wspólne SSO. Dane aplikacji restent w własnych bazach.
// Wartości muszą być ustawione w zmiennych środowiskowych (VITE_*) lub w pliku .env.
// Nie commitować prawdziwych kluczy do repozytorium.
const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

// Sprawdź czy konfiguracja jest obecna – jeśli nie, aplikacja pokazuje komunikat o błędzie konfiguracji
const hasFirebaseConfig = !!(firebaseConfig.apiKey && firebaseConfig.authDomain && firebaseConfig.projectId && firebaseConfig.appId);

const app = hasFirebaseConfig ? (getApps().length ? getApps()[0] : initializeApp(firebaseConfig)) : null;
const auth = hasFirebaseConfig ? getAuth(app) : null;

const AuthContext = createContext(null);

export function useAuth() {
  return useContext(AuthContext);
}

export function AuthProvider({ children }) {
  const OWNER_EMAIL = import.meta.env.VITE_OWNER_EMAIL || 'marcink0408@gmail.com';
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(hasFirebaseConfig);
  const [idToken, setIdToken] = useState(null);
  const [configError, setConfigError] = useState(hasFirebaseConfig ? null : 'Brak konfiguracji Firebase (zmienne środowiskowe VITE_FIREBASE_*). Skonfiguruj je w panelu GitHub Secrets lub .env.');

  useEffect(() => {
    if (!auth) {
      setLoading(false);
      return;
    }
    const unsub = onAuthStateChanged(auth, async (u) => {
      setUser(u);
      if (u) {
        // Tylko właściciel konta może korzystać z aplikacji.
        if (u.email !== OWNER_EMAIL) {
          await signOut(auth);
          setIdToken(null);
          setLoading(false);
          return;
        }
        try {
          const token = await u.getIdToken();
          setIdToken(token);
        } catch (err) {
          console.error('[Auth] Błąd pobierania ID tokena:', err);
          setIdToken(null);
        }
      } else {
        setIdToken(null);
      }
      setLoading(false);
    });

    async function bootstrapSso() {
      if (!auth || !ssoClient.configured) return;
      try {
        await ssoClient.csrfToken().catch(() => {});
        const session = await ssoClient.verify();
        if (session?.user) {
          const ct = await ssoClient.customToken();
          if (ct?.customToken) {
            await signInWithCustomToken(auth, ct.customToken);
          }
        }
      } catch (err) {
        console.warn('[Auth] Inicjalizacja sesji SSO pominięta:', err?.message || err);
      }
    }
    bootstrapSso();

    return () => unsub();
  }, [auth]);

  const signInWithGoogle = async () => {
    if (!auth) throw new Error('Firebase Auth nie jest skonfigurowany.');
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: 'select_account' });
    await signInWithPopup(auth, provider);
    // Ustanów sesję SSO w backendzie (idToken) do globalnego wylogowania.
    try {
      const token = await auth.currentUser?.getIdToken();
      if (token) await ssoClient.loginWithIdToken(token);
    } catch {}
  };

  const signOutUser = async () => {
    if (!auth) throw new Error('Firebase Auth nie jest skonfigurowany.');
    try { await ssoClient.logout(); } catch {}
    await signOut(auth);
  };

  const value = { user, loading, idToken, signInWithGoogle, signOutUser, auth, configError, isConfigured: hasFirebaseConfig };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

// Eksport dla użycia poza komponentami React (np. w głównym pliku wejściowym)
export { auth, signInWithPopup, GoogleAuthProvider, hasFirebaseConfig };