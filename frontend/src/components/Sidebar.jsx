const NAV_ITEMS = [
  { id: 'dashboard', label: 'Live Map' },
  { id: 'weather', label: 'Weather & Terrain' },
  { id: 'detection', label: 'AI Detection & Models' },
  { id: 'alerts', label: 'Alerts' },
  { id: 'benchmark', label: 'Benchmark' },
]

function NavIcon({ id, active }) {
  const stroke = active ? 'currentColor' : 'currentColor'
  if (id === 'dashboard') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6" />
        <line x1="8" y1="2" x2="8" y2="18" />
        <line x1="16" y1="6" x2="16" y2="22" />
      </svg>
    )
  }
  if (id === 'weather') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z" />
      </svg>
    )
  }
  if (id === 'detection') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2c.5 4-2 6-2 9a4 4 0 0 0 8 0c0-2.5-1.5-4.5-3-6.5.5 2.5-.5 4-2 4.5 0-3-1-5-1-7Z" />
      </svg>
    )
  }
  if (id === 'alerts') {
    return (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
        <path d="M13.73 21a2 2 0 0 1-3.46 0" />
      </svg>
    )
  }
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10" />
      <line x1="12" y1="20" x2="12" y2="4" />
      <line x1="6" y1="20" x2="6" y2="14" />
    </svg>
  )
}

export default function Sidebar({ activeTab, setActiveTab, activeAlertCount = 0 }) {
  return (
    <aside className="w-60 shrink-0 glass-surface border-r border-white/70 flex flex-col p-4 gap-5">
      <div className="px-1">
        <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-orange-700">
          FireWatch
        </p>
        <h1 className="text-lg font-extrabold tracking-tight text-slate-900">
          PHOENIX X
        </h1>
        <p className="text-[10.5px] text-slate-500 mt-0.5">
          64×64 Wildfire Intelligence
        </p>
      </div>

      <nav className="flex flex-col gap-1.5 flex-1">
        {NAV_ITEMS.map((item) => {
          const isActive = activeTab === item.id
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveTab(item.id)}
              className={`w-full flex items-center justify-between gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold transition-smooth text-left ${
                isActive
                  ? 'bg-gradient-to-r from-orange-600 to-amber-600 text-white shadow-[0_6px_16px_-6px_rgba(234,88,12,0.55)]'
                  : 'text-slate-700 hover:bg-white/70'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <NavIcon id={item.id} active={isActive} />
                <span>{item.label}</span>
              </span>
              {item.id === 'alerts' && activeAlertCount > 0 && (
                <span
                  className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold tabular-nums ${
                    isActive ? 'bg-white/25 text-white' : 'bg-red-500/15 text-red-700'
                  }`}
                >
                  {activeAlertCount}
                </span>
              )}
            </button>
          )
        })}
      </nav>

      <div className="glass-card rounded-2xl p-3 text-[10.5px] text-slate-600 space-y-1">
        <p className="font-semibold text-slate-800">System Status</p>
        <p>Grid: 64×64 (100 m/chunk)</p>
        <p>Step: 10 min intervals</p>
      </div>
    </aside>
  )
}
