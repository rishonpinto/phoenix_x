import { useMemo } from 'react'

const TERRAIN_META = {
  tree: { label: 'Trees', bg: '#a7d7a9', short: 'T', factor: 1.0, ease: 'Moderate' },
  wet_grass: { label: 'Wet Grass', bg: '#dcfce7', short: 'W', factor: 0.45, ease: 'Easy' },
  dry_grass: { label: 'Dry Grass', bg: '#fef08a', short: 'D', factor: 1.25, ease: 'Difficult' },
  river: { label: 'River', bg: '#93c5fd', short: 'R', factor: 0.0, ease: 'Barrier' },
  road: { label: 'Road', bg: '#cbd5e1', short: 'Rd', factor: 0.0, ease: 'Barrier' },
  station: { label: 'Station', bg: '#dbeafe', short: 'St', factor: 0.0, ease: 'Protected' },
}

const TERRAIN_ALIASES = {
  water: 'river',
  grass: 'wet_grass',
}

const SECTOR_ROWS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

function extractMatrix(gridData) {
  if (Array.isArray(gridData) && Array.isArray(gridData[0])) return gridData
  if (gridData && Array.isArray(gridData.grid) && Array.isArray(gridData.grid[0])) {
    return gridData.grid
  }
  return null
}

function resolveTerrainKey(raw) {
  if (typeof raw !== 'string') return null
  const key = raw.trim().toLowerCase()
  return TERRAIN_ALIASES[key] || (TERRAIN_META[key] ? key : null)
}

function getSectorCode(row, col, rows, cols) {
  const bandH = Math.max(1, Math.ceil(rows / 8))
  const bandW = Math.max(1, Math.ceil(cols / 8))
  const rIdx = Math.min(7, Math.floor(row / bandH))
  const cIdx = Math.min(7, Math.floor(col / bandW))
  return `${SECTOR_ROWS[rIdx]}-${cIdx + 1}`
}

function compassBearing(dr, dc) {
  if (Math.abs(dr) < 1e-6 && Math.abs(dc) < 1e-6) return 'Here'
  const angle = ((Math.atan2(-dr, dc) * 180) / Math.PI + 360) % 360
  const dirs = ['E', 'NE', 'N', 'NW', 'W', 'SW', 'S', 'SE']
  return dirs[Math.floor(((angle + 22.5) % 360) / 45)]
}

function effectiveSpreadMultiplier(cell, terrainKey) {
  const base = TERRAIN_META[terrainKey]?.factor ?? 1.0
  if (base === 0) return 0
  if (typeof cell?.fuel !== 'number' || !Number.isFinite(cell.fuel)) return base
  if (cell.fuel <= 0) return 0
  const fuelScale = Math.max(0.25, Math.min(1.3, cell.fuel / 70.0))
  return Number((base * fuelScale).toFixed(2))
}

function fuelHazardTier(fuelPct, terrainKey) {
  if (terrainKey === 'river' || terrainKey === 'road' || terrainKey === 'station') {
    return { label: 'Non-burnable', color: 'text-sky-700', bar: 'bg-sky-500' }
  }
  if (fuelPct >= 80) return { label: 'Extreme', color: 'text-red-700', bar: 'bg-gradient-to-r from-orange-500 to-red-600' }
  if (fuelPct >= 60) return { label: 'High', color: 'text-orange-700', bar: 'bg-gradient-to-r from-amber-400 to-orange-500' }
  if (fuelPct >= 30) return { label: 'Moderate', color: 'text-amber-700', bar: 'bg-gradient-to-r from-yellow-400 to-amber-400' }
  return { label: 'Low', color: 'text-teal-700', bar: 'bg-gradient-to-r from-emerald-400 to-teal-500' }
}

