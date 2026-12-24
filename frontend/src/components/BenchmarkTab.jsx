import { useEffect, useMemo, useRef, useState } from 'react'
import { apiService } from '../services/api'

function BenchmarkSpreadMap({ dataDir, threshold }) {
  const canvasRef = useRef(null)
  const [scenarioId, setScenarioId] = useState('CAL01')
  const [cutoffStep, setCutoffStep] = useState(18)
  const [layer, setLayer] = useState('step6')
  const [snapshot, setSnapshot] = useState(null)
  const [hoverInfo, setHoverInfo] = useState(null)
  const [mapError, setMapError] = useState(null)

  useEffect(() => {
    if (!dataDir.trim()) return
    let cancelled = false
    apiService
      .getBenchmarkMap(dataDir.trim(), scenarioId, cutoffStep, Number(threshold))
      .then((res) => {
        if (!cancelled) {
          setSnapshot(res)
          setMapError(null)
        }
      })
      .catch((err) => {
        if (!cancelled) setMapError(err.message)
      })
    return () => {
      cancelled = true
    }
  }, [dataDir, scenarioId, cutoffStep, threshold])

  useEffect(() => {
    const canvas = canvasRef.current
    const g = snapshot?.grid
    if (!canvas || !g) return
    const size = 64
    const cellPx = 8
    canvas.width = size * cellPx
    canvas.height = size * cellPx
    const ctx = canvas.getContext('2d')

    for (let i = 0; i < size * size; i++) {
      const r = Math.floor(i / size)
      const c = i % size
      const x = c * cellPx
      const y = r * cellPx

      let fill = g.burnable[i] ? '#e2e8f0' : '#93c5fd'
      if (g.affected_now[i]) fill = '#475569'
      if (g.burning_now[i]) fill = '#dc2626'

      if (layer === 'step3') {
        const p = g.prob_new_3[i] || 0
        if (g.pred_new_3[i]) fill = '#f97316'
        else if (p >= 0.08) fill = `rgba(251, 146, 60, ${Math.min(0.85, 0.25 + p)})`
      } else if (layer === 'step6') {
        const p = g.prob_new_6[i] || 0
        if (g.pred_new_6[i]) fill = '#ea580c'
        else if (p >= 0.08) fill = `rgba(234, 88, 12, ${Math.min(0.9, 0.25 + p)})`
      }

      ctx.fillStyle = fill
      ctx.fillRect(x, y, cellPx, cellPx)
    }
  }, [snapshot, layer])

  const handleMouseMove = (e) => {
    const canvas = canvasRef.current
    const g = snapshot?.grid
    if (!canvas || !g) return
    const rect = canvas.getBoundingClientRect()
    const col = Math.min(63, Math.max(0, Math.floor(((e.clientX - rect.left) / rect.width) * 64)))
    const row = Math.min(63, Math.max(0, Math.floor(((e.clientY - rect.top) / rect.height) * 64)))
    const idx = row * 64 + col
    setHoverInfo({
      cellId: `C${String(idx).padStart(4, '0')}`,
      row,
      col,
      thermal: g.thermal[idx],
      p3: g.prob_new_3[idx],
      p6: g.prob_new_6[idx],
    })
  }

  return (
    <div className="glass-surface rounded-2xl p-4 sm:p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-teal-700">
            CSV Location Spread Map · 64×64 · 100 m/cell · 10-min interval
          </p>
          <h3 className="text-base font-semibold text-slate-900">
            {scenarioId} — Cutoff Step {cutoffStep} (T+{cutoffStep * 10} min)
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {['CAL01', 'BLIND01', 'BLIND02'].map((sid) => (
            <button
              key={sid}
              type="button"
              onClick={() => setScenarioId(sid)}
              className={`px-2.5 py-1 rounded-lg font-semibold ${
                scenarioId === sid ? 'bg-slate-900 text-white' : 'glass-control text-slate-700'
              }`}
            >
              {sid}
            </button>
          ))}
          <select
            value={cutoffStep}
            onChange={(e) => setCutoffStep(Number(e.target.value))}
            className="glass-control px-2.5 py-1 rounded-lg text-slate-900 tabular-nums"
          >
            {[18, 30, 42, 54, 66].map((step) => (
              <option key={step} value={step}>
                Step {step} ({step * 10}m)
              </option>
            ))}
          </select>
          <select
            value={layer}
            onChange={(e) => setLayer(e.target.value)}
            className="glass-control px-2.5 py-1 rounded-lg text-slate-900"
          >
            <option value="current">Current State</option>
            <option value="step3">+3 Steps (30m)</option>
            <option value="step6">+6 Steps (60m)</option>
          </select>
        </div>
      </div>

      {mapError && <div className="glass-danger rounded-xl px-3 py-2 text-xs text-red-900">{mapError}</div>}

      <div className="flex flex-col lg:flex-row gap-4 items-start">
        <canvas
          ref={canvasRef}
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setHoverInfo(null)}
          className="w-full max-w-[512px] aspect-square rounded-2xl border border-white/80 shadow-sm cursor-crosshair"
        />

        <div className="flex-1 space-y-2.5 text-xs tabular-nums">
          <div className="glass-card rounded-xl p-3 space-y-1">
            <p className="font-semibold text-slate-900">Hover Inspector</p>
            {hoverInfo ? (
              <p className="text-slate-700">
                {hoverInfo.cellId} (R{hoverInfo.row}, C{hoverInfo.col}) · Thermal {hoverInfo.thermal} ·
                +30m p={hoverInfo.p3} · +60m p={hoverInfo.p6}
              </p>
            ) : (
              <p className="text-slate-500">Move over the 64×64 grid to inspect a 100 m cell.</p>
            )}
          </div>

          {snapshot?.weather && (
            <div className="glass-card rounded-xl p-3 space-y-1">
              <p className="font-semibold text-slate-900">Causal Weather at Cutoff</p>
              <p className="text-slate-700">
                Wind {snapshot.weather.wind_speed_kmh} km/h from {snapshot.weather.wind_from_deg}° ·{' '}
                {snapshot.weather.temp_c}°C · RH {snapshot.weather.humidity_pct}%
              </p>
            </div>
          )}

          <div className="glass-card rounded-xl p-3 space-y-1 text-[11px] text-slate-600">
            <p><span className="font-semibold text-red-700">Red:</span> Burning now</p>
            <p><span className="font-semibold text-slate-700">Slate:</span> Affected / burned scar</p>
            <p><span className="font-semibold text-orange-700">Orange:</span> Predicted new spread (+3 / +6 steps)</p>
            <p><span className="font-semibold text-sky-700">Blue:</span> Non-burnable / barrier</p>
          </div>
        </div>
      </div>
    </div>
  )
}

