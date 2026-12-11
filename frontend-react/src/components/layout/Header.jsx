import { useAuth } from '../../context/AuthContext.jsx';
import { LogOut } from 'lucide-react';

export default function Header({ demo }) {
  const { user, signOutUser } = useAuth();

  return (
    <header className="app-topbar">
      <div className="topbar-brand">
        <div className="brand-mark" style={{backgroundColor: 'var(--ms-color-primary)', color: '#0e0d0d'}}>M</div>
        <div>
          <div className="font-head font-bold text-sm text-primary">MARKET STATUS</div>
          <div className="text-xs text-muted">Analiza rynku · Sygnały · Workspace</div>
        </div>
      </div>
      <div className="topbar-actions">
        <span className="text-xs text-muted hidden sm:inline">{demo ? 'TRYB DEMO' : 'TRYB PRODUCTION'}</span>
        {user ? (
          <>
            <span className="text-sm text-muted hidden sm:inline">{user.displayName || user.email}</span>
            <button type="button" onClick={signOutUser} className="btn btn-outline btn-sm">
              <LogOut className="w-4 h-4 mr-xs" /> Wyloguj
            </button>
          </>
        ) : null}
      </div>
    </header>
  );
}
