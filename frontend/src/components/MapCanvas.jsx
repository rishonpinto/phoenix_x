import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { apiService } from '../services/api'

const TERRAIN_META = {
  tree: { label: 'Trees', bg: '#a7d7a9', bar: 'bg-emerald-600' },
  wet_grass: { label: 'Wet Grass', bg: '#dcfce7', bar: 'bg-teal-500' },
  dry_grass: { label: 'Dry Grass', bg: '#fef08a', bar: 'bg-amber-500' },
  river: { label: 'River', bg: '#93c5fd', bar: 'bg-sky-500' },
  road: { label: 'Road', bg: '#cbd5e1', bar: 'bg-slate-400' },
  station: { label: 'Station', bg: '#dbeafe', bar: 'bg-rose-500' },
}

const TERRAIN_ALIASES = {
  water: 'river',
  grass: 'wet_grass',
}

const NON_BURNABLE = new Set(['river', 'road', 'station'])
const SECTOR_ROWS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

const WIND_LABELS = {
  E: 'From E (→ W)',
  W: 'From W (→ E)',
  N: 'From N (→ S)',
  S: 'From S (→ N)',
}

const WIND_PUSH_ANGLE = {
  E: 180,
  W: 0,
  N: 90,
  S: 270,
}

const DIR_ANGLE = {
  E: 0,
  SE: 45,
  S: 90,
  SW: 135,
  W: 180,
  NW: 225,
  N: 270,
  NE: 315,
}

const URGENCY_STYLES = {
  CRITICAL: 'bg-red-500/20 text-red-900 border-red-300/70',
  HIGH: 'bg-orange-500/20 text-orange-900 border-orange-300/70',
  MEDIUM: 'bg-amber-500/20 text-amber-900 border-amber-300/70',
  FALLBACK: 'bg-slate-300/70 text-slate-800 border-slate-400/60',
  MONITOR: 'bg-teal-500/18 text-teal-900 border-teal-300/70',
}

const ALERT_DOT = {
  critical: 'bg-red-600',
  high: 'bg-orange-500',
  medium: 'bg-amber-400',
  low: 'bg-teal-600',
}

function normalizeTerrain(raw) {
  if (typeof raw !== 'string') return 'wet_grass'
  const key = raw.trim().toLowerCase()
  return TERRAIN_ALIASES[key] || (TERRAIN_META[key] ? key : 'wet_grass')
}

function extractMatrix(gridData) {
  if (Array.isArray(gridData) && Array.isArray(gridData[0])) return gridData
  if (gridData && Array.isArray(gridData.grid) && Array.isArray(gridData.grid[0])) {
    return gridData.grid
  }
  return null
}

function getSectorCode(row, col, rows, cols) {
  const bandH = Math.max(1, Math.ceil(rows / 8))
  const bandW = Math.max(1, Math.ceil(cols / 8))
  return `${SECTOR_ROWS[Math.min(7, Math.floor(row / bandH))]}-${Math.min(7, Math.floor(col / bandW)) + 1}`
}

function riskFillColor(prob, isMcMode) {
  if (isMcMode) {
    if (prob >= 0.65) return 'rgba(194, 65, 12, 0.56)'
    if (prob >= 0.38) return 'rgba(234, 88, 12, 0.42)'
    if (prob >= 0.16) return 'rgba(251, 146, 60, 0.30)'
    return 'rgba(253, 186, 116, 0.16)'
  }
  if (prob >= 0.7) return 'rgba(220, 38, 38, 0.54)'
  if (prob >= 0.45) return 'rgba(234, 88, 12, 0.46)'
  if (prob >= 0.2) return 'rgba(250, 204, 21, 0.42)'
  return 'rgba(253, 224, 71, 0.26)'
}

function drawTerrainSymbol(ctx, terrain, x, y, s, matrix, row, col) {
  const cx = x + s / 2
  const cy = y + s / 2
  const lw = Math.max(0.75, s * 0.08)

  if (terrain === 'tree') {
    ctx.fillStyle = '#78350f'
    ctx.fillRect(cx - s * 0.08, cy + s * 0.14, s * 0.16, s * 0.2)
    ctx.fillStyle = '#166534'
    ctx.beginPath()
    ctx.moveTo(cx, cy - s * 0.34)
    ctx.lineTo(cx - s * 0.3, cy + s * 0.16)
    ctx.lineTo(cx + s * 0.3, cy + s * 0.16)
    ctx.closePath()
    ctx.fill()
    return
  }

  if (terrain === 'wet_grass') {
    ctx.strokeStyle = '#15803d'
    ctx.lineWidth = lw
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(cx - s * 0.08, cy + s * 0.26)
    ctx.quadraticCurveTo(cx - s * 0.24, cy + s * 0.02, cx - s * 0.28, cy - s * 0.18)
    ctx.moveTo(cx - s * 0.02, cy + s * 0.26)
    ctx.quadraticCurveTo(cx + s * 0.06, cy, cx + s * 0.14, cy - s * 0.22)
    ctx.stroke()
    ctx.fillStyle = '#0284c7'
    ctx.beginPath()
    ctx.arc(cx + s * 0.22, cy + s * 0.06, Math.max(0.9, s * 0.1), 0, Math.PI * 2)
    ctx.fill()
    return
  }

  if (terrain === 'dry_grass') {
    ctx.strokeStyle = '#b45309'
    ctx.lineWidth = lw
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(cx, cy + s * 0.26)
    ctx.lineTo(cx, cy - s * 0.26)
    ctx.moveTo(cx, cy + s * 0.26)
    ctx.lineTo(cx - s * 0.26, cy - s * 0.12)
    ctx.moveTo(cx, cy + s * 0.26)
    ctx.lineTo(cx + s * 0.26, cy - s * 0.12)
    ctx.stroke()
    return
  }

  if (terrain === 'river') {
    ctx.strokeStyle = '#1d4ed8'
    ctx.lineWidth = Math.max(0.8, s * 0.09)
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.moveTo(x + s * 0.14, cy)
    ctx.quadraticCurveTo(x + s * 0.32, cy - s * 0.22, cx, cy)
    ctx.quadraticCurveTo(x + s * 0.68, cy + s * 0.22, x + s * 0.86, cy)
    ctx.stroke()
    return
  }

  if (terrain === 'road') {
    const isRoad = (r, c) => normalizeTerrain(matrix[r]?.[c]?.terrain) === 'road'
    const hConn = isRoad(row, col - 1) || isRoad(row, col + 1)
    const vConn = isRoad(row - 1, col) || isRoad(row + 1, col)

    ctx.strokeStyle = '#f8fafc'
    ctx.lineWidth = Math.max(0.9, s * 0.11)
    ctx.lineCap = 'butt'
    ctx.beginPath()
    if (hConn || (!hConn && !vConn)) {
      ctx.moveTo(x + s * 0.16, cy)
      ctx.lineTo(x + s * 0.84, cy)
    }
    if (vConn) {
      ctx.moveTo(cx, y + s * 0.16)
      ctx.lineTo(cx, y + s * 0.84)
    }
    ctx.stroke()
    return
  }

  if (terrain === 'station') {
    const size = s * 0.56
    ctx.fillStyle = '#dc2626'
    ctx.fillRect(cx - size / 2, cy - size / 2, size, size)
    ctx.fillStyle = '#ffffff'
    const arm = size * 0.62
    const thick = Math.max(0.9, size * 0.24)
    ctx.fillRect(cx - arm / 2, cy - thick / 2, arm, thick)
    ctx.fillRect(cx - thick / 2, cy - arm / 2, thick, arm)
  }
}

function MiniSwatch({ type }) {
  if (type === 'fire') {
    return (
      <svg width="13" height="13" viewBox="0 0 24 24" className="rounded-[3px] border border-slate-900/15 shrink-0">
        <rect width="24" height="24" fill="#fef08a" />
        <circle cx="12" cy="12" r="7.5" fill="#dc2626" />
        <circle cx="12" cy="12" r="3.6" fill="#facc15" />
      </svg>
    )
  }
  if (type === 'new_fire') {
    return (
      <svg width="13" height="13" viewBox="0 0 24 24" className="rounded-[3px] border-2 border-amber-400 shrink-0">
        <rect width="24" height="24" fill="#dc2626" />
        <circle cx="12" cy="12" r="4.5" fill="#fef08a" />
      </svg>
    )
  }
  if (type === 'risk') {
    return (
      <svg width="13" height="13" viewBox="0 0 24 24" className="rounded-[3px] border border-orange-300 shrink-0">
        <rect width="24" height="24" fill="#ea580c" fillOpacity="0.48" />
      </svg>
    )
  }
  if (type === 'ai_target') {
    return (
      <svg width="13" height="13" viewBox="0 0 24 24" className="rounded-[3px] shrink-0">
        <rect width="24" height="24" rx="5" fill="#0f766e" />
        <text x="12" y="16" textAnchor="middle" fill="#ffffff" fontSize="13" fontWeight="700">1</text>
      </svg>
    )
  }
  if (type === 'burned') {
    return (
      <svg width="13" height="13" viewBox="0 0 24 24" className="rounded-[3px] border border-slate-400/60 shrink-0">
        <rect width="24" height="24" fill="#334155" />
        <path d="M6 6l12 12M18 6L6 18" stroke="#94a3b8" strokeWidth="2.2" strokeLinecap="round" />
      </svg>
    )
  }
  const bg = TERRAIN_META[type]?.bg || '#ffffff'
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" className="rounded-[3px] border border-slate-900/10 shrink-0">
      <rect width="24" height="24" fill={bg} />
      {type === 'tree' && (
        <>
          <rect x="10.2" y="15.2" width="3.6" height="4.8" fill="#78350f" />
          <polygon points="12,3.5 4.5,15.5 19.5,15.5" fill="#166534" />
        </>
      )}
      {type === 'wet_grass' && (
        <>
          <path d="M10 19 Q6 12 5 6.5 M11.5 19 Q13.5 12 15.5 6" stroke="#15803d" strokeWidth="2.5" fill="none" strokeLinecap="round" />
          <circle cx="18" cy="14" r="3" fill="#0284c7" />
        </>
      )}
      {type === 'dry_grass' && (
        <path d="M12 19 L12 5 M12 19 L5 9 M12 19 L19 9" stroke="#b45309" strokeWidth="2.4" strokeLinecap="round" />
      )}
      {type === 'river' && (
        <path d="M2.5 12 Q7.5 5 12 12 Q16.5 19 21.5 12" stroke="#1d4ed8" strokeWidth="2.6" fill="none" strokeLinecap="round" />
      )}
      {type === 'road' && (
        <line x1="3" y1="12" x2="21" y2="12" stroke="#f8fafc" strokeWidth="3.2" strokeDasharray="6 3" />
      )}
      {type === 'station' && (
        <>
          <rect x="4.5" y="4.5" width="15" height="15" fill="#dc2626" />
          <path d="M12 7.5V16.5M7.5 12H16.5" stroke="#ffffff" strokeWidth="2.6" />
        </>
      )}
    </svg>
  )
}

