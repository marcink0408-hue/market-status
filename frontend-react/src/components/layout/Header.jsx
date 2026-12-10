import { useAuth } from '../../context/AuthContext.jsx';

export default function Header({ demo }) {
  const { user, signOutUser } = useAuth();

  return (
    <header className="main-header">
      <div className="flex items-center gap-3">
        <div className="header-mark" aria-hidden="true">M</div>
      </div>
      <h1 className="main-title">
        MARCIN <span>–</span> MÓJ XTB
        {demo ? (
          <span className="text-error font-normal ml-2 tracking-normal whitespace-nowrap">· TRYB DEMO</span>
        ) : null}
      </h1>
      <div className="flex items-center gap-3">
        {user ? (
          <>
            <span className="text-xs text-muted">{user.displayName || user.email}</span>
            <button
              type="button"
              onClick={signOutUser}
              className="btn btn-outline btn-sm"
            >
              Wyloguj
            </button>
          </>
        ) : null}
      </div>
    </header>
  );
}
