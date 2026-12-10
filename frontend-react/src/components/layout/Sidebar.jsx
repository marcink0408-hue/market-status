export default function Sidebar({ children }) {
  return (
    <div className="flex flex-col h-full">
      <header className="sidebar-header flex items-center justify-between gap-md px-sm py-md border-b border-border">
        <div className="flex items-center gap-sm">
          <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-green-400 flex items-center justify-center text-black font-black text-xl">
            M
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight">Market Status <span className="text-accent">·</span> Analiza 4H</h1>
            <p className="text-xs text-muted">Sygnały, formacje i statystyki rynku w jednym miejscu</p>
          </div>
        </div>
        <div className="flex items-center gap-sm flex-wrap">
          <span className="px-3 py-1.5 rounded-full border border-border bg-card text-xs text-muted">
            ● Ładowanie danych…
          </span>
          <button className="px-3 py-1.5 rounded-full border border-accent/50 bg-accent/10 text-accent text-xs hover:border-accent transition-colors">
            ↻ Odśwież
          </button>
        </div>
      </header>
      <div className="flex-1 overflow-y-auto p-md">{children}</div>
    </div>
  );
}