import { useState, useEffect } from 'react'
import MapCanvas from '../components/MapCanvas'
import ChunkInspector from '../components/ChunkInspector'
import { apiService } from '../services/api'
import ErrorBanner from '../components/ErrorBanner'

export default function Dashboard() {
  const [gridData, setGridData] = useState(null)
  const [selectedChunk, setSelectedChunk] = useState(null)
  const [zoom, setZoom] = useState(1)
  const [showGrid, setShowGrid] = useState(true)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [lastSynced, setLastSynced] = useState(null)

  useEffect(() => {
    fetchGrid()
    const interval = setInterval(fetchGrid, 5000)
    return () => clearInterval(interval)
  }, [])

  const fetchGrid = async () => {
    try {
      const data = await apiService.getGrid()
      setGridData(data)
      setLastSynced(new Date())
      setError(null)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <div className="inline-block w-8 h-8 border-4 border-accent-orange border-t-transparent rounded-full animate-spin mb-4" />
          <p className="text-text-secondary">Loading live map...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex gap-6 h-full">
      <div className="flex-1 overflow-y-auto">
        {error && <ErrorBanner message={error} onClose={() => setError(null)} />}
        
        {gridData && (
          <MapCanvas
            gridData={gridData}
            selectedChunk={selectedChunk}
            onChunkSelect={(row, col) => setSelectedChunk({ row, col })}
            zoom={zoom}
            setZoom={setZoom}
            showGrid={showGrid}
            setShowGrid={setShowGrid}
          />
        )}
      </div>

      <ChunkInspector selectedChunk={selectedChunk} gridData={gridData} />
    </div>
  )
}