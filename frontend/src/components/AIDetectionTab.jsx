import { useEffect, useState } from 'react'
import { apiService } from '../services/api'

const SEVERITY_BADGE = {
  CRITICAL: 'bg-red-500/20 text-red-900 border-red-300/70',
  HIGH: 'bg-orange-500/20 text-orange-900 border-orange-300/70',
  MODERATE: 'bg-amber-500/20 text-amber-900 border-amber-300/70',
  'SUNSET / LOW': 'bg-sky-500/20 text-sky-900 border-sky-300/70',
  LOW: 'bg-teal-500/18 text-teal-900 border-teal-300/70',
}

function hasConfirmedFire(result) {
  const metrics = result?.metrics || {}
  if (metrics.sunset_suspected) return false
  const boxes = Array.isArray(result?.detections) ? result.detections : []
  return boxes.some((d) => d?.label === 'fire')
}

function buildMarkdownReport(result, generatedAt) {
  const metrics = result?.metrics || {}
  const boxes = Array.isArray(result?.detections) ? result.detections : []
  const size = Array.isArray(result?.image_size)
    ? `${result.image_size[0]}×${result.image_size[1]} px`
    : '—'
  const detected = hasConfirmedFire(result)

  const lines = [
    '# PHOENIX X — Image Fire Detection Report',
    '',
    `- **Generated:** ${generatedAt}`,
    `- **Source File:** ${result?.filename || 'uploaded_image'}`,
    `- **Image Dimensions:** ${size}`,
    `- **Detector Engine:** ${result?.engine || 'detection'}`,
    `- **Result:** ${detected ? 'Detected' : 'Not Detected'}`,
    `- **Severity:** ${detected ? metrics.severity || 'LOW' : 'NONE'}`,
    `- **Flame Coverage:** ${detected ? `${metrics.flame_pct ?? 0}%` : '0%'}`,
    `- **Smoke Coverage:** ${metrics.smoke_pct ?? 0}%`,
    '',
    '## Detections',
    '',
  ]

  if (!detected || boxes.length === 0) {
    lines.push('Not Detected')
  } else {
    lines.push('| # | Class | Confidence | Box (px) | Area % |')
    lines.push('| --- | --- | --- | --- | --- |')
    for (const d of boxes) {
      const px = Array.isArray(d.bbox_px) ? `[${d.bbox_px.join(', ')}]` : '—'
      lines.push(
        `| ${d.id ?? ''} | ${d.label ?? 'unknown'} | ${Math.round((d.confidence ?? 0) * 100)}% | ${px} | ${d.area_pct ?? 0}% |`
      )
    }
  }

  return lines.join('\n')
}

