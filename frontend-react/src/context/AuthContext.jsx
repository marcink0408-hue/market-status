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
  const [authError, setAuthError] = useState(null);
  const [configError, setConfigError] = useState(hasFirebaseConfig ? null : 'Brak konfiguracji Firebase (zmienne środowiskowe VITE_FIREBASE_*). Skonfiguruj je w panelu GitHub Secrets lub .env.');

  useEffect(() => {
    if (!auth) {
      setLoading(false);
      return;
    }
    console.log('[Auth] Inicjalizacja nasłuchiwania stanu uwierzytelnienia Firebase');
    const unsub = onAuthStateChanged(auth, async (u) => {
      console.log('[Auth] onAuthStateChanged wywołane:', u ? `użytkownik: ${u.email}` : 'brak użytkownika (null)');
      setUser(u);
      if (u) {
        // Tylko właściciel konta może korzystać z aplikacji.
        // emailVerified to właściwość obiektu Firebase User (Web SDK, camelCase).
        // email_verified (snake_case) to nazwa claimu w Firebase ID tokenie (używana w backendzie).
        const normalizedEmail = String(u.email || '').trim().toLowerCase();
        const normalizedOwner = String(OWNER_EMAIL || '').trim().toLowerCase();
        if (normalizedEmail !== normalizedOwner) {
          console.warn('[Auth] Odmowa dostępu: e-mail nie jest właścicielem ekosystemu.');
          await signOut(auth);
          setIdToken(null);
          setAuthError('Brak uprawnień. Aplikacja jest dostępna tylko dla właściciela ekosystemu MARCIN PLATFORM.');
          setLoading(false);
          return;
        }
        if (u.emailVerified !== true) {
          console.warn('[Auth] Odmowa dostępu: e-mail nie jest zweryfikowany.');
          await signOut(auth);
          setIdToken(null);
          setAuthError('E-mail nie został zweryfikowany w koncie Google. Zweryfikuj adres e-mail i spróbuj ponownie.');
          setLoading(false);
          return;
        }
        try {
          const token = await u.getIdToken();
          setIdToken(token);
          console.log('[Auth] Pobrano Firebase ID token (długość:', token.length, ')');
        } catch (err) {
          console.error('[Auth] Błąd pobierania ID tokena:', err.message);
          setIdToken(null);
        }
      } else {
        setIdToken(null);
      }
      setLoading(false);
      setAuthError(null);
    });

    // SSO działa automatycznie przez Firebase Auth IndexedDB (ten sam origin,
    // ten sam projekt Firebase `marcin-dom`). Przy wejściu do każdej aplikacji
    // onAuthStateChanged przywraca sesję – nie ma potrzeby wywoływania backendu
    // ani ciasteczek cross-origin. Backend SSO jest używany wyłącznie do
    // globalnego wylogowania (revokeRefreshTokens we wszystkich projektach).
    return () => unsub();
  }, [auth]);

  const signInWithGoogle = async () => {
    if (!auth) {
      setAuthError('Firebase Auth nie jest skonfigurowany.');
      return;
    }
    setAuthError(null);
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: 'select_account' });
    try {
      console.log('[Auth] Rozpoczynanie logowania przez Google (signInWithPopup)');
      const result = await signInWithPopup(auth, provider);
      console.log('[Auth] signInWithPopup zakończone sukcesem dla:', result.user?.email);
      // Ustanów sesję SSO w backendzie (idToken) do globalnego wylogowania.
      try {
        const token = await auth.currentUser?.getIdToken();
        if (token) {
          console.log('[Auth] Wysyłanie ID tokena do backendu SSO');
          await ssoClient.loginWithIdToken(token);
          console.log('[Auth] Sesja SSO w backendzie ustanowiona');
        } else {
          console.warn('[Auth] Brak auth.currentUser po signInWithPopup — sesja SSO nie została ustanowiona.');
        }
      } catch (ssoErr) {
        console.warn('[Auth] Błąd ustanawiania sesji SSO w backendzie:', ssoErr.message);
        // Nie blokujemy logowania — sesja Firebase jest już aktywna.
      }
    } catch (err) {
      console.error('[Auth] Błąd logowania przez Google:', err.code, err.message);
      setAuthError('Nie udało się zalogować przez Google. Spróbuj ponownie.');
      throw err;
    }
  };

  const signOutUser = async () => {
    if (!auth) throw new Error('Firebase Auth nie jest skonfigurowany.');
    try { await ssoClient.logout(() => auth.currentUser?.getIdToken()); } catch {}
    await signOut(auth);
  };

  const value = { user, loading, idToken, signInWithGoogle, signOutUser, auth, configError, isConfigured: hasFirebaseConfig, authError };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

// Eksport dla użycia poza komponentami React (np. w głównym pliku wejściowym)
export { auth, signInWithPopup, GoogleAuthProvider, hasFirebaseConfig };