function TerrainIcon({ type, size = 20 }) {
  const bg = TERRAIN_META[type]?.bg || '#f8fafc'
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" className="rounded-md border border-slate-900/10 shrink-0 shadow-sm">
      <rect width="24" height="24" fill={bg} />
      {type === 'tree' && (
        <>
          <rect x="10.2" y="15.2" width="3.6" height="4.8" fill="#78350f" />
          <polygon points="12,4 5,15.5 19,15.5" fill="#166534" />
        </>
      )}
      {type === 'wet_grass' && (
        <>
          <path d="M10 18 Q6 12 5.5 7.5 M11.5 18 Q13.5 12 15.5 6.8" stroke="#15803d" strokeWidth="2" fill="none" strokeLinecap="round" />
          <circle cx="17.5" cy="13.5" r="2.3" fill="#0284c7" />
        </>
      )}
      {type === 'dry_grass' && (
        <path d="M12 18 L12 6 M12 18 L6 9 M12 18 L18 9" stroke="#b45309" strokeWidth="2" strokeLinecap="round" />
      )}
      {type === 'river' && (
        <path d="M3.5 12 Q7.8 6.5 12 12 Q16.2 17.5 20.5 12" stroke="#1d4ed8" strokeWidth="2.2" fill="none" strokeLinecap="round" />
      )}
      {type === 'road' && (
        <line x1="4" y1="12" x2="20" y2="12" stroke="#f8fafc" strokeWidth="2.6" strokeDasharray="6 3" />
      )}
      {type === 'station' && (
        <>
          <rect x="5.5" y="5.5" width="13" height="13" fill="#dc2626" />
          <path d="M12 8.2V15.8M8.2 12H15.8" stroke="#ffffff" strokeWidth="2.2" />
        </>
      )}
    </svg>
  )
}

function analyzeContext(matrix, row, col, cellSize) {
  const rows = matrix.length
  const cols = matrix[0]?.length || 0
  const centerCell = matrix[row]?.[col]
  const centerElev = typeof centerCell?.elevation === 'number' ? centerCell.elevation : null

  const getNb = (r, c) => {
    const cObj = matrix[r]?.[c]
    if (!cObj) return null
    const tk = resolveTerrainKey(cObj.terrain)
    const elev = typeof cObj.elevation === 'number' ? cObj.elevation : null
    return {
      row: r,
      col: c,
      cell: cObj,
      terrainKey: tk,
      elev,
      elevDiff: centerElev !== null && elev !== null ? elev - centerElev : null,
    }
  }

  const n = getNb(row - 1, col)
  const s = getNb(row + 1, col)
  const w = getNb(row, col - 1)
  const e = getNb(row, col + 1)
  const nbs = [n, s, w, e].filter(Boolean)

  // Slope angle & uphill aspect via central differences
  let slopeDeg = null
  let aspect = 'Flat'
  if (centerElev !== null && nbs.length > 0) {
    const dzdx =
      e?.elev !== null && e?.elev !== undefined && w?.elev !== null && w?.elev !== undefined
        ? (e.elev - w.elev) / (2 * cellSize)
        : e?.elev !== null && e?.elev !== undefined
          ? (e.elev - centerElev) / cellSize
          : w?.elev !== null && w?.elev !== undefined
            ? (centerElev - w.elev) / cellSize
            : 0
    const dzdy =
      s?.elev !== null && s?.elev !== undefined && n?.elev !== null && n?.elev !== undefined
        ? (s.elev - n.elev) / (2 * cellSize)
        : s?.elev !== null && s?.elev !== undefined
          ? (s.elev - centerElev) / cellSize
          : n?.elev !== null && n?.elev !== undefined
            ? (centerElev - n.elev) / cellSize
            : 0
    const mag = Math.hypot(dzdx, dzdy)
    slopeDeg = Number(((Math.atan(mag) * 180) / Math.PI).toFixed(1))
    if (slopeDeg >= 0.6) {
      aspect = compassBearing(dzdy, dzdx)
    }
  }

  const elevVals = nbs.map((x) => x.elev).filter((v) => v !== null)
  if (centerElev !== null) elevVals.push(centerElev)
  const minElev = elevVals.length ? Math.min(...elevVals) : null
  const maxElev = elevVals.length ? Math.max(...elevVals) : null

  // Proximity scan across 64×64 grid
  let nearestFire = null
  let nearestStation = null
  let nearestAnchor = null

  for (let r = 0; r < rows; r++) {
    const rArr = matrix[r]
    if (!rArr) continue
    for (let c = 0; c < cols; c++) {
      const item = rArr[c]
      if (!item) continue
      const dCells = Math.hypot(r - row, c - col)
      const dMeters = Math.round(dCells * cellSize)
      const tk = resolveTerrainKey(item.terrain)

      if (item.fire === 1) {
        if (!nearestFire || dMeters < nearestFire.dist) {
          nearestFire = { dist: dMeters, row: r, col: c, dir: compassBearing(r - row, c - col) }
        }
      }
      if (tk === 'station') {
        if (!nearestStation || dMeters < nearestStation.dist) {
          nearestStation = { dist: dMeters, row: r, col: c, dir: compassBearing(r - row, c - col) }
        }
      }
      if (tk === 'river' || tk === 'road') {
        if (!nearestAnchor || dMeters < nearestAnchor.dist) {
          nearestAnchor = {
            dist: dMeters,
            row: r,
            col: c,
            label: TERRAIN_META[tk].label,
            dir: compassBearing(r - row, c - col),
          }
        }
      }
    }
  }

  const touchingBarriers = Array.from(
    new Set(
      nbs
        .filter((x) => x.terrainKey === 'river' || x.terrainKey === 'road' || x.terrainKey === 'station')
        .map((x) => TERRAIN_META[x.terrainKey].label)
    )
  )

  return { n, s, w, e, slopeDeg, aspect, minElev, maxElev, nearestFire, nearestStation, nearestAnchor, touchingBarriers }
}