function CompassRoseHud({ wind, frontDirCode }) {
  const windDeg = WIND_PUSH_ANGLE[wind] ?? 180
  const frontDeg = DIR_ANGLE[frontDirCode]

  return (
    <div className="glass-hud pointer-events-none px-2.5 py-2 rounded-2xl flex items-center gap-2.5">
      <svg width="42" height="42" viewBox="0 0 48 48" className="shrink-0">
        <circle cx="24" cy="24" r="20" fill="rgba(255,255,255,0.45)" stroke="rgba(15,23,42,0.16)" strokeWidth="1" />
        <text x="24" y="10" textAnchor="middle" fontSize="7" fontWeight="700" fill="#0f172a">N</text>
        <text x="41" y="26.5" textAnchor="middle" fontSize="6.5" fontWeight="600" fill="#64748b">E</text>
        <text x="24" y="43" textAnchor="middle" fontSize="6.5" fontWeight="600" fill="#64748b">S</text>
        <text x="7" y="26.5" textAnchor="middle" fontSize="6.5" fontWeight="600" fill="#64748b">W</text>
        <g transform={`rotate(${windDeg} 24 24)`}>
          <line x1="14" y1="24" x2="34" y2="24" stroke="#0f766e" strokeWidth="2.2" strokeLinecap="round" />
          <polygon points="35,24 29,20.5 29,27.5" fill="#0f766e" />
        </g>
        {frontDeg !== undefined && (
          <g transform={`rotate(${frontDeg} 24 24)`}>
            <line x1="24" y1="24" x2="36" y2="24" stroke="#ea580c" strokeWidth="1.6" strokeDasharray="2 2" strokeLinecap="round" />
            <circle cx="36" cy="24" r="2" fill="#ea580c" />
          </g>
        )}
      </svg>
      <div className="leading-tight text-[10px] tabular-nums pr-0.5">
        <div className="flex items-center gap-1 font-semibold text-teal-800">
          <span className="w-2 h-0.5 bg-teal-700 rounded" />
          Wind from {wind}
        </div>
        <div className="flex items-center gap-1 font-medium text-orange-700 mt-1">
          <span className="w-2 h-2 rounded-full bg-orange-600" />
          {frontDirCode && frontDirCode !== 'CENTER' ? `Front → ${frontDirCode}` : 'Front stable'}
        </div>
      </div>
    </div>
  )
}

function SpreadFanChart({ data, currentStep, onSelectStep }) {
  if (!data || data.length < 2) return null

  const W = 620
  const H = 172
  const PAD = { top: 16, right: 18, bottom: 26, left: 42 }
  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom

  const maxY = Math.max(
    4,
    Math.ceil(Math.max(...data.map((d) => Math.max(d.p90_ha, d.baseline_ha, d.with_ai_ha))) * 1.15)
  )
  const maxStep = data.length - 1
  const xAt = (i) => PAD.left + (i / maxStep) * innerW
  const yAt = (v) => PAD.top + innerH - (v / maxY) * innerH

  const linePath = (key) =>
    data.map((d, i) => `${i === 0 ? 'M' : 'L'}${xAt(i).toFixed(1)},${yAt(d[key]).toFixed(1)}`).join(' ')

  const bandPath = [
    ...data.map((d, i) => `${i === 0 ? 'M' : 'L'}${xAt(i).toFixed(1)},${yAt(d.p90_ha).toFixed(1)}`),
    ...data
      .slice()
      .reverse()
      .map((d, i) => `L${xAt(maxStep - i).toFixed(1)},${yAt(d.p10_ha).toFixed(1)}`),
    'Z',
  ].join(' ')

  const yTicks = [0, 0.33, 0.66, 1].map((t) => Number((maxY * t).toFixed(0)))
  const safeIdx = Math.min(Math.max(0, currentStep), maxStep)
  const activePoint = data[safeIdx]

  const handleClick = (e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const relX = ((e.clientX - rect.left) / rect.width) * W
    const ratio = Math.max(0, Math.min(1, (relX - PAD.left) / innerW))
    onSelectStep(Math.round(ratio * maxStep))
  }

  return (
    <div className="glass-card rounded-2xl p-4 h-full flex flex-col justify-between">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div>
          <h4 className="text-xs font-semibold text-slate-900">
            Projected Affected Area Envelope (P10–P90)
          </h4>
          <p className="text-[10px] text-slate-500">
            Click anywhere on the curve to scrub the 10-minute map timeline
          </p>
        </div>
        <div className="flex items-center gap-3 text-[10px] text-slate-600">
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-[3px] bg-orange-500/20 border border-orange-400/40" />
            P10–P90
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-3 h-0.5 bg-orange-600 rounded" />
            Median P50
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-3 h-0.5 border-b-2 border-dashed border-teal-700" />
            Top-3 AI Line
          </span>
        </div>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-40 cursor-pointer select-none"
        onClick={handleClick}
      >
        <defs>
          <linearGradient id="phoenixConeGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="rgba(234, 88, 12, 0.24)" />
            <stop offset="100%" stopColor="rgba(234, 88, 12, 0.04)" />
          </linearGradient>
        </defs>

        {yTicks.map((tv) => (
          <g key={tv}>
            <line
              x1={PAD.left}
              y1={yAt(tv)}
              x2={W - PAD.right}
              y2={yAt(tv)}
              stroke="rgba(15, 23, 42, 0.08)"
              strokeDasharray={tv === 0 ? undefined : '3 3'}
            />
            <text
              x={PAD.left - 8}
              y={yAt(tv) + 3}
              textAnchor="end"
              fontSize="9.5"
              fill="#64748b"
            >
              {tv} ha
            </text>
          </g>
        ))}

        <path d={bandPath} fill="url(#phoenixConeGrad)" stroke="none" />
        <path d={linePath('baseline_ha')} fill="none" stroke="rgba(15, 23, 42, 0.22)" strokeWidth="1.2" strokeDasharray="2 3" />
        <path d={linePath('p50_ha')} fill="none" stroke="#ea580c" strokeWidth="2.3" strokeLinejoin="round" />
        <path d={linePath('with_ai_ha')} fill="none" stroke="#0f766e" strokeWidth="2.1" strokeDasharray="5 4" strokeLinejoin="round" />

        <line
          x1={xAt(safeIdx)}
          y1={PAD.top}
          x2={xAt(safeIdx)}
          y2={H - PAD.bottom}
          stroke="rgba(15, 23, 42, 0.35)"
          strokeWidth="1"
          strokeDasharray="3 2"
        />
        <circle cx={xAt(safeIdx)} cy={yAt(activePoint.p50_ha)} r="4.2" fill="#ea580c" stroke="#ffffff" strokeWidth="1.6" />
        <circle cx={xAt(safeIdx)} cy={yAt(activePoint.with_ai_ha)} r="3.8" fill="#0f766e" stroke="#ffffff" strokeWidth="1.6" />

        {data.map((d, i) => {
          const show = i === 0 || i === maxStep || i % Math.max(2, Math.floor(maxStep / 4)) === 0
          if (!show) return null
          return (
            <text
              key={d.minute}
              x={xAt(i)}
              y={H - 8}
              textAnchor={i === 0 ? 'start' : i === maxStep ? 'end' : 'middle'}
              fontSize="9.5"
              fill="#64748b"
            >
              +{d.minute}m
            </text>
          )
        })}
      </svg>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t glass-divider text-[10.5px] text-slate-600 tabular-nums">
        <span>
          At <strong>T+{activePoint.minute}m</strong>: P10 <strong>{activePoint.p10_ha} ha</strong> · P50{' '}
          <strong>{activePoint.p50_ha} ha</strong> · P90 <strong>{activePoint.p90_ha} ha</strong>
        </span>
        <span className="text-teal-800 font-semibold">
          Optimal line saves ~{Math.max(0, activePoint.baseline_ha - activePoint.with_ai_ha).toFixed(2)} ha
        </span>
      </div>
    </div>
  )
}

