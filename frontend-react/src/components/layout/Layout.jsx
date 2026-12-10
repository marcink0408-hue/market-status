export default function Layout({ sidebar, main }) {
  return (
    <div className="app-shell flex flex-col h-screen overflow-hidden">
      <aside className="app-sidebar flex flex-col z-10">
        {sidebar}
      </aside>
      <div className="app-body">
        <main className="app-main overflow-y-auto">
          {main}
        </main>
      </div>
    </div>
  );
}