function NeighbourTile({ label, nb }) {
  if (!nb) {
    return (
      <div className="h-11 rounded-lg border border-dashed border-slate-300/60 bg-slate-100/40 flex flex-col items-center justify-center text-[9px] text-slate-400">
        <span>{label}</span>
        <span>Edge</span>
      </div>
    )
  }
  const bg = TERRAIN_META[nb.terrainKey]?.bg || '#e2e8f0'
  const short = TERRAIN_META[nb.terrainKey]?.short || '?'
  const diffStr =
    nb.elevDiff === null ? '—' : nb.elevDiff > 0 ? `+${nb.elevDiff}m` : `${nb.elevDiff}m`
  return (
    <div
      className="h-11 rounded-lg border border-white/80 shadow-sm flex flex-col items-center justify-center text-[9px] relative overflow-hidden"
      style={{ backgroundColor: bg }}
      title={`R${nb.row}, C${nb.col} · ${TERRAIN_META[nb.terrainKey]?.label || 'Unknown'}`}
    >
      <span className="font-bold text-slate-900 leading-none">
        {label}·{short}
      </span>
      <span className="text-[8.5px] font-medium text-slate-700 tabular-nums mt-0.5 leading-none">
        {diffStr}
      </span>
      {nb.cell.fire === 1 && (
        <span className="w-2 h-2 rounded-full bg-red-600 ring-1 ring-yellow-300 absolute top-1 right-1" />
      )}
      {nb.cell.fire === 2 && (
        <span className="w-2 h-2 rounded-full bg-slate-800 absolute top-1 right-1" />
      )}
    </div>
  )
}