export default function MapCanvas({
  gridData,
  selectedChunk,
  onChunkSelect,
  onIgnitionAlert,
  zoom,
  setZoom,
  showGrid,
  setShowGrid,
}) {
  const canvasRef = useRef(null)
  const aiPanelRef = useRef(null)
  const dragRef = useRef({ active: false, moved: false, lastX: 0, lastY: 0 })
  const hasAutoFittedRef = useRef(false)
  const hasAutoRunRef = useRef(false)
  const zoomRef = useRef(zoom)
  const panRef = useRef({ x: 0, y: 0 })

  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 })
  const [canvasSize, setCanvasSize] = useState({ width: 0, height: 0 })
  const [hoveredChunk, setHoveredChunk] = useState(null)
  const [isFullscreen, setIsFullscreen] = useState(false)

  const [wind, setWind] = useState('E')
  const [rateKmh, setRateKmh] = useState(3.0)
  const [moisturePct, setMoisturePct] = useState(8)
  const [slopeDeg, setSlopeDeg] = useState(12)
  const [horizonSteps, setHorizonSteps] = useState(12)
  const [showRisk, setShowRisk] = useState(true)
  const [showMcCone, setShowMcCone] = useState(true)
  const [showEta, setShowEta] = useState(true)
  const [showAiPlan, setShowAiPlan] = useState(true)
  const [showContours, setShowContours] = useState(true)
  const [clickMode, setClickMode] = useState('inspect')
  const [customSeeds, setCustomSeeds] = useState(null)
  const [focusedRecRank, setFocusedRecRank] = useState(1)

  const [deckView, setDeckView] = useState('all')
  const [recFilter, setRecFilter] = useState('all')
  const [copiedBrief, setCopiedBrief] = useState(false)

  const [timeline, setTimeline] = useState(null)
  const [currentStep, setCurrentStep] = useState(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [predicting, setPredicting] = useState(false)
  const [predictError, setPredictError] = useState(null)
  const [notice, setNotice] = useState(null)

  const matrix = useMemo(() => extractMatrix(gridData), [gridData])
  const GRID_ROWS = matrix ? matrix.length : 64
  const GRID_COLS = matrix ? matrix[0]?.length || 64 : 64
  const cellSizeMeters =
    typeof gridData?.cell_size_meters === 'number' && gridData.cell_size_meters > 0
      ? gridData.cell_size_meters
      : 100
  const CHUNK_SIZE = 14

  useEffect(() => {
    zoomRef.current = zoom
  }, [zoom])

  useEffect(() => {
    panRef.current = panOffset
  }, [panOffset])

  const gridMeta = useMemo(() => {
    if (!matrix) return { minElev: 0, maxElev: 1, stationIds: new Map() }
    let minElev = Infinity
    let maxElev = -Infinity
    const stationIds = new Map()
    let sIdx = 1
    for (let r = 0; r < matrix.length; r++) {
      const rowArr = matrix[r]
      if (!rowArr) continue
      for (let c = 0; c < rowArr.length; c++) {
        const cell = rowArr[c]
        if (!cell) continue
        if (typeof cell.elevation === 'number' && Number.isFinite(cell.elevation)) {
          if (cell.elevation < minElev) minElev = cell.elevation
          if (cell.elevation > maxElev) maxElev = cell.elevation
        }
        if (normalizeTerrain(cell.terrain) === 'station') {
          stationIds.set(`${r},${c}`, `S${sIdx++}`)
        }
      }
    }
    if (!Number.isFinite(minElev)) {
      minElev = 0
      maxElev = 1
    }
    return { minElev, maxElev: maxElev === minElev ? minElev + 1 : maxElev, stationIds }
  }, [matrix])

  const activeFrame = timeline?.steps?.[currentStep] || null
  const frameLookup = useMemo(() => {
    if (!activeFrame) return null
    const burningSet = new Set(activeFrame.burning.map(([r, c]) => `${r},${c}`))
    const newSet = new Set(activeFrame.newly_ignited.map(([r, c]) => `${r},${c}`))
    const burnedSet = new Set(activeFrame.burned.map(([r, c]) => `${r},${c}`))
    const riskMap = new Map()
    for (const entry of activeFrame.risk || []) {
      const [r, c, stepP, cumP, mcP = 0] = entry
      riskMap.set(`${r},${c}`, { stepP, cumP, mcP })
    }
    return { burningSet, newSet, burnedSet, riskMap }
  }, [activeFrame])

  const etaLookup = useMemo(() => {
    const map = new Map()
    for (const entry of timeline?.eta_list || []) {
      const [r, c, etaMin, prob, mcProb = 0] = entry
      map.set(`${r},${c}`, { etaMin, prob, mcProb })
    }
    return map
  }, [timeline])

  const aiRecs = timeline?.ai_recommendations || []
  const topAiMarkers = useMemo(() => {
    const map = new Map()
    for (const rec of aiRecs.slice(0, 5)) {
      map.set(`${rec.row},${rec.col}`, rec)
    }
    return map
  }, [aiRecs])

  const focusedRec = useMemo(() => {
    if (!aiRecs.length) return null
    return aiRecs.find((r) => r.rank === focusedRecRank) || aiRecs[0]
  }, [aiRecs, focusedRecRank])

  const opsMetrics = useMemo(() => {
    if (!matrix || !activeFrame) return null
    const burningSet = frameLookup?.burningSet || new Set()
    let exposedEdges = 0
    for (const [r, c] of activeFrame.burning) {
      for (const [dr, dc] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) {
        const nr = r + dr
        const nc = c + dc
        if (nr < 0 || nr >= GRID_ROWS || nc < 0 || nc >= GRID_COLS) continue
        if (!burningSet.has(`${nr},${nc}`) && !frameLookup?.burnedSet?.has(`${nr},${nc}`)) {
          const tk = normalizeTerrain(matrix[nr]?.[nc]?.terrain)
          if (!NON_BURNABLE.has(tk)) exposedEdges++
        }
      }
    }
    const perimeterM = exposedEdges * cellSizeMeters

    const affectedCounts = { tree: 0, dry_grass: 0, wet_grass: 0 }
    for (const [r, c] of [...activeFrame.burning, ...activeFrame.burned]) {
      const tk = normalizeTerrain(matrix[r]?.[c]?.terrain)
      if (affectedCounts[tk] !== undefined) affectedCounts[tk]++
    }
    const affectedTotal = Object.values(affectedCounts).reduce((a, b) => a + b, 0)

    const threatCounts = { tree: 0, dry_grass: 0, wet_grass: 0 }
    let highMcCount = 0
    for (const entry of timeline?.eta_list || []) {
      const [r, c, , , mcProb = 0] = entry
      const tk = normalizeTerrain(matrix[r]?.[c]?.terrain)
      if (threatCounts[tk] !== undefined) threatCounts[tk]++
      if (mcProb >= 0.5) highMcCount++
    }
    const threatTotal = Object.values(threatCounts).reduce((a, b) => a + b, 0)

    const optimalRecs = aiRecs.filter((r) => r.optimal_plan)
    const crewsRequired = optimalRecs.reduce((acc, r) => acc + (r.crews_needed || 1), 0)
    const dominantFuelEntry = Object.entries(threatCounts).sort((a, b) => b[1] - a[1])[0]
    const dominantFuel =
      dominantFuelEntry && dominantFuelEntry[1] > 0
        ? TERRAIN_META[dominantFuelEntry[0]]?.label
        : 'None'

    return {
      perimeterM,
      affectedCounts,
      affectedTotal,
      threatCounts,
      threatTotal,
      highMcCount,
      crewsRequired,
      optimalCount: optimalRecs.length,
      dominantFuel,
    }
  }, [matrix, activeFrame, frameLookup, timeline, aiRecs, GRID_ROWS, GRID_COLS, cellSizeMeters])

  const fitMap = useCallback(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const rect = canvas.getBoundingClientRect()
    if (!rect.width || !rect.height) return

    const fitZoom = Math.max(
      0.5,
      Math.min(
        2.5,
        Math.min((rect.width - 24) / (GRID_COLS * CHUNK_SIZE), (rect.height - 24) / (GRID_ROWS * CHUNK_SIZE))
      )
    )
    const roundedZoom = Number(fitZoom.toFixed(2))
    const mapW = GRID_COLS * CHUNK_SIZE * roundedZoom
    const mapH = GRID_ROWS * CHUNK_SIZE * roundedZoom
    const nextPan = {
      x: Math.round((rect.width - mapW) / 2),
      y: Math.round((rect.height - mapH) / 2),
    }
    zoomRef.current = roundedZoom
    panRef.current = nextPan
    setZoom(roundedZoom)
    setPanOffset(nextPan)
  }, [GRID_COLS, GRID_ROWS, setZoom])

  const focusOnChunk = useCallback(
    (row, col, recRank = null) => {
      if (recRank !== null) setFocusedRecRank(recRank)
      onChunkSelect(row, col)
      const canvas = canvasRef.current
      if (!canvas) return
      const rect = canvas.getBoundingClientRect()
      if (!rect.width || !rect.height) return
      const nextZoom = Math.max(zoomRef.current, 1.55)
      const s = CHUNK_SIZE * nextZoom
      const nextPan = {
        x: Math.round(rect.width / 2 - (col + 0.5) * s),
        y: Math.round(rect.height / 2 - (row + 0.5) * s),
      }
      zoomRef.current = nextZoom
      panRef.current = nextPan
      setZoom(nextZoom)
      setPanOffset(nextPan)
    },
    [onChunkSelect, setZoom]
  )

  const runPrediction = useCallback(
    async (overrideSeeds = undefined) => {
      if (!matrix) return
      setPredicting(true)
      setPredictError(null)
      setNotice(null)
      setIsPlaying(false)

      const seedsToUse = overrideSeeds !== undefined ? overrideSeeds : customSeeds
      const payload = {
        wind,
        rate_kmh: Number(rateKmh),
        moisture_pct: Number(moisturePct),
        slope_deg: Number(slopeDeg),
        step_minutes: 10,
        steps: Number(horizonSteps),
        threshold: 0.45,
        mc_trials: 24,
      }
      if (seedsToUse !== null) {
        payload.burning = Array.from(seedsToUse).map((key) => {
          const [r, c] = key.split(',').map(Number)
          return [r, c]
        })
      }

      try {
        const res = await apiService.runSpreadTimeline(payload)
        setTimeline(res)
        setCurrentStep(0)
        setFocusedRecRank(1)
        if ((res.steps?.[0]?.stats?.burning_count || 0) === 0) {
          setNotice('No active fires set. Switch to Ignite mode and click any burnable chunk.')
        }
      } catch (err) {
        setPredictError(err.message)
      } finally {
        setPredicting(false)
      }
    },
    [matrix, customSeeds, wind, rateKmh, moisturePct, slopeDeg, horizonSteps]
  )

  const toggleSeedChunk = useCallback(
    (row, col) => {
      if (!matrix) return
      const terrain = normalizeTerrain(matrix[row]?.[col]?.terrain)
      if (NON_BURNABLE.has(terrain)) {
        setNotice(`${TERRAIN_META[terrain].label} cannot be ignited (firebreak).`)
        return
      }
      const seedKey = `${row},${col}`
      const baseSeeds =
        customSeeds !== null
          ? new Set(customSeeds)
          : new Set(
              matrix.flatMap((rowArr, r) =>
                rowArr
                  .map((c, colIdx) => (c?.fire === 1 ? `${r},${colIdx}` : null))
                  .filter(Boolean)
              )
            )
      const igniting = !baseSeeds.has(seedKey)
      if (igniting) baseSeeds.add(seedKey)
      else baseSeeds.delete(seedKey)

      setCustomSeeds(baseSeeds)
      setTimeline(null)
      setIsPlaying(false)
      onChunkSelect(row, col)

      if (igniting) {
        const sector = getSectorCode(row, col, GRID_ROWS, GRID_COLS)
        const alertEntry = {
          id: `IGN-${row}-${col}-${Date.now()}`,
          title: `Chunk Ignited: R${row}, C${col}`,
          severity: 'High',
          status: 'Active',
          location: `Sector ${sector} (R${row}, C${col})`,
          timestamp: new Date().toLocaleString(),
          message: `Manual ignition on ${TERRAIN_META[terrain]?.label || terrain} chunk. Run Predict to forecast spread.`,
        }
        setNotice(`Ignited R${row}, C${col} — alert sent to Alerts tab. Click Predict to forecast.`)
        apiService.createAlert(alertEntry).catch(() => {})
        onIgnitionAlert?.(alertEntry)
      } else {
        setNotice(`Removed fire seed at R${row}, C${col} — click Predict to recompute.`)
      }
    },
    [matrix, customSeeds, onChunkSelect, onIgnitionAlert, GRID_ROWS, GRID_COLS]
  )

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const updateSize = () => {
      const rect = canvas.getBoundingClientRect()
      setCanvasSize({ width: Math.floor(rect.width), height: Math.floor(rect.height) })
    }
    updateSize()
    const observer = new ResizeObserver(updateSize)
    observer.observe(canvas)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (matrix && canvasSize.width > 0 && canvasSize.height > 0 && !hasAutoFittedRef.current) {
      hasAutoFittedRef.current = true
      fitMap()
    }
  }, [matrix, canvasSize.width, canvasSize.height, fitMap])

  useEffect(() => {
    if (matrix && !hasAutoRunRef.current) {
      hasAutoRunRef.current = true
      runPrediction(null)
    }
  }, [matrix, runPrediction])

  useEffect(() => {
    const timer = setTimeout(fitMap, 40)
    return () => clearTimeout(timer)
  }, [isFullscreen, fitMap])

  useEffect(() => {
    if (!isFullscreen) return
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setIsFullscreen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [isFullscreen])

  useEffect(() => {
    if (!isPlaying || !timeline?.steps?.length) return
    const timer = setInterval(() => {
      setCurrentStep((prev) => {
        if (prev + 1 >= timeline.steps.length) {
          setIsPlaying(false)
          return prev
        }
        return prev + 1
      })
    }, 750)
    return () => clearInterval(timer)
  }, [isPlaying, timeline])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const onWheel = (e) => {
      e.preventDefault()
      const rect = canvas.getBoundingClientRect()
      const mx = e.clientX - rect.left
      const my = e.clientY - rect.top
      const oldZoom = zoomRef.current
      const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15
      const nextZoom = Number(Math.max(0.5, Math.min(3.5, oldZoom * factor)).toFixed(2))
      if (nextZoom === oldZoom) return
      const ratio = nextZoom / oldZoom
      const oldPan = panRef.current
      const nextPan = {
        x: Math.round(mx - (mx - oldPan.x) * ratio),
        y: Math.round(my - (my - oldPan.y) * ratio),
      }
      zoomRef.current = nextZoom
      panRef.current = nextPan
      setZoom(nextZoom)
      setPanOffset(nextPan)
    }
    canvas.addEventListener('wheel', onWheel, { passive: false })
    return () => canvas.removeEventListener('wheel', onWheel)
  }, [setZoom])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !canvasSize.width || !canvasSize.height) return

    const dpr = window.devicePixelRatio || 1
    canvas.width = Math.floor(canvasSize.width * dpr)
    canvas.height = Math.floor(canvasSize.height * dpr)

    const ctx = canvas.getContext('2d')
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, canvasSize.width, canvasSize.height)

    if (!matrix) {
      ctx.fillStyle = '#475569'
      ctx.font = '13px system-ui, -apple-system, sans-serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(
        'No terrain grid loaded from /api/grid. Run generate_map.py and click Refresh.',
        canvasSize.width / 2,
        canvasSize.height / 2
      )
      return
    }

    const s = CHUNK_SIZE * zoom
    const drawSymbols = s >= 6.5
    const elevRange = gridMeta.maxElev - gridMeta.minElev

    for (let row = 0; row < GRID_ROWS; row++) {
      const rowData = matrix[row]
      if (!rowData) continue
      const y = row * s + panOffset.y
      if (y + s < 0 || y > canvasSize.height) continue

      for (let col = 0; col < GRID_COLS; col++) {
        const x = col * s + panOffset.x
        if (x + s < 0 || x > canvasSize.width) continue

        const cell = rowData[col]
        if (!cell) continue

        const key = `${row},${col}`
        const terrain = normalizeTerrain(cell.terrain)

        ctx.fillStyle = TERRAIN_META[terrain].bg
        ctx.fillRect(x, y, s + 0.3, s + 0.3)

        if (showContours && typeof cell.elevation === 'number') {
          const norm = (cell.elevation - gridMeta.minElev) / elevRange
          if (norm > 0.52) {
            ctx.fillStyle = `rgba(255, 255, 255, ${((norm - 0.52) * 0.24).toFixed(3)})`
            ctx.fillRect(x, y, s + 0.3, s + 0.3)
          } else if (norm < 0.45) {
            ctx.fillStyle = `rgba(15, 23, 42, ${((0.45 - norm) * 0.14).toFixed(3)})`
            ctx.fillRect(x, y, s + 0.3, s + 0.3)
          }
        }

        if (drawSymbols) {
          drawTerrainSymbol(ctx, terrain, x, y, s, matrix, row, col)
        }

        let isBurning = false
        let isNew = false
        let isBurned = false
        let riskInfo = null

        if (frameLookup) {
          isBurning = frameLookup.burningSet.has(key)
          isNew = frameLookup.newSet.has(key)
          isBurned = frameLookup.burnedSet.has(key)
          riskInfo = showRisk ? frameLookup.riskMap.get(key) || null : null
        } else {
          isBurning = customSeeds ? customSeeds.has(key) : cell.fire === 1
          isBurned = !isBurning && cell.fire === 2
        }

        if (riskInfo && !isBurning && !isBurned) {
          const val = showMcCone && riskInfo.mcP > 0 ? riskInfo.mcP : riskInfo.cumP
          if (val > 0.04) {
            ctx.fillStyle = riskFillColor(val, showMcCone && riskInfo.mcP > 0)
            ctx.fillRect(x, y, s + 0.3, s + 0.3)
          }
        }

        if (isBurned) {
          ctx.fillStyle = 'rgba(30, 41, 59, 0.80)'
          ctx.fillRect(x, y, s + 0.3, s + 0.3)
          if (drawSymbols) {
            ctx.strokeStyle = '#94a3b8'
            ctx.lineWidth = Math.max(0.7, s * 0.08)
            ctx.beginPath()
            ctx.moveTo(x + s * 0.26, y + s * 0.26)
            ctx.lineTo(x + s * 0.74, y + s * 0.74)
            ctx.moveTo(x + s * 0.74, y + s * 0.26)
            ctx.lineTo(x + s * 0.26, y + s * 0.74)
            ctx.stroke()
          }
        } else if (isBurning) {
          const glow = ctx.createRadialGradient(
            x + s / 2,
            y + s / 2,
            s * 0.15,
            x + s / 2,
            y + s / 2,
            s * 0.78
          )
          glow.addColorStop(0, isNew ? 'rgba(250, 204, 21, 0.55)' : 'rgba(234, 88, 12, 0.4)')
          glow.addColorStop(1, 'rgba(234, 88, 12, 0)')
          ctx.fillStyle = glow
          ctx.fillRect(x - s * 0.3, y - s * 0.3, s * 1.6, s * 1.6)

          ctx.fillStyle = 'rgba(220, 38, 38, 0.9)'
          ctx.beginPath()
          ctx.arc(x + s / 2, y + s / 2, s * 0.39, 0, Math.PI * 2)
          ctx.fill()
          ctx.fillStyle = isNew ? '#fef08a' : 'rgba(250, 204, 21, 0.94)'
          ctx.beginPath()
          ctx.arc(x + s / 2, y + s / 2, s * 0.19, 0, Math.PI * 2)
          ctx.fill()
          if (isNew) {
            ctx.strokeStyle = '#fde047'
            ctx.lineWidth = Math.max(1.2, s * 0.14)
            ctx.strokeRect(x + 0.5, y + 0.5, s - 1, s - 1)
          }
        }

        if (terrain === 'station' && s >= 12) {
          const stLabel = gridMeta.stationIds.get(key)
          if (stLabel) {
            ctx.fillStyle = '#0f172a'
            ctx.font = `700 ${Math.min(10, Math.max(8, Math.floor(s * 0.36)))}px system-ui, sans-serif`
            ctx.textAlign = 'center'
            ctx.textBaseline = 'bottom'
            ctx.fillText(stLabel, x + s / 2, y - 2)
          }
        }

        if (showEta && !isBurning && !isBurned && s >= 19) {
          const etaInfo = etaLookup.get(key)
          if (etaInfo) {
            ctx.fillStyle = 'rgba(15, 23, 42, 0.9)'
            ctx.font = `700 ${Math.min(10, Math.floor(s * 0.34))}px system-ui, sans-serif`
            ctx.textAlign = 'center'
            ctx.textBaseline = 'middle'
            ctx.fillText(`${etaInfo.etaMin}m`, x + s / 2, y + s / 2)
          } else if (riskInfo && s >= 26) {
            const pct = Math.round((showMcCone && riskInfo.mcP > 0 ? riskInfo.mcP : riskInfo.cumP) * 100)
            if (pct >= 8) {
              ctx.fillStyle = '#0f172a'
              ctx.font = `600 ${Math.min(9, Math.floor(s * 0.28))}px system-ui, sans-serif`
              ctx.textAlign = 'center'
              ctx.textBaseline = 'middle'
              ctx.fillText(`${pct}%`, x + s / 2, y + s / 2)
            }
          }
        }

        if (showGrid) {
          ctx.strokeStyle = 'rgba(15, 23, 42, 0.11)'
          ctx.lineWidth = 0.5
          ctx.strokeRect(x, y, s, s)
        }

        if (selectedChunk && selectedChunk.row === row && selectedChunk.col === col) {
          ctx.strokeStyle = '#0f172a'
          ctx.lineWidth = 2.6
          ctx.strokeRect(x + 0.5, y + 0.5, s - 1, s - 1)
        }
      }
    }

    if (showGrid) {
      ctx.save()
      ctx.strokeStyle = 'rgba(15, 23, 42, 0.22)'
      ctx.lineWidth = 0.9
      for (let r = 8; r < GRID_ROWS; r += 8) {
        const ly = r * s + panOffset.y
        ctx.beginPath()
        ctx.moveTo(panOffset.x, ly)
        ctx.lineTo(panOffset.x + GRID_COLS * s, ly)
        ctx.stroke()
      }
      for (let c = 8; c < GRID_COLS; c += 8) {
        const lx = c * s + panOffset.x
        ctx.beginPath()
        ctx.moveTo(lx, panOffset.y)
        ctx.lineTo(lx, panOffset.y + GRID_ROWS * s)
        ctx.stroke()
      }
      ctx.restore()
    }

    ctx.strokeStyle = 'rgba(15, 23, 42, 0.34)'
    ctx.lineWidth = 1.2
    ctx.strokeRect(panOffset.x, panOffset.y, GRID_COLS * s, GRID_ROWS * s)

    if (showAiPlan && aiRecs.length > 0) {
      const route = focusedRec?.nearest_station?.route_path
      if (Array.isArray(route) && route.length >= 2) {
        ctx.save()
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.85)'
        ctx.lineWidth = 4.6
        ctx.lineCap = 'round'
        ctx.lineJoin = 'round'
        ctx.beginPath()
        route.forEach(([rr, cc], idx) => {
          const px = (cc + 0.5) * s + panOffset.x
          const py = (rr + 0.5) * s + panOffset.y
          if (idx === 0) ctx.moveTo(px, py)
          else ctx.lineTo(px, py)
        })
        ctx.stroke()

        ctx.strokeStyle = '#0f766e'
        ctx.lineWidth = 2.3
        ctx.setLineDash([6, 4])
        ctx.stroke()

        const [sr, sc] = route[0]
        const sx = (sc + 0.5) * s + panOffset.x
        const sy = (sr + 0.5) * s + panOffset.y
        ctx.setLineDash([])
        ctx.fillStyle = '#0f766e'
        ctx.beginPath()
        ctx.arc(sx, sy, 4.8, 0, Math.PI * 2)
        ctx.fill()
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 1.6
        ctx.stroke()
        ctx.restore()
      }

      for (const rec of aiRecs.slice(0, 5)) {
        const cx = (rec.col + 0.5) * s + panOffset.x
        const cy = (rec.row + 0.5) * s + panOffset.y
        if (cx < -20 || cx > canvasSize.width + 20 || cy < -20 || cy > canvasSize.height + 20) {
          continue
        }
        const isFocused = focusedRec?.rank === rec.rank
        const badgeR = Math.max(8, Math.min(13, s * 0.45))

        ctx.strokeStyle = isFocused ? '#115e59' : '#0f766e'
        ctx.lineWidth = isFocused ? 2.6 : 1.6
        ctx.strokeRect(rec.col * s + panOffset.x, rec.row * s + panOffset.y, s, s)

        ctx.fillStyle = rec.optimal_plan ? (isFocused ? '#115e59' : '#0f766e') : '#475569'
        ctx.beginPath()
        ctx.arc(cx, cy, badgeR, 0, Math.PI * 2)
        ctx.fill()
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 1.6
        ctx.stroke()

        ctx.fillStyle = '#ffffff'
        ctx.font = `700 ${Math.max(9, Math.round(badgeR * 1.1))}px system-ui, sans-serif`
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.fillText(`${rec.rank}`, cx, cy + 0.5)
      }
    }
  }, [
    matrix,
    gridMeta,
    canvasSize,
    zoom,
    showGrid,
    showContours,
    panOffset,
    selectedChunk,
    GRID_ROWS,
    GRID_COLS,
    frameLookup,
    etaLookup,
    showRisk,
    showMcCone,
    showEta,
    showAiPlan,
    aiRecs,
    focusedRec,
    customSeeds,
  ])

  const getChunkAtPointer = (e) => {
    const canvas = canvasRef.current
    if (!canvas || !matrix) return null
    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const s = CHUNK_SIZE * zoom
    const col = Math.floor((x - panOffset.x) / s)
    const row = Math.floor((y - panOffset.y) / s)
    if (row >= 0 && row < GRID_ROWS && col >= 0 && col < GRID_COLS) {
      return { row, col }
    }
    return null
  }

  const handleMouseDown = (e) => {
    dragRef.current = { active: true, moved: false, lastX: e.clientX, lastY: e.clientY }
  }

  const handleMouseMove = (e) => {
    if (dragRef.current.active) {
      const dx = e.clientX - dragRef.current.lastX
      const dy = e.clientY - dragRef.current.lastY
      if (Math.abs(dx) > 2 || Math.abs(dy) > 2) dragRef.current.moved = true
      dragRef.current.lastX = e.clientX
      dragRef.current.lastY = e.clientY
      setPanOffset((prev) => ({ x: prev.x + dx, y: prev.y + dy }))
      return
    }
    setHoveredChunk(getChunkAtPointer(e))
  }

  const handleMouseUp = (e) => {
    const wasDrag = dragRef.current.moved
    dragRef.current.active = false
    dragRef.current.moved = false
    if (wasDrag) return
    const hit = getChunkAtPointer(e)
    if (!hit || !matrix) return

    if (clickMode === 'ignite') {
      toggleSeedChunk(hit.row, hit.col)
    } else {
      const rec = topAiMarkers.get(`${hit.row},${hit.col}`)
      if (rec) setFocusedRecRank(rec.rank)
      onChunkSelect(hit.row, hit.col)
    }
  }

  const handleMouseLeave = () => {
    dragRef.current.active = false
    dragRef.current.moved = false
    setHoveredChunk(null)
  }

  const handleTogglePlay = () => {
    if (!timeline?.steps?.length) {
      runPrediction()
      return
    }
    if (isPlaying) setIsPlaying(false)
    else {
      if (currentStep >= timeline.steps.length - 1) setCurrentStep(0)
      setIsPlaying(true)
    }
  }

  const handleClearForecast = () => {
    setIsPlaying(false)
    setTimeline(null)
    setCurrentStep(0)
    setCustomSeeds(null)
    setPredictError(null)
    setNotice(null)
  }

  const handleCopyBrief = async () => {
    if (!timeline?.spread_summary) return
    const s = timeline.spread_summary
    const cp = timeline.combined_plan
    const lines = [
      `PHOENIX X — FireWatch Tactical Brief (Simulated spread_model.h5)`,
      `Wind: From ${wind} | Rate: ${rateKmh} km/h | Moisture: ${moisturePct}% | Slope: ${slopeDeg}°`,
      `Front Vector: ${s.dominant_direction} | Next Ignition ETA: ${s.next_ignition_eta_min !== null ? `T+${s.next_ignition_eta_min}m` : 'None'}`,
      `Peak Window: ${s.peak_growth_window} | Spread Rate: ~${s.spread_rate_ha_hr} ha/hr`,
      `Projected Area (P10–P90): ${s.final_p10_ha}–${s.final_p90_ha} ha (Median P50: ${s.final_p50_ha} ha)`,
      cp ? `Top-${cp.chunks_count} AI Fireline: ${cp.verdict} (~${cp.reduction_pct}% / ${cp.area_saved_ha} ha saved)` : '',
      ``,
      `Priority Chunks:`,
      ...aiRecs.slice(0, 5).map(
        (r) =>
          `  #${r.rank} R${r.row}, C${r.col} (${getSectorCode(r.row, r.col, GRID_ROWS, GRID_COLS)}, ${r.terrain_label}) | Fire ETA ${r.fire_eta_min !== null ? `T+${r.fire_eta_min}m` : 'Risk only'} | Crew ~${r.crew_eta_min}m | ${r.action_label} | ${r.tactic}`
      ),
    ].filter(Boolean)
    const text = lines.join('\n')

    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
      } else {
        const ta = document.createElement('textarea')
        ta.value = text
        ta.style.position = 'fixed'
        ta.style.opacity = '0'
        document.body.appendChild(ta)
        ta.select()
        document.execCommand('copy')
        document.body.removeChild(ta)
      }
      setCopiedBrief(true)
      setTimeout(() => setCopiedBrief(false), 1800)
    } catch {
      setNotice('Could not copy automatically.')
    }
  }

  const scaleInfo = useMemo(() => {
    const s = CHUNK_SIZE * zoom
    const candidates = [1, 2, 5, 10, 20]
    let barChunks = 5
    for (const n of candidates) {
      const px = n * s
      if (px >= 48 && px <= 135) {
        barChunks = n
        break
      }
      if (px > 135) {
        barChunks = candidates[Math.max(0, candidates.indexOf(n) - 1)]
        break
      }
      barChunks = n
    }
    return {
      barChunks,
      barPx: Math.round(barChunks * s),
      label: `${barChunks * cellSizeMeters} m`,
    }
  }, [zoom, cellSizeMeters])

  const hoveredLabel = useMemo(() => {
    if (!hoveredChunk || !matrix?.[hoveredChunk.row]?.[hoveredChunk.col]) return null
    const cell = matrix[hoveredChunk.row][hoveredChunk.col]
    const key = `${hoveredChunk.row},${hoveredChunk.col}`
    const sector = getSectorCode(hoveredChunk.row, hoveredChunk.col, GRID_ROWS, GRID_COLS)
    const terrainLabel = TERRAIN_META[normalizeTerrain(cell.terrain)].label
    const elevStr = typeof cell.elevation === 'number' ? `${cell.elevation}m` : null
    const fuelStr = typeof cell.fuel === 'number' ? `Fuel ${cell.fuel}%` : null
    const etaInfo = etaLookup.get(key)
    const aiRec = topAiMarkers.get(key)
    const riskInfo = frameLookup?.riskMap.get(key)
    const parts = [`R${hoveredChunk.row} C${hoveredChunk.col} (${sector})`, terrainLabel]
    if (elevStr) parts.push(elevStr)
    if (fuelStr) parts.push(fuelStr)
    if (etaInfo) parts.push(`ETA T+${etaInfo.etaMin}m`)
    else if (riskInfo) {
      const pct = Math.round((showMcCone && riskInfo.mcP > 0 ? riskInfo.mcP : riskInfo.cumP) * 100)
      if (pct > 0) parts.push(`${showMcCone ? 'MC' : 'Risk'} ${pct}%`)
    }
    if (aiRec) parts.push(`#${aiRec.rank} ${aiRec.action_label}`)
    return parts.join(' · ')
  }, [hoveredChunk, matrix, GRID_ROWS, GRID_COLS, etaLookup, frameLookup, topAiMarkers, showMcCone])

  const selectedChunkForecast = useMemo(() => {
    if (!selectedChunk || !matrix) return null
    const { row, col } = selectedChunk
    const cell = matrix[row]?.[col]
    if (!cell) return null
    const key = `${row},${col}`
    const terrainKey = normalizeTerrain(cell.terrain)
    const etaInfo = etaLookup.get(key) || null
    const riskInfo = frameLookup?.riskMap.get(key) || null
    const aiRec = aiRecs.find((r) => r.row === row && r.col === col) || null
    const isSeed = customSeeds ? customSeeds.has(key) : cell.fire === 1
    return { row, col, cell, terrainKey, sector: getSectorCode(row, col, GRID_ROWS, GRID_COLS), etaInfo, riskInfo, aiRec, isSeed }
  }, [selectedChunk, matrix, etaLookup, frameLookup, aiRecs, customSeeds, GRID_ROWS, GRID_COLS])

  const filteredRecs = useMemo(() => {
    if (recFilter === 'optimal') return aiRecs.filter((r) => r.optimal_plan)
    if (recFilter === 'urgent') {
      return aiRecs.filter((r) => r.urgency === 'CRITICAL' || r.urgency === 'HIGH' || r.urgency === 'FALLBACK')
    }
    return aiRecs
  }, [aiRecs, recFilter])

  const maxStepIndex = timeline?.steps?.length ? timeline.steps.length - 1 : 0
  const stats = activeFrame?.stats
  const summary = timeline?.spread_summary
  const combinedPlan = timeline?.combined_plan
  const activeFan = timeline?.fan_chart?.[currentStep] || null
  const sensitivity = timeline?.sensitivity || []
  const riskAlerts = timeline?.risk_alerts || []
  const maxSensArea = Math.max(1, ...sensitivity.map((x) => x.area_ha || 0))

  const containerClass = isFullscreen
    ? 'fixed inset-3 z-50 phoenix-ambient p-3 rounded-3xl border border-white/85 shadow-2xl flex flex-col gap-2.5'
    : 'phoenix-ambient rounded-3xl p-2.5 sm:p-3.5 flex flex-col gap-3'

  const canvasHeightClass = isFullscreen ? 'flex-1 min-h-0' : 'h-[66vh] min-h-[520px]'

  return (
    <div className={containerClass}>
      <div className="glass-surface rounded-2xl px-4 py-3 flex flex-col gap-2.5">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="flex items-center gap-1.5 pr-1">
            <span className="w-2 h-2 rounded-full bg-orange-500 shadow-[0_0_8px_rgba(234,88,12,0.6)]" />
            <span className="text-[11px] font-semibold uppercase tracking-[0.11em] text-slate-800">
              Ensemble Forecast
            </span>
          </div>

          <label className="flex items-center gap-1 text-slate-500">
            Wind
            <select
              value={wind}
              onChange={(e) => setWind(e.target.value)}
              className="glass-control px-2 py-1 rounded-lg text-slate-800 text-[11px]"
            >
              {Object.entries(WIND_LABELS).map(([k, lbl]) => (
                <option key={k} value={k}>
                  {lbl}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1 text-slate-500">
            Rate
            <input
              type="number"
              min="0.1"
              max="20"
              step="0.5"
              value={rateKmh}
              onChange={(e) => setRateKmh(e.target.value)}
              className="glass-control w-14 px-2 py-1 rounded-lg text-slate-800 text-[11px] tabular-nums"
            />
            <span className="text-[10px] text-slate-400">km/h</span>
          </label>

          <label className="flex items-center gap-1 text-slate-500">
            Moist.
            <input
              type="number"
              min="0"
              max="100"
              step="1"
              value={moisturePct}
              onChange={(e) => setMoisturePct(e.target.value)}
              className="glass-control w-12 px-2 py-1 rounded-lg text-slate-800 text-[11px] tabular-nums"
            />
            <span className="text-[10px] text-slate-400">%</span>
          </label>

          <label className="flex items-center gap-1 text-slate-500">
            Slope
            <input
              type="number"
              min="0"
              max="60"
              step="1"
              value={slopeDeg}
              onChange={(e) => setSlopeDeg(e.target.value)}
              className="glass-control w-12 px-2 py-1 rounded-lg text-slate-800 text-[11px] tabular-nums"
            />
            <span className="text-[10px] text-slate-400">°</span>
          </label>

          <select
            value={horizonSteps}
            onChange={(e) => setHorizonSteps(Number(e.target.value))}
            className="glass-control px-2 py-1 rounded-lg text-slate-800 text-[11px]"
          >
            <option value={6}>1 hr · 6×10m</option>
            <option value={12}>2 hr · 12×10m</option>
            <option value={18}>3 hr · 18×10m</option>
          </select>

          <button
            onClick={() => runPrediction()}
            disabled={predicting || !matrix}
            className="px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-orange-600 to-amber-600 text-white hover:from-orange-500 hover:to-amber-500 disabled:opacity-50 font-semibold text-[11px] shadow-[0_6px_18px_-6px_rgba(234,88,12,0.55)] ring-1 ring-white/30 transition-smooth"
          >
            {predicting ? 'Simulating…' : 'Predict'}
          </button>

          {(timeline || customSeeds) && (
            <button
              onClick={handleClearForecast}
              className="glass-control px-2.5 py-1 rounded-xl hover:bg-white/90 text-slate-600 text-[11px] font-medium transition-smooth"
            >
              Reset
            </button>
          )}

          {!isFullscreen && aiRecs.length > 0 && (
            <button
              onClick={() => aiPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
              className="px-2.5 py-1 rounded-xl bg-teal-500/12 border border-teal-600/25 text-teal-800 hover:bg-teal-500/20 text-[11px] font-semibold transition-smooth backdrop-blur-sm"
            >
              Action Plan ({aiRecs.length}) ↓
            </button>
          )}

          <div className="ml-auto flex flex-wrap items-center gap-1.5">
            <div className="flex items-center rounded-xl bg-slate-900/[0.06] p-0.5 text-[11px] backdrop-blur-sm">
              <button
                onClick={() => setClickMode('inspect')}
                className={`px-2.5 py-0.5 rounded-lg font-medium transition-smooth ${
                  clickMode === 'inspect' ? 'bg-white/95 text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Inspect
              </button>
              <button
                onClick={() => setClickMode('ignite')}
                className={`px-2.5 py-0.5 rounded-lg font-medium transition-smooth ${
                  clickMode === 'ignite' ? 'bg-red-600 text-white shadow-sm' : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Ignite
              </button>
            </div>

            <div className="glass-control flex items-center rounded-xl overflow-hidden text-[11px]">
              <button onClick={() => setZoom(Number(Math.max(0.5, zoom - 0.2).toFixed(2)))} className="px-2 py-1 hover:bg-white/70 font-semibold">−</button>
              <span className="px-1.5 text-slate-700 font-semibold tabular-nums">{zoom.toFixed(1)}×</span>
              <button onClick={() => setZoom(Number(Math.min(3.5, zoom + 0.2).toFixed(2)))} className="px-2 py-1 hover:bg-white/70 font-semibold">+</button>
            </div>

            <button onClick={fitMap} className="glass-control px-2.5 py-1 rounded-xl hover:bg-white/85 text-[11px] font-medium text-slate-700">Fit</button>
            <button onClick={() => setIsFullscreen((prev) => !prev)} className="glass-control px-2.5 py-1 rounded-xl hover:bg-white/85 text-[11px] font-medium text-slate-700">
              {isFullscreen ? 'Exit' : 'Expand'}
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2.5 border-t glass-divider text-xs">
          <div className="flex items-center gap-1">
            <button
              onClick={() => {
                setIsPlaying(false)
                setCurrentStep((s) => Math.max(0, s - 1))
              }}
              disabled={!timeline || currentStep <= 0}
              className="glass-control px-2 py-0.5 rounded-lg hover:bg-white/85 disabled:opacity-35 text-[11px] font-medium"
            >
              −10m
            </button>
            <button
              onClick={handleTogglePlay}
              disabled={!matrix || predicting}
              className="px-3 py-0.5 rounded-lg bg-slate-900/90 text-white hover:bg-slate-900 disabled:opacity-40 text-[11px] font-semibold min-w-[58px] shadow-sm"
            >
              {isPlaying ? 'Pause' : 'Play'}
            </button>
            <button
              onClick={() => {
                setIsPlaying(false)
                setCurrentStep((s) => Math.min(maxStepIndex, s + 1))
              }}
              disabled={!timeline || currentStep >= maxStepIndex}
              className="glass-control px-2 py-0.5 rounded-lg hover:bg-white/85 disabled:opacity-35 text-[11px] font-medium"
            >
              +10m
            </button>
          </div>

          <input
            type="range"
            min={0}
            max={maxStepIndex}
            step={1}
            value={currentStep}
            disabled={!timeline}
            onChange={(e) => {
              setIsPlaying(false)
              setCurrentStep(Number(e.target.value))
            }}
            className="w-36 sm:w-52 accent-orange-600 cursor-pointer disabled:opacity-40"
          />

          <span className="glass-control px-2 py-0.5 rounded-full text-[11px] font-bold text-orange-700 tabular-nums min-w-[60px] text-center">
            T+{activeFrame ? activeFrame.minute : 0}m
          </span>

          {stats && (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] tabular-nums">
              <span className="px-2 py-0.5 rounded-full bg-red-500/12 border border-red-400/30 text-red-800 font-medium">{stats.burning_count} burning</span>
              <span className="px-2 py-0.5 rounded-full bg-amber-500/14 border border-amber-400/35 text-amber-900 font-medium">+{stats.new_count} new</span>
              <span className="px-2 py-0.5 rounded-full bg-slate-900/[0.06] text-slate-700 font-medium">{stats.affected_area_ha} ha</span>
            </div>
          )}

          <div className="ml-auto flex flex-wrap items-center gap-1 text-[10px]">
            {[
              { key: 'grid', label: 'Grid', on: showGrid, toggle: () => setShowGrid(!showGrid) },
              { key: 'contours', label: 'Relief', on: showContours, toggle: () => setShowContours(!showContours) },
              { key: 'risk', label: 'Risk', on: showRisk, toggle: () => setShowRisk(!showRisk) },
              { key: 'mc', label: 'MC Cone', on: showMcCone, toggle: () => setShowMcCone(!showMcCone) },
              { key: 'eta', label: 'ETA', on: showEta, toggle: () => setShowEta(!showEta) },
              { key: 'ai', label: 'AI Line', on: showAiPlan, toggle: () => setShowAiPlan(!showAiPlan) },
            ].map((chip) => (
              <button
                key={chip.key}
                onClick={chip.toggle}
                className={`px-2 py-0.5 rounded-full border font-medium transition-smooth ${
                  chip.on ? 'bg-slate-900/90 text-white border-slate-900/80 shadow-sm' : 'bg-white/55 text-slate-500 border-white/80 hover:bg-white/85'
                }`}
              >
                {chip.label}
              </button>
            ))}
          </div>
        </div>

        {predictError && (
          <div className="text-[11px] text-red-800 bg-red-50/85 backdrop-blur-md border border-red-200/80 rounded-xl px-3 py-1.5 flex items-center justify-between">
            <span>{predictError}</span>
            <button onClick={() => setPredictError(null)} className="font-bold ml-2">×</button>
          </div>
        )}

        {notice && !predictError && (
          <div className="text-[11px] text-amber-900 bg-amber-50/85 backdrop-blur-md border border-amber-200/80 rounded-xl px-3 py-1.5 flex items-center justify-between">
            <span>{notice}</span>
            <button onClick={() => setNotice(null)} className="font-bold ml-2">×</button>
          </div>
        )}
      </div>

      <div className={`glass-surface relative w-full ${canvasHeightClass} rounded-3xl overflow-hidden border border-white/85 shadow-[0_18px_42px_-20px_rgba(15,23,42,0.32)] ring-1 ring-slate-900/[0.04]`}>
        <canvas
          ref={canvasRef}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseLeave}
          className={`w-full h-full block ${clickMode === 'ignite' ? 'cursor-crosshair' : 'cursor-grab active:cursor-grabbing'}`}
        />

        <div className="glass-hud pointer-events-none absolute top-3.5 left-3.5 px-3 py-1.5 rounded-full text-[11px] text-slate-800 font-medium flex items-center gap-2 tabular-nums max-w-[68%] truncate">
          <span className={`w-2 h-2 rounded-full shrink-0 ${clickMode === 'ignite' ? 'bg-red-500' : 'bg-teal-600'}`} />
          <span className="truncate">
            {hoveredLabel || (
              <>
                {GRID_ROWS}×{GRID_COLS} · {cellSizeMeters} m/chunk ·{' '}
                <span className="text-slate-500">
                  {clickMode === 'ignite' ? 'click vegetation to ignite & alert' : 'scroll to zoom · drag to pan'}
                </span>
              </>
            )}
          </span>
        </div>

        <div className="absolute top-3.5 right-3.5">
          <CompassRoseHud wind={wind} frontDirCode={summary?.dominant_direction_code} />
        </div>

        <div className="glass-hud pointer-events-none absolute bottom-3.5 left-3.5 px-3 py-2 rounded-2xl flex flex-col gap-1">
          <div className="flex items-center justify-between gap-3 text-[10px] font-semibold text-slate-800 tabular-nums">
            <span>{scaleInfo.label}</span>
            <span className="text-slate-500 font-normal">{scaleInfo.barChunks} chunk{scaleInfo.barChunks > 1 ? 's' : ''}</span>
          </div>
          <div className="h-1.5 border-b-2 border-x-2 border-slate-900/85" style={{ width: `${scaleInfo.barPx}px` }} />
          <span className="text-[9px] text-slate-400 tabular-nums">
            Extent: {(GRID_COLS * cellSizeMeters / 1000).toFixed(1)} × {(GRID_ROWS * cellSizeMeters / 1000).toFixed(1)} km
          </span>
        </div>

        {activeFan && (
          <div className="glass-hud pointer-events-none absolute bottom-3.5 right-3.5 px-3 py-2 rounded-2xl text-[10.5px] text-slate-600 tabular-nums flex flex-col items-end gap-0.5">
            <div>
              <span className="uppercase tracking-[0.08em] text-slate-400 font-semibold mr-1.5">T+{activeFan.minute}m Cone</span>
              <span className="font-bold text-slate-900">{activeFan.p10_ha}–{activeFan.p90_ha} ha</span>
            </div>
            <div className="text-[10px]">
              <span className="text-slate-500 mr-2">P50 {activeFan.p50_ha} ha</span>
              <span className="text-teal-800 font-semibold">AI Line {activeFan.with_ai_ha} ha</span>
            </div>
          </div>
        )}
      </div>

      <div className="glass-surface rounded-2xl px-3.5 py-2 flex flex-wrap items-center gap-x-3.5 gap-y-1 text-[11px] text-slate-700">
        <span className="text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">Legend</span>
        {Object.entries(TERRAIN_META).map(([key, value]) => (
          <span key={key} className="inline-flex items-center gap-1 whitespace-nowrap"><MiniSwatch type={key} />{value.label}</span>
        ))}
        <span className="inline-flex items-center gap-1 whitespace-nowrap"><MiniSwatch type="fire" />Burning</span>
        <span className="inline-flex items-center gap-1 whitespace-nowrap"><MiniSwatch type="new_fire" />New (+10m)</span>
        <span className="inline-flex items-center gap-1 whitespace-nowrap"><MiniSwatch type="risk" />{showMcCone ? 'MC Prob.' : 'Risk'}</span>
        <span className="inline-flex items-center gap-1 whitespace-nowrap"><MiniSwatch type="ai_target" />AI Line #1–5</span>
        <span className="inline-flex items-center gap-1 whitespace-nowrap"><MiniSwatch type="burned" />Burned</span>
        <span className="ml-auto text-[10px] text-slate-400 hidden sm:inline">Dashed teal line = Dijkstra road-routed truck path</span>
      </div>

      {!isFullscreen && selectedChunkForecast && (
        <div className="glass-surface rounded-2xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs tabular-nums">
          <div className="flex flex-wrap items-center gap-3">
            <div>
              <span className="text-[10px] uppercase tracking-[0.1em] text-slate-400 font-semibold block">Selected Chunk</span>
              <span className="font-semibold text-slate-900">
                R{selectedChunkForecast.row}, C{selectedChunkForecast.col}{' '}
                <span className="text-slate-500 font-normal">· Sector {selectedChunkForecast.sector} · {TERRAIN_META[selectedChunkForecast.terrainKey]?.label}</span>
              </span>
            </div>
            <div className="h-7 w-px bg-slate-900/10 hidden sm:block" />
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <span className="glass-control px-2.5 py-0.5 rounded-full text-slate-700">Elev: <strong>{selectedChunkForecast.cell.elevation ?? '—'} m</strong></span>
              <span className="glass-control px-2.5 py-0.5 rounded-full text-slate-700">Fuel: <strong>{selectedChunkForecast.cell.fuel ?? '—'}%</strong></span>
              <span className="glass-control px-2.5 py-0.5 rounded-full text-orange-800">
                Fire ETA: <strong>{selectedChunkForecast.etaInfo ? `T+${selectedChunkForecast.etaInfo.etaMin}m` : selectedChunkForecast.isSeed ? 'Burning now' : 'Outside window'}</strong>
              </span>
              {selectedChunkForecast.aiRec && (
                <span className="px-2.5 py-0.5 rounded-full bg-teal-500/15 border border-teal-600/25 text-teal-900 font-semibold">
                  AI #{selectedChunkForecast.aiRec.rank}: {selectedChunkForecast.aiRec.action_label}
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            {selectedChunkForecast.aiRec && (
              <button
                onClick={() => focusOnChunk(selectedChunkForecast.row, selectedChunkForecast.col, selectedChunkForecast.aiRec.rank)}
                className="glass-control px-2.5 py-1 rounded-xl text-[11px] font-medium text-teal-800 hover:bg-white/85"
              >
                Show Crew Route
              </button>
            )}
            {!NON_BURNABLE.has(selectedChunkForecast.terrainKey) && (
              <button
                onClick={() => toggleSeedChunk(selectedChunkForecast.row, selectedChunkForecast.col)}
                className={`px-2.5 py-1 rounded-xl text-[11px] font-semibold transition-smooth ${
                  selectedChunkForecast.isSeed ? 'bg-slate-800 text-white hover:bg-slate-700' : 'bg-red-500/12 border border-red-400/35 text-red-700 hover:bg-red-500/20'
                }`}
              >
                {selectedChunkForecast.isSeed ? 'Remove Fire Seed' : 'Ignite Chunk'}
              </button>
            )}
          </div>
        </div>
      )}

      {!isFullscreen && timeline && (
        <div ref={aiPanelRef} className="glass-surface rounded-3xl p-4 sm:p-6 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.15em] text-teal-700">Predictive Containment Engine</p>
              <h3 className="text-base sm:text-lg font-semibold text-slate-900 mt-0.5">Ensemble Spread Intelligence &amp; Optimal Fireline Plan</h3>
              <p className="text-[11px] text-slate-500 mt-0.5">
                <code>spread_model.h5</code> · {summary?.mc_trials ?? 24} Monte Carlo trials · elevation slope gradients · road-routed Dijkstra ETAs
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {combinedPlan && (
                <div className="glass-card px-3.5 py-2 rounded-2xl text-right tabular-nums border-teal-500/30">
                  <p className="text-[9.5px] uppercase tracking-[0.1em] font-bold text-teal-700">{combinedPlan.verdict}</p>
                  <p className="text-xs text-slate-800 font-medium mt-0.5">
                    Top-{combinedPlan.chunks_count} cuts ~<strong className="text-teal-800">{combinedPlan.reduction_pct}%</strong> ({combinedPlan.area_saved_ha} ha saved)
                  </p>
                </div>
              )}
              <button onClick={handleCopyBrief} className="glass-control inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold text-slate-700 hover:bg-white/90">
                {copiedBrief ? 'Copied Brief' : 'Copy Brief'}
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'all', label: 'All Details' },
              { id: 'forecast', label: 'Envelope & Terrain' },
              { id: 'plan', label: 'Optimal Action Plan' },
              { id: 'log', label: '10-Min Progression' },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setDeckView(tab.id)}
                className={`px-3 py-1 rounded-full text-[11px] font-semibold transition-smooth border ${
                  deckView === tab.id ? 'bg-slate-900/90 text-white border-slate-900/80 shadow-sm' : 'bg-white/55 text-slate-600 border-white/80 hover:bg-white/85'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {summary && (
            <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2.5 text-xs tabular-nums">
              <div className="glass-card rounded-2xl p-3">
                <p className="text-[9.5px] uppercase tracking-[0.09em] text-slate-400 font-semibold">Spread Vector</p>
                <p className="text-sm font-semibold text-slate-900 mt-1 truncate">{summary.dominant_direction}</p>
                <p className="text-[10.5px] text-slate-500 mt-0.5">~{summary.spread_rate_ha_hr} ha/hr · {summary.max_reach_m} m</p>
              </div>
              <div className="glass-card rounded-2xl p-3">
                <p className="text-[9.5px] uppercase tracking-[0.09em] text-slate-400 font-semibold">Next Ignition</p>
                <p className="text-sm font-semibold text-orange-700 mt-1">{summary.next_ignition_eta_min !== null ? `T+${summary.next_ignition_eta_min} min` : 'None'}</p>
                <p className="text-[10.5px] text-slate-500 mt-0.5 truncate">{summary.peak_growth_window}</p>
              </div>
              <div className="glass-card rounded-2xl p-3">
                <p className="text-[9.5px] uppercase tracking-[0.09em] text-slate-400 font-semibold">P10–P90 Envelope</p>
                <p className="text-sm font-semibold text-slate-900 mt-1">{summary.final_p10_ha}–{summary.final_p90_ha} ha</p>
                <p className="text-[10.5px] text-slate-500 mt-0.5">Median P50: {summary.final_p50_ha} ha</p>
              </div>
              <div className="glass-card rounded-2xl p-3">
                <p className="text-[9.5px] uppercase tracking-[0.09em] text-slate-400 font-semibold">Active Front Edge</p>
                <p className="text-sm font-semibold text-slate-900 mt-1">{opsMetrics ? `${opsMetrics.perimeterM.toLocaleString()} m` : '—'}</p>
                <p className="text-[10.5px] text-slate-500 mt-0.5">{opsMetrics ? `${opsMetrics.highMcCount} chunks ≥50% MC` : '—'}</p>
              </div>
              <div className="glass-card rounded-2xl p-3">
                <p className="text-[9.5px] uppercase tracking-[0.09em] text-slate-400 font-semibold">Asset Contacts</p>
                <p className="text-sm font-semibold text-slate-900 mt-1">Trees {summary.tree_eta_min !== null ? `T+${summary.tree_eta_min}m` : '—'}</p>
                <p className="text-[10.5px] text-slate-500 mt-0.5">
                  {summary.station_threat ? (summary.station_threat.eta_min !== null ? `Station T+${summary.station_threat.eta_min}m` : `Station clear (${(summary.station_threat.distance_m / 1000).toFixed(2)} km)`) : 'No station'}
                </p>
              </div>
              <div className="glass-card rounded-2xl p-3">
                <p className="text-[9.5px] uppercase tracking-[0.09em] text-slate-400 font-semibold">Top AI Dispatch</p>
                <p className="text-sm font-semibold text-teal-800 mt-1 truncate">{aiRecs[0] ? `R${aiRecs[0].row}, C${aiRecs[0].col}` : 'Stand by'}</p>
                <p className="text-[10.5px] text-slate-500 mt-0.5 truncate">{aiRecs[0] ? `${aiRecs[0].action_label} · ~${aiRecs[0].crew_eta_min}m` : 'Low risk'}</p>
              </div>
            </div>
          )}

          {(deckView === 'all' || deckView === 'forecast') && (
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-3.5">
              <div className="xl:col-span-2">
                <SpreadFanChart data={timeline.fan_chart} currentStep={currentStep} onSelectStep={(s) => { setIsPlaying(false); setCurrentStep(s) }} />
              </div>
              <div className="glass-card rounded-2xl p-4 flex flex-col gap-3">
                <div>
                  <h4 className="text-xs font-semibold text-slate-900">Weather Sensitivity Stress Test</h4>
                  <p className="text-[10px] text-slate-500">Projected new area if wind or moisture shifts</p>
                </div>
                <div className="space-y-2.5 text-xs tabular-nums flex-1 flex flex-col justify-center">
                  {sensitivity.map((sc) => {
                    const pct = Math.min(100, Math.round((sc.area_ha / maxSensArea) * 100))
                    return (
                      <div key={sc.id} className="rounded-xl bg-white/55 border border-white/80 p-2.5 space-y-1.5">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="font-semibold text-slate-900 text-[11px] truncate">{sc.label}</p>
                            <p className="text-[9.5px] text-slate-500 truncate">{sc.params}</p>
                          </div>
                          <div className="text-right shrink-0">
                            <p className="font-semibold text-slate-900 text-[11px]">{sc.area_ha} ha</p>
                            {sc.id !== 'current' && (
                              <p className={`text-[9.5px] font-semibold ${sc.delta_ha > 0 ? 'text-orange-700' : 'text-teal-700'}`}>
                                {sc.delta_ha > 0 ? `+${sc.delta_ha}` : sc.delta_ha} ha
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="w-full h-1.5 rounded-full bg-slate-900/[0.08] overflow-hidden">
                          <div className={`h-full rounded-full ${sc.id === 'gust_dry' ? 'bg-red-500' : sc.id === 'wind_shift' ? 'bg-amber-500' : 'bg-teal-600'}`} style={{ width: `${Math.max(4, pct)}%` }} />
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            </div>
          )}

          {riskAlerts.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {riskAlerts.map((al, i) => (
                <div key={`${al.title}-${i}`} className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-white/60 border border-white/85 text-[11px]">
                  <span className={`w-2 h-2 rounded-full shrink-0 ${ALERT_DOT[al.level] || ALERT_DOT.low}`} />
                  <span className="font-semibold text-slate-900">{al.title}:</span>
                  <span className="text-slate-600">{al.detail}</span>
                </div>
              ))}
            </div>
          )}

          {(deckView === 'all' || deckView === 'plan') && filteredRecs.length > 0 && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-semibold text-slate-900">Ranked Containment Chunks</h4>
                <div className="flex items-center gap-1 text-[10.5px]">
                  {[
                    { id: 'all', label: `All (${aiRecs.length})` },
                    { id: 'optimal', label: `Optimal (${aiRecs.filter((r) => r.optimal_plan).length})` },
                    { id: 'urgent', label: `Urgent (${aiRecs.filter((r) => ['CRITICAL', 'HIGH', 'FALLBACK'].includes(r.urgency)).length})` },
                  ].map((f) => (
                    <button key={f.id} onClick={() => setRecFilter(f.id)} className={`px-2.5 py-0.5 rounded-full border font-medium ${recFilter === f.id ? 'bg-teal-700 text-white border-teal-700' : 'bg-white/55 text-slate-600 border-white/80'}`}>
                      {f.label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="glass-card overflow-x-auto rounded-2xl">
                <table className="w-full text-left border-collapse text-xs tabular-nums">
                  <thead className="bg-white/45 text-slate-500 border-b glass-divider text-[10px] uppercase">
                    <tr>
                      <th className="py-2 px-3">Rank</th>
                      <th className="py-2 px-3">Chunk</th>
                      <th className="py-2 px-3">Fire ETA</th>
                      <th className="py-2 px-3">Crew Route</th>
                      <th className="py-2 px-3">Action</th>
                      <th className="py-2 px-3">Score</th>
                      <th className="py-2 px-3">Tactic</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y glass-divider">
                    {filteredRecs.map((rec) => (
                      <tr key={`${rec.row}-${rec.col}`} onClick={() => focusOnChunk(rec.row, rec.col, rec.rank)} className={`cursor-pointer ${focusedRec?.rank === rec.rank ? 'bg-teal-500/12' : 'hover:bg-white/60'}`}>
                        <td className="py-2 px-3 font-bold text-teal-800">#{rec.rank}</td>
                        <td className="py-2 px-3 font-semibold text-slate-900">R{rec.row}, C{rec.col}</td>
                        <td className="py-2 px-3 text-orange-700 font-semibold">{rec.fire_eta_min !== null ? `T+${rec.fire_eta_min}m` : 'Risk'}</td>
                        <td className="py-2 px-3">~{rec.crew_eta_min}m</td>
                        <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${URGENCY_STYLES[rec.urgency] || URGENCY_STYLES.MONITOR}`}>{rec.action_label}</span></td>
                        <td className="py-2 px-3 font-semibold">{rec.efficiency_score}</td>
                        <td className="py-2 px-3 text-slate-700">{rec.tactic}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {(deckView === 'all' || deckView === 'log') && Array.isArray(timeline.steps) && (
            <div className="glass-card overflow-x-auto rounded-2xl max-h-56 overflow-y-auto">
              <table className="w-full text-left border-collapse text-[11px] tabular-nums">
                <thead className="bg-white/65 text-slate-500 border-b glass-divider text-[10px] uppercase sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Time</th>
                    <th className="py-2 px-3">Burning</th>
                    <th className="py-2 px-3">New</th>
                    <th className="py-2 px-3">Affected</th>
                    <th className="py-2 px-3">P10–P90</th>
                    <th className="py-2 px-3">With AI</th>
                  </tr>
                </thead>
                <tbody className="divide-y glass-divider">
                  {timeline.steps.map((st, idx) => {
                    const fan = timeline.fan_chart?.[idx]
                    return (
                      <tr key={st.minute} onClick={() => { setIsPlaying(false); setCurrentStep(idx) }} className={`cursor-pointer ${idx === currentStep ? 'bg-orange-500/12 font-semibold' : 'hover:bg-white/60'}`}>
                        <td className="py-1.5 px-3 text-orange-800">T+{st.minute}m</td>
                        <td className="py-1.5 px-3">{st.stats.burning_count}</td>
                        <td className="py-1.5 px-3">+{st.stats.new_count}</td>
                        <td className="py-1.5 px-3">{st.stats.affected_area_ha} ha</td>
                        <td className="py-1.5 px-3">{fan ? `${fan.p10_ha}–${fan.p90_ha} ha` : '—'}</td>
                        <td className="py-1.5 px-3 text-teal-800">{fan ? `${fan.with_ai_ha} ha` : '—'}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