export default function BenchmarkTab() {
  const [dataDir, setDataDir] = useState(
    'C:\\Users\\LENOVO\\OneDrive\\Desktop\\phoenix_x\\backend\\benchmark_data'
  )
  const [outputDir, setOutputDir] = useState(
    'C:\\Users\\LENOVO\\OneDrive\\Desktop\\phoenix_x\\backend\\benchmark_out'
  )
  const [threshold, setThreshold] = useState(0.2)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState(null)
  const [report, setReport] = useState(null)

  const handleRun = async (e) => {
    e.preventDefault()
    setRunning(true)
    setError(null)
    try {
      const res = await apiService.runBenchmark({
        data_dir: dataDir.trim(),
        output_dir: outputDir.trim() || 'benchmark_out',
        threshold: Number(threshold),
      })
      setReport(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setRunning(false)
    }
  }

  const metrics = report?.calibration_metrics || {}
  const auditRows = useMemo(
    () => (Array.isArray(report?.checkpoint_audit) ? report.checkpoint_audit : []),
    [report]
  )

  return (
    <div className="phoenix-ambient rounded-3xl p-4 sm:p-5 space-y-4">
      <form onSubmit={handleRun} className="glass-surface rounded-2xl p-4 sm:p-5 space-y-3.5">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-orange-700">
            Judge Evaluation
          </p>
          <h2 className="text-lg font-semibold text-slate-900 mt-0.5">
            Causal Benchmark &amp; Blind Forecasts
          </h2>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 items-end text-xs">
          <label className="lg:col-span-5 space-y-0.5">
            <span className="text-[10px] uppercase text-slate-500 font-semibold">CSV Folder</span>
            <input
              type="text"
              value={dataDir}
              onChange={(e) => setDataDir(e.target.value)}
              className="glass-control w-full px-3 py-1.5 rounded-xl text-slate-900"
            />
          </label>

          <label className="lg:col-span-4 space-y-0.5">
            <span className="text-[10px] uppercase text-slate-500 font-semibold">Output Folder</span>
            <input
              type="text"
              value={outputDir}
              onChange={(e) => setOutputDir(e.target.value)}
              className="glass-control w-full px-3 py-1.5 rounded-xl text-slate-900"
            />
          </label>

          <label className="lg:col-span-1 space-y-0.5">
            <span className="text-[10px] uppercase text-slate-500 font-semibold">Thresh</span>
            <input
              type="number"
              min="0.05"
              max="0.95"
              step="0.05"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
              className="glass-control w-full px-2 py-1.5 rounded-xl text-slate-900 tabular-nums"
            />
          </label>

          <button
            type="submit"
            disabled={running || !dataDir.trim()}
            className="lg:col-span-2 py-1.5 px-3 rounded-xl bg-gradient-to-r from-orange-600 to-amber-600 text-white font-semibold disabled:opacity-50"
          >
            {running ? 'Running…' : 'Run Benchmark'}
          </button>
        </div>

        {error && (
          <div className="glass-danger rounded-xl px-3 py-2 text-xs text-red-900">
            {error}
          </div>
        )}
      </form>

      {report && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 text-xs tabular-nums">
            <div className="glass-card rounded-2xl p-3.5">
              <p className="text-[10px] uppercase text-slate-500 font-semibold">Brier (+3)</p>
              <p className="text-xl font-bold text-slate-900 mt-1">
                {metrics.brier_new_affected_3 ?? '—'}
              </p>
            </div>
            <div className="glass-card rounded-2xl p-3.5">
              <p className="text-[10px] uppercase text-slate-500 font-semibold">Brier (+6)</p>
              <p className="text-xl font-bold text-slate-900 mt-1">
                {metrics.brier_new_affected_6 ?? '—'}
              </p>
            </div>
            <div className="glass-card rounded-2xl p-3.5">
              <p className="text-[10px] uppercase text-slate-500 font-semibold">F1 (+3)</p>
              <p className="text-xl font-bold text-teal-800 mt-1">
                {metrics.f1_new_affected_3 ?? '—'}
              </p>
            </div>
            <div className="glass-card rounded-2xl p-3.5">
              <p className="text-[10px] uppercase text-slate-500 font-semibold">F1 (+6)</p>
              <p className="text-xl font-bold text-teal-800 mt-1">
                {metrics.f1_new_affected_6 ?? '—'}
              </p>
            </div>
            <div className="glass-card rounded-2xl p-3.5">
              <p className="text-[10px] uppercase text-slate-500 font-semibold">Blind Rows</p>
              <p className="text-xl font-bold text-orange-700 mt-1">
                {report.prediction_rows ?? 0}
              </p>
            </div>
          </div>

          <div className="glass-surface rounded-2xl p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-slate-900">
                Checkpoint Audit (CAL01, BLIND01, BLIND02)
              </h3>
              <span className="text-[11px] text-slate-500 truncate max-w-full">
                {report.predictions_file}
              </span>
            </div>

            <div className="glass-card rounded-2xl overflow-x-auto max-h-80 overflow-y-auto">
              <table className="w-full text-left border-collapse text-xs tabular-nums">
                <thead className="bg-white/55 border-b glass-divider text-[10px] uppercase text-slate-600 sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Scenario</th>
                    <th className="py-2 px-3">Cutoff</th>
                    <th className="py-2 px-3">Thermal Cells</th>
                    <th className="py-2 px-3">Weather Pkts</th>
                    <th className="py-2 px-3">Pred +3</th>
                    <th className="py-2 px-3">Pred +6</th>
                  </tr>
                </thead>
                <tbody className="divide-y glass-divider">
                  {auditRows.map((row, idx) => (
                    <tr key={`${row.scenario_id}-${row.cutoff_step}-${idx}`}>
                      <td className="py-1.5 px-3 font-semibold text-slate-900">{row.scenario_id}</td>
                      <td className="py-1.5 px-3">T{row.cutoff_step}</td>
                      <td className="py-1.5 px-3">{row.fused_thermal_cells ?? '—'}</td>
                      <td className="py-1.5 px-3">{row.weather_packets_used ?? '—'}</td>
                      <td className="py-1.5 px-3 text-orange-700 font-semibold">
                        {row.pred_pos_3 ?? '—'}
                      </td>
                      <td className="py-1.5 px-3 text-teal-800 font-semibold">
                        {row.pred_pos_6 ?? '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      <BenchmarkSpreadMap dataDir={dataDir} threshold={threshold} />
    </div>
  )
}
