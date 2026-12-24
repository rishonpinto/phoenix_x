import { useCallback, useEffect, useMemo, useState } from 'react'
import Sidebar from './components/Sidebar'
import MapCanvas from './components/MapCanvas'
import WeatherTab from './components/WeatherTab'
import AIDetectionTab from './components/AIDetectionTab'
import AlertsTab from './components/AlertsTab'
import BenchmarkTab from './components/BenchmarkTab'
import { apiService } from './services/api'

function normalizeAlerts(data) {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.alerts)) return data.alerts
  return []
}

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard')
  const [gridData, setGridData] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [selectedChunk, setSelectedChunk] = useState(null)
  const [zoom, setZoom] = useState(1.0)
  const [showGrid, setShowGrid] = useState(true)
  const [loadError, setLoadError] = useState(null)

  const loadInitialData = useCallback(async () => {
    setLoadError(null)
    try {
      const [gridRes, alertsRes] = await Promise.all([
        apiService.getGrid().catch(() => null),
        apiService.getAlerts().catch(() => ({ alerts: [] })),
      ])
      if (gridRes) setGridData(gridRes)
      setAlerts(normalizeAlerts(alertsRes))
    } catch (err) {
      setLoadError(err.message)
    }
  }, [])

  const refreshAlerts = useCallback(async () => {
    try {
      const res = await apiService.getAlerts()
      setAlerts(normalizeAlerts(res))
    } catch {
      // Keep current alerts list if fetch fails
    }
  }, [])

  useEffect(() => {
    loadInitialData()
  }, [loadInitialData])

  useEffect(() => {
    if (activeTab === 'alerts') {
      refreshAlerts()
    }
  }, [activeTab, refreshAlerts])

  const handleChunkSelect = useCallback((row, col) => {
    setSelectedChunk({ row, col })
  }, [])

  const handleIgnitionAlert = useCallback((entry) => {
    setAlerts((prev) => [entry, ...prev])
  }, [])

  const activeAlertCount = useMemo(
    () => alerts.filter((a) => String(a?.status || '').toLowerCase() === 'active').length,
    [alerts]
  )

  return (
    <div className="min-h-screen flex bg-slate-100 text-slate-900">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        activeAlertCount={activeAlertCount}
      />

      <main className="flex-1 min-w-0 p-4 sm:p-5 overflow-y-auto">
        {loadError && (
          <div className="mb-3 glass-danger rounded-xl px-4 py-2.5 text-xs text-red-900">
            {loadError}
          </div>
        )}

        {activeTab === 'dashboard' && (
          <MapCanvas
            gridData={gridData}
            selectedChunk={selectedChunk}
            onChunkSelect={handleChunkSelect}
            onIgnitionAlert={handleIgnitionAlert}
            zoom={zoom}
            setZoom={setZoom}
            showGrid={showGrid}
            setShowGrid={setShowGrid}
          />
        )}

        {activeTab === 'weather' && <WeatherTab />}

        {activeTab === 'detection' && <AIDetectionTab />}

        {activeTab === 'alerts' && (
          <AlertsTab
            alerts={alerts}
            onRefresh={refreshAlerts}
          />
        )}

        {activeTab === 'benchmark' && <BenchmarkTab />}
      </main>
    </div>
  )
}
