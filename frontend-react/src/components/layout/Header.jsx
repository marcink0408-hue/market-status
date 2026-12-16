export default function Header({ demo, context }) {
  return (
    <header className="main-header">
      <div className="flex items-center gap-3">
        <div className="header-mark" aria-hidden="true">M</div>
      </div>
      <h1 className="main-title">
        MARCIN <span>–</span> MÓJ XTB
        {demo ? (
          <span className="text-red-400 font-normal ml-2 tracking-normal whitespace-nowrap">· TRYB DEMO</span>
        ) : null}
        {context ? (
          <span className="context-chip" aria-label="Wykres">
            <span aria-hidden="true">📊</span>{' '}
            <span>{context.interval}</span> <span>·</span> <span>{context.symbol}</span>
          </span>
        ) : null}
      </h1>
    </header>
  );
}
