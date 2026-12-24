import { useCallback, useEffect, useMemo, useState } from 'react'
import { apiService } from '../services/api'

function unwrapAlerts(data) {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.alerts)) return data.alerts
  return []
}

function severityStyle(raw) {
  const s = String(raw || '').trim().toLowerCase()
  if (s === 'critical' || s === 'extreme') {
    return { badge: 'bg-red-500/18 text-red-800 border-red-300/60', dot: 'bg-red-600', label: raw || 'Critical' }
  }
  if (s === 'high' || s === 'severe') {
    return { badge: 'bg-orange-500/18 text-orange-900 border-orange-300/60', dot: 'bg-orange-500', label: raw || 'High' }
  }
  if (s === 'medium' || s === 'warning' || s === 'moderate') {
    return { badge: 'bg-amber-500/18 text-amber-900 border-amber-300/60', dot: 'bg-amber-500', label: raw || 'Medium' }
  }
  return { badge: 'bg-teal-500/16 text-teal-900 border-teal-300/60', dot: 'bg-teal-600', label: raw || 'Info' }
}

export default function AlertsTab({
  alerts: propAlerts,
  onAcknowledge,
  onUpdateAlert,
}) {
  const [rawAlertsData, setRawAlertsData] = useState(propAlerts ?? null)
  const [loading, setLoading] = useState(propAlerts === undefined)
  const [error, setError] = useState(null)
  const [filter, setFilter] = useState('all')
  const [updatingId, setUpdatingId] = useState(null)

  const loadAlerts = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await apiService.getAlerts()
      setRawAlertsData(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (propAlerts !== undefined) {
      setRawAlertsData(propAlerts)
      setLoading(false)
      return
    }
    loadAlerts()
  }, [propAlerts, loadAlerts])

  const alerts = useMemo(() => unwrapAlerts(rawAlertsData), [rawAlertsData])

  const counts = useMemo(() => {
    let active = 0
    let ack = 0
    let high = 0
    for (const a of alerts) {
      const st = String(a?.status || 'Active').toLowerCase()
      const sev = String(a?.severity || a?.level || '').toLowerCase()
      if (st === 'acknowledged' || st === 'resolved') ack++
      else active++
      if (['critical', 'extreme', 'high', 'severe'].includes(sev)) high++
    }
    return { total: alerts.length, active, ack, high }
  }, [alerts])

  const filtered = useMemo(() => {
    return alerts.filter((a) => {
      const st = String(a?.status || 'Active').toLowerCase()
      const sev = String(a?.severity || a?.level || '').toLowerCase()
      if (filter === 'active') return st !== 'acknowledged' && st !== 'resolved'
      if (filter === 'acknowledged') return st === 'acknowledged' || st === 'resolved'
      if (filter === 'critical') return ['critical', 'extreme', 'high', 'severe'].includes(sev)
      return true
    })
  }, [alerts, filter])

  const handleAcknowledge = async (alert) => {
    if (alert?.id === undefined || alert?.id === null) return
    setUpdatingId(alert.id)
    setError(null)
    try {
      if (onAcknowledge) {
        await onAcknowledge(alert.id)
      } else if (onUpdateAlert) {
        await onUpdateAlert(alert.id, 'Acknowledged')
      } else {
        await apiService.updateAlertStatus(alert.id, 'Acknowledged')
      }

      setRawAlertsData((prev) => {
        const updateList = (arr) =>
          arr.map((item) =>
            String(item?.id) === String(alert.id) ? { ...item, status: 'Acknowledged' } : item
          )
        if (Array.isArray(prev)) return updateList(prev)
        if (prev && Array.isArray(prev.alerts)) return { ...prev, alerts: updateList(prev.alerts) }
        return prev
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setUpdatingId(null)
    }
  }

  return (
    <div className="phoenix-ambient rounded-3xl p-4 sm:p-5 space-y-4">
      {/* Header Deck */}
      <div className="glass-surface rounded-2xl p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-orange-700">
            Incident Log &amp; Escalations
          </p>
          <h2 className="text-lg font-semibold text-slate-900 mt-0.5">Alerts</h2>
          <p className="text-xs text-slate-600 mt-0.5">
            Track active hazard notifications synced with <code className="glass-control px-1.5 py-0.5 rounded text-[11px]">/api/alerts</code>
          </p>
        </div>

        <button
          onClick={loadAlerts}
          disabled={loading}
          className="px-3.5 py-1.5 rounded-xl bg-slate-900/90 hover:bg-slate-900 text-white text-xs font-semibold disabled:opacity-50 shadow-sm transition-smooth"
        >
          {loading ? 'Syncing…' : 'Refresh Alerts'}
        </button>
      </div>

      {error && (
        <div className="glass-danger rounded-2xl px-4 py-3 text-xs text-red-900">
          {error}
        </div>
      )}

      {/* 4 Glass Summary Counters */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs tabular-nums">
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Total</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{counts.total}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Active</p>
          <p className="text-2xl font-bold text-orange-700 mt-1">{counts.active}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">High / Critical</p>
          <p className="text-2xl font-bold text-red-700 mt-1">{counts.high}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Acknowledged</p>
          <p className="text-2xl font-bold text-teal-800 mt-1">{counts.ack}</p>
        </div>
      </div>

      {/* Filter Pills */}
      <div className="glass-surface rounded-2xl px-3.5 py-2.5 flex flex-wrap items-center gap-1.5">
        {[
          { id: 'all', label: `All (${counts.total})` },
          { id: 'active', label: `Active (${counts.active})` },
          { id: 'critical', label: `High / Critical (${counts.high})` },
          { id: 'acknowledged', label: `Acknowledged (${counts.ack})` },
        ].map((item) => (
          <button
            key={item.id}
            onClick={() => setFilter(item.id)}
            className={`px-3 py-1 rounded-full text-[11px] font-semibold transition-smooth border ${
              filter === item.id
                ? 'bg-slate-900/90 text-white border-slate-900/80 shadow-sm'
                : 'bg-white/40 text-slate-700 border-white/75 hover:bg-white/70'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* Alerts List */}
      {loading ? (
        <div className="glass-surface rounded-2xl p-10 text-center text-xs text-slate-600">
          Loading alerts…
        </div>
      ) : filtered.length === 0 ? (
        <div className="glass-surface rounded-2xl p-10 text-center space-y-1.5">
          <p className="text-sm font-semibold text-slate-800">No alerts match this view</p>
          <p className="text-xs text-slate-500">
            Entries added to <code className="glass-control px-1.5 py-0.5 rounded text-[11px]">Data/alerts/current_alerts.json</code> will appear here.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((alert, idx) => {
            const sev = severityStyle(alert.severity || alert.level)
            const statusText = String(alert.status || 'Active')
            const isAck = statusText.toLowerCase() === 'acknowledged' || statusText.toLowerCase() === 'resolved'
            const hasId = alert.id !== undefined && alert.id !== null

            return (
              <div
                key={alert.id ?? idx}
                className="glass-surface rounded-2xl p-4 flex flex-wrap items-start justify-between gap-3"
              >
                <div className="flex items-start gap-3 min-w-0 flex-1">
                  <span className={`w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${sev.dot}`} />
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">
                        {alert.title || alert.type || `Alert ${hasId ? `#${alert.id}` : ''}`}
                      </h3>
                      <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold capitalize ${sev.badge}`}>
                        {sev.label}
                      </span>
                      <span className="glass-control px-2 py-0.5 rounded-full text-[10px] font-medium text-slate-700">
                        {statusText}
                      </span>
                    </div>

                    {(alert.message || alert.description) && (
                      <p className="text-xs text-slate-700 leading-relaxed">
                        {alert.message || alert.description}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-3 text-[10.5px] text-slate-500 tabular-nums">
                      {alert.location && <span>Location: {String(alert.location)}</span>}
                      {(alert.timestamp || alert.created_at) && (
                        <span>Time: {String(alert.timestamp || alert.created_at)}</span>
                      )}
                    </div>
                  </div>
                </div>

                {hasId && !isAck && (
                  <button
                    onClick={() => handleAcknowledge(alert)}
                    disabled={updatingId === alert.id}
                    className="px-3.5 py-1.5 rounded-xl bg-teal-700/90 hover:bg-teal-700 text-white text-xs font-semibold disabled:opacity-50 shadow-sm ring-1 ring-white/25 transition-smooth shrink-0"
                  >
                    {updatingId === alert.id ? 'Saving…' : 'Acknowledge'}
                  </button>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
