import { useState, useEffect } from 'react'
import { apiService } from '../services/api'

export default function Header({ onRefresh, lastSynced }) {
  const [isLoading, setIsLoading] = useState(false)
  const [apiStatus, setApiStatus] = useState('checking')
  const [loadedModels, setLoadedModels] = useState([])

  useEffect(() => {
    checkApiStatus()
    fetchModels()
    const interval = setInterval(checkApiStatus, 10000)
    return () => clearInterval(interval)
  }, [])

  const checkApiStatus = async () => {
    try {
      const result = await apiService.healthCheck()
      setApiStatus(result.status === 'healthy' ? 'connected' : 'error')
    } catch {
      setApiStatus('error')
    }
  }

  const fetchModels = async () => {
    try {
      const result = await apiService.getModels()
      if (Array.isArray(result?.models)) {
        setLoadedModels(result.models)
      }
    } catch {
      // Keep quiet if backend is momentarily unavailable
    }
  }

  const handleRefresh = async () => {
    setIsLoading(true)
    try {
      await onRefresh()
      await fetchModels()
    } finally {
      setIsLoading(false)
    }
  }

  const statusTone =
    apiStatus === 'connected'
      ? { dot: 'bg-emerald-500', ring: 'bg-emerald-500/30', text: 'text-emerald-800', label: 'Live API' }
      : apiStatus === 'error'
        ? { dot: 'bg-red-500', ring: 'bg-red-500/30', text: 'text-red-700', label: 'Offline' }
        : { dot: 'bg-amber-400', ring: 'bg-amber-400/30', text: 'text-amber-800', label: 'Syncing' }

  return (
    <header className="glass-panel border-x-0 border-t-0 border-b border-white/75 px-5 sm:px-6 py-3 flex flex-wrap justify-between items-center gap-3 sticky top-0 z-30">
      <div className="flex items-center gap-3">
        <div className="relative w-10 h-10 rounded-2xl bg-gradient-to-br from-orange-500 via-orange-600 to-amber-600 flex items-center justify-center shadow-[0_8px_18px_-6px_rgba(234,88,12,0.55)] ring-1 ring-white/60">
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 2c1.5 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2-5 0 1.5 1 2.5 1.5 2.5C11 7 12 4.5 12 2z" />
          </svg>
        </div>
        <div className="leading-tight">
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold tracking-tight text-slate-900">FireWatch</h1>
            <span className="glass-control text-[10px] font-semibold uppercase tracking-[0.12em] px-2 py-0.5 rounded-full text-teal-800">
              Phoenix X
            </span>
          </div>
          <p className="text-[11px] text-slate-500">
            Ensemble Wildfire Telemetry &amp; Fireline Decision Support
          </p>
        </div>
      </div>

      {/* Center Frosted Spec Pills */}
      <div className="hidden xl:flex items-center gap-2 text-[11px] tabular-nums">
        <div className="glass-control px-2.5 py-1 rounded-full flex items-center gap-1.5 text-slate-700">
          <span className="w-1.5 h-1.5 rounded-full bg-teal-600" />
          <span className="font-medium">64×64 Grid</span>
          <span className="text-slate-400">· 100 m / cell</span>
        </div>
        <div className="glass-control px-2.5 py-1 rounded-full flex items-center gap-1.5 text-slate-700">
          <span className="w-1.5 h-1.5 rounded-full bg-orange-500" />
          <span className="font-medium">Model:</span>
          <span className="text-slate-600">
            {loadedModels.length > 0 ? loadedModels.join(', ') : 'awaiting'}
          </span>
        </div>
        <div className="glass-control px-2.5 py-1 rounded-full text-slate-600">
          10-min ticks · 24 MC trials
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:block text-right leading-tight">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-400 font-medium">
            Last Sync
          </p>
          <p className="text-xs font-semibold text-slate-700 tabular-nums">
            {lastSynced ? new Date(lastSynced).toLocaleTimeString() : '—'}
          </p>
        </div>

        <div className={`glass-control inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold ${statusTone.text}`}>
          <span className="relative flex h-2 w-2">
            <span className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${statusTone.ring}`} />
            <span className={`relative inline-flex rounded-full h-2 w-2 ${statusTone.dot}`} />
          </span>
          {statusTone.label}
        </div>

        <button
          onClick={handleRefresh}
          disabled={isLoading}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-slate-900/90 hover:bg-slate-900 text-white disabled:opacity-50 transition-smooth font-medium text-xs shadow-[0_6px_16px_-6px_rgba(15,23,42,0.5)] ring-1 ring-white/25"
        >
          {isLoading ? (
            <span className="inline-block w-3.5 h-3.5 border-2 border-white/80 border-t-transparent rounded-full animate-spin" />
          ) : (
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 12a9 9 0 1 1-2.64-6.36" />
              <polyline points="21 3 21 9 15 9" />
            </svg>
          )}
          Refresh
        </button>
      </div>
    </header>
  )
}