function openPdfReport(result, generatedAt) {
  const metrics = result?.metrics || {}
  const boxes = Array.isArray(result?.detections) ? result.detections : []
  const size = Array.isArray(result?.image_size)
    ? `${result.image_size[0]} × ${result.image_size[1]} px`
    : '—'
  const baseName = (result?.filename || 'fire_detection').replace(/\.[^.]+$/, '')
  const detected = hasConfirmedFire(result)

  const rowsHtml =
    !detected || boxes.length === 0
      ? `<tr><td colspan="5" style="text-align:center;color:#64748b;padding:12px;">Not Detected</td></tr>`
      : boxes
          .map((d) => {
            const px = Array.isArray(d.bbox_px) ? `[${d.bbox_px.join(', ')}]` : '—'
            return `
              <tr>
                <td>${d.id ?? ''}</td>
                <td style="text-transform:capitalize;font-weight:600;">${d.label ?? 'unknown'}</td>
                <td>${Math.round((d.confidence ?? 0) * 100)}%</td>
                <td style="font-family:monospace;font-size:11px;">${px}</td>
                <td>${d.area_pct ?? 0}%</td>
              </tr>`
          })
          .join('')

  const imgHtml = result?.annotated_image
    ? `<div class="section">
         <h2>Annotated Detection Image</h2>
         <img src="${result.annotated_image}" alt="Detection Preview" class="preview" />
       </div>`
    : ''

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${baseName}_report</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: #0f172a;
      margin: 0;
      padding: 32px;
      background: #ffffff;
    }
    .header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      border-bottom: 2px solid #ea580c;
      padding-bottom: 14px;
      margin-bottom: 20px;
    }
    .brand { font-size: 20px; font-weight: 800; letter-spacing: -0.02em; color: #0f172a; }
    .sub { font-size: 12px; color: #64748b; margin-top: 2px; }
    .badge {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      background: #f1f5f9;
      color: #0f172a;
      border: 1px solid #cbd5e1;
    }
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      margin-bottom: 18px;
      font-size: 12px;
    }
    .meta-item {
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      padding: 8px 10px;
      background: #f8fafc;
    }
    .meta-label { font-size: 10px; text-transform: uppercase; color: #64748b; font-weight: 600; }
    .meta-val { font-weight: 600; margin-top: 2px; word-break: break-all; }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      margin-bottom: 20px;
      text-align: center;
    }
    .kpi {
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 12px 8px;
    }
    .kpi-label { font-size: 10px; text-transform: uppercase; color: #64748b; font-weight: 700; }
    .kpi-val { font-size: 18px; font-weight: 800; margin-top: 4px; }
    .section { margin-top: 18px; }
    h2 { font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: #334155; margin: 0 0 8px; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { border: 1px solid #cbd5e1; padding: 7px 10px; text-align: left; }
    th { background: #f1f5f9; font-size: 10px; text-transform: uppercase; color: #475569; }
    .preview {
      max-width: 100%;
      max-height: 360px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      display: block;
    }
    @media print {
      body { padding: 12px; }
    }
  </style>
</head>
<body>
  <div class="header">
    <div>
      <div class="brand">PHOENIX X — FireWatch</div>
      <div class="sub">Image Fire Detection Report</div>
    </div>
    <div class="badge">${detected ? metrics.severity || 'LOW' : 'NOT DETECTED'}</div>
  </div>

  <div class="meta-grid">
    <div class="meta-item"><div class="meta-label">Source File</div><div class="meta-val">${result?.filename || 'uploaded_image'}</div></div>
    <div class="meta-item"><div class="meta-label">Generated</div><div class="meta-val">${generatedAt}</div></div>
    <div class="meta-item"><div class="meta-label">Dimensions / Engine</div><div class="meta-val">${size} · ${result?.engine || 'detection'}</div></div>
  </div>

  <div class="kpi-grid">
    <div class="kpi"><div class="kpi-label">Result</div><div class="kpi-val">${detected ? 'Detected' : 'Not Detected'}</div></div>
    <div class="kpi"><div class="kpi-label">Flame Coverage</div><div class="kpi-val" style="color:#b91c1c;">${detected ? `${metrics.flame_pct ?? 0}%` : '0%'}</div></div>
    <div class="kpi"><div class="kpi-label">Smoke Coverage</div><div class="kpi-val">${metrics.smoke_pct ?? 0}%</div></div>
  </div>

  ${imgHtml}

  <div class="section">
    <h2>Bounding Box Detections (${detected ? boxes.length : 0})</h2>
    <table>
      <thead>
        <tr>
          <th>#</th>
          <th>Class</th>
          <th>Confidence</th>
          <th>Box (px)</th>
          <th>Area %</th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
    </table>
  </div>
</body>
</html>`

  const win = window.open('', '_blank', 'width=900,height=700')
  if (!win) {
    alert('Popup blocked. Please allow popups for this site to download the PDF report.')
    return
  }
  win.document.open()
  win.document.write(html)
  win.document.close()
  win.focus()
  setTimeout(() => {
    win.print()
  }, 300)
}

function downloadFile(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

export default function AIDetectionTab() {
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [confThreshold, setConfThreshold] = useState(0.35)
  const [detecting, setDetecting] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [generatedAt, setGeneratedAt] = useState(null)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null)
      return
    }
    const url = URL.createObjectURL(selectedFile)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [selectedFile])

  const handleRunDetection = async (e) => {
    e.preventDefault()
    if (!selectedFile) {
      setError('Please choose an image first.')
      return
    }
    setDetecting(true)
    setError(null)
    setCopied(false)
    try {
      const res = await apiService.runDetection(selectedFile, 'detection', confThreshold)
      setResult(res)
      setGeneratedAt(new Date().toLocaleString())
    } catch (err) {
      setError(err.message)
    } finally {
      setDetecting(false)
    }
  }

  const handleCopyReport = async () => {
    if (!result || !generatedAt) return
    try {
      await navigator.clipboard.writeText(buildMarkdownReport(result, generatedAt))
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      setError('Could not copy report automatically.')
    }
  }

  const baseName = (result?.filename || 'fire_detection').replace(/\.[^.]+$/, '')
  const metrics = result?.metrics || {}
  const detections = Array.isArray(result?.detections) ? result.detections : []
  const detected = hasConfirmedFire(result)

  return (
    <div className="phoenix-ambient rounded-3xl p-4 sm:p-5 space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 items-start">
        {/* 1. Image Upload Section */}
        <form onSubmit={handleRunDetection} className="glass-surface rounded-2xl p-4 sm:p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-orange-700">
                Image Fire Detection
              </p>
              <h2 className="text-base font-semibold text-slate-900 mt-0.5">
                Upload Image
              </h2>
            </div>
            <label className="text-[11px] text-slate-600 tabular-nums flex items-center gap-2">
              Conf. {Math.round(confThreshold * 100)}%
              <input
                type="range"
                min="0.15"
                max="0.85"
                step="0.05"
                value={confThreshold}
                onChange={(e) => setConfThreshold(Number(e.target.value))}
                className="w-24 accent-orange-600 cursor-pointer"
              />
            </label>
          </div>

          <label className="glass-card rounded-2xl p-5 flex flex-col items-center justify-center text-center cursor-pointer border-dashed border-white/85 hover:border-white transition-smooth min-h-[260px]">
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                setSelectedFile(e.target.files?.[0] || null)
                setResult(null)
                setGeneratedAt(null)
                setError(null)
              }}
            />
            {detected && result?.annotated_image ? (
              <img
                src={result.annotated_image}
                alt="Annotated detection result"
                className="max-h-72 w-full rounded-xl object-contain shadow-sm border border-white/80 mb-2"
              />
            ) : previewUrl ? (
              <img
                src={previewUrl}
                alt="Selected image preview"
                className="max-h-64 w-full rounded-xl object-contain shadow-sm border border-white/80 mb-2"
              />
            ) : (
              <div className="w-11 h-11 rounded-2xl bg-orange-500/12 border border-white/80 flex items-center justify-center text-orange-700 mb-2">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
              </div>
            )}
            <span className="text-xs font-semibold text-slate-800">
              {selectedFile ? selectedFile.name : 'Click to upload an aerial, drone, or satellite image'}
            </span>
            <span className="text-[10.5px] text-slate-500 mt-0.5">
              PNG, JPG, or WebP
            </span>
          </label>

          <button
            type="submit"
            disabled={detecting || !selectedFile}
            className="w-full py-2.5 rounded-xl bg-gradient-to-r from-orange-600 to-amber-600 text-white text-xs font-semibold hover:from-orange-500 hover:to-amber-500 disabled:opacity-50 shadow-[0_6px_18px_-6px_rgba(234,88,12,0.55)] ring-1 ring-white/30 transition-smooth"
          >
            {detecting ? 'Analyzing Image…' : 'Run Detection'}
          </button>

          {error && (
            <div className="glass-danger rounded-xl px-3 py-2 text-xs text-red-900">
              {error}
            </div>
          )}
        </form>

        {/* 2. Report Generation Section */}
        <section className="glass-surface rounded-2xl p-4 sm:p-5 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-teal-700">
                Prediction Summary
              </p>
              <h2 className="text-base font-semibold text-slate-900 mt-0.5">
                Detection Report
              </h2>
            </div>

            {result && (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => openPdfReport(result, generatedAt)}
                  className="px-3 py-1 rounded-lg bg-gradient-to-r from-orange-600 to-amber-600 hover:from-orange-500 hover:to-amber-500 text-white text-[11px] font-semibold shadow-sm transition-smooth"
                >
                  Download PDF
                </button>
                <button
                  type="button"
                  onClick={handleCopyReport}
                  className="glass-control px-2.5 py-1 rounded-lg text-[11px] font-semibold text-slate-800 hover:bg-white/85 transition-smooth"
                >
                  {copied ? 'Copied' : 'Copy'}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadFile(
                      JSON.stringify(result, null, 2),
                      `${baseName}_report.json`,
                      'application/json'
                    )
                  }
                  className="glass-control px-2.5 py-1 rounded-lg text-[11px] font-semibold text-slate-800 hover:bg-white/85 transition-smooth"
                >
                  .JSON
                </button>
              </div>
            )}
          </div>

          {!result ? (
            <div className="glass-card rounded-2xl p-8 text-center text-xs text-slate-500 min-h-[260px] flex flex-col items-center justify-center gap-1.5">
              <p className="font-semibold text-slate-700">No prediction report yet</p>
              <p>Upload an image on the left and click Run Detection to generate a PDF report.</p>
            </div>
          ) : (
            <div className="space-y-3 text-xs tabular-nums">
              <div className="glass-card rounded-2xl p-3.5 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-semibold text-slate-900">{result.filename}</p>
                  <p className="text-[10.5px] text-slate-500">
                    {generatedAt} · {result.image_size?.[0]}×{result.image_size?.[1]} px · {result.engine}
                  </p>
                </div>
                <span
                  className={`px-2.5 py-0.5 rounded-full border text-[10px] font-bold ${
                    detected
                      ? SEVERITY_BADGE[metrics.severity] || SEVERITY_BADGE.LOW
                      : 'bg-slate-200/80 text-slate-700 border-slate-300/80'
                  }`}
                >
                  {detected ? metrics.severity || 'LOW' : 'NOT DETECTED'}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="glass-card rounded-xl p-2.5">
                  <p className="text-[9.5px] uppercase text-slate-500 font-semibold">Result</p>
                  <p className="text-sm font-bold text-slate-900 mt-0.5">
                    {detected ? 'Detected' : 'Not Detected'}
                  </p>
                </div>
                <div className="glass-card rounded-xl p-2.5">
                  <p className="text-[9.5px] uppercase text-slate-500 font-semibold">Flame</p>
                  <p className="text-sm font-bold text-red-700 mt-0.5">
                    {detected ? `${metrics.flame_pct ?? 0}%` : '0%'}
                  </p>
                </div>
                <div className="glass-card rounded-xl p-2.5">
                  <p className="text-[9.5px] uppercase text-slate-500 font-semibold">Smoke</p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">{metrics.smoke_pct ?? 0}%</p>
                </div>
              </div>

              {detected && detections.length > 0 && (
                <div className="glass-card rounded-2xl overflow-x-auto max-h-44 overflow-y-auto">
                  <table className="w-full text-left border-collapse text-[11px]">
                    <thead className="bg-white/45 border-b glass-divider text-[9.5px] uppercase text-slate-600 sticky top-0">
                      <tr>
                        <th className="py-1.5 px-3 font-semibold">#</th>
                        <th className="py-1.5 px-3 font-semibold">Class</th>
                        <th className="py-1.5 px-3 font-semibold">Conf.</th>
                        <th className="py-1.5 px-3 font-semibold">Area</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y glass-divider">
                      {detections.map((d) => (
                        <tr key={d.id}>
                          <td className="py-1.5 px-3 text-slate-500">{d.id}</td>
                          <td className="py-1.5 px-3 font-semibold capitalize text-slate-900">
                            {d.label}
                          </td>
                          <td className="py-1.5 px-3 font-semibold text-orange-700">
                            {Math.round((d.confidence ?? 0) * 100)}%
                          </td>
                          <td className="py-1.5 px-3 text-slate-600">{d.area_pct ?? 0}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