export default function ChunkInspector({ selectedChunk, gridData }) {
  const matrix = useMemo(() => extractMatrix(gridData), [gridData])

  const cellSize =
    typeof gridData?.cell_size_meters === 'number' && gridData.cell_size_meters > 0
      ? gridData.cell_size_meters
      : 100

  const row = selectedChunk?.row
  const col = selectedChunk?.col
  const hasValidCoords =
    matrix && typeof row === 'number' && typeof col === 'number' && Boolean(matrix[row]?.[col])

  const ctx = useMemo(() => {
    if (!hasValidCoords) return null
    return analyzeContext(matrix, row, col, cellSize)
  }, [hasValidCoords, matrix, row, col, cellSize])

  if (!hasValidCoords) {
    return (
      <div className="w-80 shrink-0 glass-panel border-y-0 border-r-0 border-l border-white/75 p-6 flex items-center justify-center">
        <div className="glass-card rounded-2xl p-5 text-center space-y-2.5 max-w-[210px]">
          <div className="mx-auto w-11 h-11 rounded-2xl bg-teal-500/10 border border-teal-600/15 flex items-center justify-center text-teal-700">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="3" width="7" height="7" rx="1.5" />
              <rect x="14" y="3" width="7" height="7" rx="1.5" />
              <rect x="3" y="14" width="7" height="7" rx="1.5" />
              <rect x="14" y="14" width="7" height="7" rx="1.5" />
            </svg>
          </div>
          <p className="text-xs font-semibold text-slate-800">Chunk Inspector</p>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            Click any 100 m cell or AI priority row to inspect fuel hazard, local slope, neighbours, and proximity.
          </p>
        </div>
      </div>
    )
  }

  const cell = matrix[row][col]
  const rows = matrix.length
  const cols = matrix[0]?.length || 64
  const sector = getSectorCode(row, col, rows, cols)

  const fireStatus =
    cell.fire === 0
      ? 'Unburnt'
      : cell.fire === 1
        ? 'Active Fire'
        : cell.fire === 2
          ? 'Burned'
          : 'Unknown'

  const fireBadgeClass =
    cell.fire === 0
      ? 'bg-emerald-50/90 text-emerald-700 border-emerald-200/80'
      : cell.fire === 1
        ? 'bg-red-50/95 text-red-700 border-red-200/90'
        : 'bg-slate-200/80 text-slate-700 border-slate-300/80'

  const terrainKey = resolveTerrainKey(cell.terrain)
  const terrainLabel = terrainKey
    ? TERRAIN_META[terrainKey].label
    : typeof cell.terrain === 'string' && cell.terrain.trim()
      ? cell.terrain.replace(/_/g, ' ')
      : 'Unknown'

  const hasFuel = typeof cell.fuel === 'number' && Number.isFinite(cell.fuel)
  const fuelPct = hasFuel ? Math.max(0, Math.min(100, cell.fuel)) : 0
  const hazard = fuelHazardTier(fuelPct, terrainKey)
  const spreadMult = effectiveSpreadMultiplier(cell, terrainKey)
  const easeLabel = TERRAIN_META[terrainKey]?.ease || 'Moderate'
  const elevationLabel =
    cell.elevation !== undefined && cell.elevation !== null ? `${cell.elevation} m` : '—'

  return (
    <div className="w-80 shrink-0 glass-panel border-y-0 border-r-0 border-l border-white/75 overflow-y-auto">
      {/* Sticky Frosted Title */}
      <div className="px-5 py-4 border-b border-white/70 sticky top-0 z-10 bg-white/55 backdrop-blur-xl">
        <div className="flex items-center justify-between gap-2">
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
            Chunk Inspector
          </p>
          <span className="glass-control px-2 py-0.5 rounded-full text-[10px] font-semibold text-teal-800">
            Sector {sector}
          </span>
        </div>
        <h2 className="text-sm font-semibold text-slate-900 tabular-nums mt-1">
          R{row}, C{col}
          <span className="text-xs font-normal text-slate-500 ml-1.5">
            ({cellSize} m × {cellSize} m)
          </span>
        </h2>
      </div>

      <div className="p-4 space-y-3.5 text-xs tabular-nums">
        {/* Terrain & Fuel Hero Card */}
        <div className="glass-card rounded-2xl p-3.5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              {terrainKey && <TerrainIcon type={terrainKey} size={24} />}
              <div>
                <p className="text-[9.5px] uppercase tracking-[0.1em] text-slate-400 font-semibold">
                  Terrain Class
                </p>
                <p className="text-[13px] font-semibold text-slate-900 capitalize">
                  {terrainLabel}
                </p>
              </div>
            </div>
            <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${fireBadgeClass}`}>
              {fireStatus}
            </span>
          </div>

          <div>
            <div className="flex justify-between text-[11px] mb-1">
              <span className="text-slate-500">Fuel Load</span>
              <span className="font-semibold text-slate-800">
                {hasFuel ? `${fuelPct}%` : '—'}{' '}
                <span className={`text-[10px] ml-0.5 ${hazard.color}`}>({hazard.label})</span>
              </span>
            </div>
            <div className="w-full h-2 rounded-full bg-slate-900/[0.08] overflow-hidden p-[1px]">
              <div
                className={`h-full rounded-full transition-smooth ${hazard.bar}`}
                style={{ width: `${fuelPct}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 pt-1">
            <div className="rounded-xl bg-white/55 border border-white/75 px-2.5 py-1.5">
              <p className="text-[9.5px] text-slate-400 uppercase tracking-[0.06em]">Spread Factor</p>
              <p className="text-xs font-semibold text-slate-900 mt-0.5">
                {spreadMult === 0 ? '0.0× (Stop)' : `${spreadMult.toFixed(2)}×`}
              </p>
            </div>
            <div className="rounded-xl bg-white/55 border border-white/75 px-2.5 py-1.5">
              <p className="text-[9.5px] text-slate-400 uppercase tracking-[0.06em]">Line Ease</p>
              <p className="text-xs font-semibold text-slate-900 mt-0.5">{easeLabel}</p>
            </div>
          </div>
        </div>

        {/* Spatial Coordinates */}
        <div className="glass-card rounded-2xl p-3.5 space-y-2">
          <h3 className="text-[10px] font-semibold text-slate-400 uppercase tracking-[0.12em]">
            Position &amp; Footprint
          </h3>
          <div className="divide-y glass-divider text-[11.5px]">
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">Origin Offset</span>
              <span className="font-medium text-slate-800">
                {col * cellSize} m E, {row * cellSize} m S
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">X Bounds</span>
              <span className="font-medium text-slate-800">
                {col * cellSize}–{(col + 1) * cellSize} m
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">Y Bounds</span>
              <span className="font-medium text-slate-800">
                {row * cellSize}–{(row + 1) * cellSize} m
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">Chunk Area</span>
              <span className="font-medium text-slate-800">
                {((cellSize * cellSize) / 10000).toFixed(2)} ha
              </span>
            </div>
          </div>
        </div>

        {/* Elevation Gradient & 4-Neighbour Cross */}
        {ctx && (
          <div className="glass-card rounded-2xl p-3.5 space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-[10px] font-semibold text-slate-400 uppercase tracking-[0.12em]">
                Relief &amp; Neighbours
              </h3>
              <span className="text-[11px] font-semibold text-slate-800">{elevationLabel}</span>
            </div>

            <div className="grid grid-cols-3 gap-1.5 text-center">
              <div className="rounded-lg bg-white/55 border border-white/75 py-1.5">
                <p className="text-[9px] text-slate-400 uppercase">Slope</p>
                <p className="text-[11px] font-semibold text-slate-900">
                  {ctx.slopeDeg !== null ? `${ctx.slopeDeg}°` : '—'}
                </p>
              </div>
              <div className="rounded-lg bg-white/55 border border-white/75 py-1.5">
                <p className="text-[9px] text-slate-400 uppercase">Uphill</p>
                <p className="text-[11px] font-semibold text-slate-900">{ctx.aspect}</p>
              </div>
              <div className="rounded-lg bg-white/55 border border-white/75 py-1.5">
                <p className="text-[9px] text-slate-400 uppercase">Relief</p>
                <p className="text-[11px] font-semibold text-slate-900">
                  {ctx.maxElev !== null && ctx.minElev !== null ? `${ctx.maxElev - ctx.minElev} m` : '—'}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-1.5 pt-1">
              <div />
              <NeighbourTile label="N" nb={ctx.n} />
              <div />
              <NeighbourTile label="W" nb={ctx.w} />
              <div className="h-11 rounded-lg bg-slate-900/90 text-white flex flex-col items-center justify-center text-[9px] shadow-sm">
                <span className="font-bold">HERE</span>
                <span className="text-slate-300 text-[8.5px]">{elevationLabel}</span>
              </div>
              <NeighbourTile label="E" nb={ctx.e} />
              <div />
              <NeighbourTile label="S" nb={ctx.s} />
              <div />
            </div>

            {ctx.touchingBarriers.length > 0 && (
              <p className="text-[10px] text-teal-800 bg-teal-50/75 border border-teal-200/70 rounded-lg px-2 py-1">
                Adjacent anchor: <strong>{ctx.touchingBarriers.join(', ')}</strong>
              </p>
            )}
          </div>
        )}

        {/* Proximity & Anchors */}
        {ctx && (
          <div className="glass-card rounded-2xl p-3.5 space-y-2">
            <h3 className="text-[10px] font-semibold text-slate-400 uppercase tracking-[0.12em]">
              Key Distances
            </h3>
            <div className="divide-y glass-divider text-[11px]">
              <div className="flex justify-between py-1.5 gap-2">
                <span className="text-slate-500">Nearest Active Fire</span>
                <span className="font-semibold text-orange-700 text-right">
                  {ctx.nearestFire
                    ? ctx.nearestFire.dist === 0
                      ? 'This chunk'
                      : `${(ctx.nearestFire.dist / 1000).toFixed(2)} km ${ctx.nearestFire.dir}`
                    : 'None'}
                </span>
              </div>
              <div className="flex justify-between py-1.5 gap-2">
                <span className="text-slate-500">Nearest Station</span>
                <span className="font-semibold text-slate-800 text-right">
                  {ctx.nearestStation
                    ? ctx.nearestStation.dist === 0
                      ? 'This chunk'
                      : `${(ctx.nearestStation.dist / 1000).toFixed(2)} km ${ctx.nearestStation.dir}`
                    : 'None'}
                </span>
              </div>
              <div className="flex justify-between py-1.5 gap-2">
                <span className="text-slate-500">Nearest River/Road</span>
                <span className="font-semibold text-sky-800 text-right">
                  {ctx.nearestAnchor
                    ? ctx.nearestAnchor.dist === 0
                      ? 'On break'
                      : `${ctx.nearestAnchor.dist} m (${ctx.nearestAnchor.label})`
                    : 'None'}
                </span>
              </div>
            </div>
            <p className="text-[9.5px] text-slate-400">
              Straight-line grid distance; road-routed truck ETAs appear in the Forecast table.
            </p>
          </div>
        )}

        {/* Contextual Tactical Note */}
        {cell.fire === 1 && (
          <div className="rounded-2xl bg-red-50/75 backdrop-blur-md border border-red-200/80 p-3.5">
            <p className="text-[11px] font-semibold text-red-800 mb-1">Active fire source</p>
            <p className="text-[11px] text-red-700/90 leading-relaxed">
              Contributes ember pressure to cardinal neighbours. Use <strong>Ignite</strong> mode to toggle what-if seeds and re-run <strong>Predict</strong>.
            </p>
          </div>
        )}

        {cell.fire === 2 && (
          <div className="rounded-2xl bg-slate-100/70 backdrop-blur-md border border-slate-300/70 p-3.5">
            <p className="text-[11px] font-semibold text-slate-700 mb-1">Burned scar</p>
            <p className="text-[11px] text-slate-600 leading-relaxed">
              Fuel depleted in current grid; can anchor indirect lines while monitoring for re-ignition.
            </p>
          </div>
        )}

        {cell.fire === 0 && (terrainKey === 'river' || terrainKey === 'road') && (
          <div className="rounded-2xl bg-sky-50/70 backdrop-blur-md border border-sky-200/75 p-3.5">
            <p className="text-[11px] font-semibold text-sky-800 mb-1">Natural firebreak</p>
            <p className="text-[11px] text-sky-700/90 leading-relaxed">
              Non-burnable surface ({terrainLabel}). Ideal anchor edge when cutting containment lines on adjacent grass or tree chunks.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
