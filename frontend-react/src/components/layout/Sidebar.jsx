export default function Sidebar({ children }) {
  return (
    <div className="flex flex-col h-full">
      <header className="app-sidebar flex flex-col z-10">
        <div className="sidebar-header px-sm py-sm border-b border-border">
          <div className="flex items-center gap-sm">
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center text-inverse font-black text-sm">M</div>
            <div>
              <div className="font-semibold text-sm text-primary">Market Status</div>
              <div className="text-xs text-muted">Sygnały · Formacje · Statystyki</div>
            </div>
          </div>
          <div className="flex items-center gap-sm flex-wrap ml-auto">
            <span className="px-3 py-1.5 rounded-full border border-border bg-sidebar-hover text-xs text-muted">
              ● Ładowanie danych…
            </span>
          </div>
        </div>
        <nav className="sidebar-nav">{children}</nav>
      </header>
      <div className="flex-1 overflow-y-auto p-md">{children}</div>
    </div>
  );
}