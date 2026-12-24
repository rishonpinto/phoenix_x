import { useCallback, useEffect, useMemo, useState } from 'react'
import { apiService } from '../services/api'

const PRESET_LOCATIONS = [
  { label: 'Haralur, Bengaluru', name: 'Haralur, Bengaluru', lat: 12.90, lon: 77.66 },
  { label: 'Dehradun, Uttarakhand', name: 'Dehradun, Uttarakhand', lat: 30.3165, lon: 78.0322 },
  { label: 'Shimla, Himachal Pradesh', name: 'Shimla, Himachal Pradesh', lat: 31.1048, lon: 77.1734 },
  { label: 'Bandipur, Karnataka', name: 'Bandipur, Karnataka', lat: 11.666, lon: 76.633 },
]

function extractStations(data) {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.weather_stations)) return data.weather_stations
  if (Array.isArray(data?.stations)) return data.stations
  return []
}

function extractForecast(data) {
  if (Array.isArray(data?.forecast)) return data.forecast
  if (Array.isArray(data?.hourly)) return data.hourly
  return []
}

function fmtNum(value, suffix = '') {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return `${Number(value.toFixed(1))}${suffix}`
  }
  return '—'
}

export default function WeatherTab({ weatherData: propWeather, data: propData }) {
  const externalData = propWeather !== undefined ? propWeather : propData
  const [source, setSource] = useState('live') // 'live' | 'local'
  const [locationName, setLocationName] = useState('Haralur, Bengaluru')
  const [lat, setLat] = useState('12.90')
  const [lon, setLon] = useState('77.66')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searching, setSearching] = useState(false)

  const [weather, setWeather] = useState(externalData ?? null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [showRaw, setShowRaw] = useState(false)

  const loadWeather = useCallback(
    async (targetSource = source, targetLat = lat, targetLon = lon, targetName = locationName) => {
      setLoading(true)
      setError(null)
      try {
        if (targetSource === 'local') {
          const res = await apiService.getWeather()
          setWeather(res)
        } else {
          const res = await apiService.getLiveWeather(targetLat, targetLon, targetName)
          setWeather(res)
        }
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    },
    [source, lat, lon, locationName]
  )

  useEffect(() => {
    loadWeather('live', '12.90', '77.66', 'Haralur, Bengaluru')
  }, [loadWeather])

  const handleSearchPlace = async (e) => {
    e.preventDefault()
    const q = searchQuery.trim()
    if (!q) return
    setSearching(true)
    setError(null)
    try {
      const url = `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=5&language=en&format=json`
      const res = await fetch(url)
      if (!res.ok) throw new Error(`Geocoding failed (${res.status})`)
      const data = await res.json()
      setSearchResults(Array.isArray(data?.results) ? data.results : [])
    } catch (err) {
      setError(err.message)
    } finally {
      setSearching(false)
    }
  }

  const handleSelectPlace = (place) => {
    const label = [place.name, place.admin1, place.country].filter(Boolean).join(', ')
    const nextLat = String(place.latitude)
    const nextLon = String(place.longitude)
    setLocationName(label)
    setLat(nextLat)
    setLon(nextLon)
    setSource('live')
    setSearchResults([])
    loadWeather('live', nextLat, nextLon, label)
  }

  const stations = useMemo(() => extractStations(weather), [weather])
  const forecast = useMemo(() => extractForecast(weather), [weather])

  const metrics = useMemo(() => {
    const temps = stations.map((s) => s?.temperature).filter((v) => typeof v === 'number' && Number.isFinite(v))
    const hums = stations.map((s) => s?.humidity).filter((v) => typeof v === 'number' && Number.isFinite(v))
    const winds = stations
      .map((s) => s?.wind_speed ?? s?.wind_kmh)
      .filter((v) => typeof v === 'number' && Number.isFinite(v))
    const avg = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null)
    return {
      avgTemp: avg(temps),
      avgHumidity: avg(hums),
      avgWind: avg(winds),
      minTemp: temps.length ? Math.min(...temps) : null,
      maxTemp: temps.length ? Math.max(...temps) : null,
    }
  }, [stations])

  return (
    <div className="phoenix-ambient rounded-3xl p-4 sm:p-5 space-y-4">
      <div className="glass-surface rounded-2xl p-4 sm:p-5 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-teal-700">
              Atmospheric Telemetry
            </p>
            <h2 className="text-lg font-semibold text-slate-900 mt-0.5">
              Weather &amp; Terrain Stations
            </h2>
          </div>

          <div className="flex items-center gap-2">
            <div className="glass-control rounded-xl p-0.5 flex text-[11px]">
              <button
                type="button"
                onClick={() => {
                  setSource('live')
                  loadWeather('live', lat, lon, locationName)
                }}
                className={`px-2.5 py-1 rounded-lg font-semibold ${
                  source === 'live' ? 'bg-teal-700 text-white' : 'text-slate-700'
                }`}
              >
                Live Region
              </button>
              <button
                type="button"
                onClick={() => {
                  setSource('local')
                  loadWeather('local', lat, lon, locationName)
                }}
                className={`px-2.5 py-1 rounded-lg font-semibold ${
                  source === 'local' ? 'bg-slate-900 text-white' : 'text-slate-700'
                }`}
              >
                Local JSON
              </button>
            </div>
            <button
              type="button"
              onClick={() => setShowRaw((prev) => !prev)}
              className="glass-control px-3 py-1.5 rounded-xl text-xs font-medium text-slate-700"
            >
              {showRaw ? 'Hide JSON' : 'Raw JSON'}
            </button>
          </div>
        </div>

        {/* Location Picker Row */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-2.5 items-end text-xs">
          <form onSubmit={handleSearchPlace} className="lg:col-span-5 flex gap-1.5">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search city or forest region…"
              className="glass-control flex-1 px-3 py-1.5 rounded-xl text-slate-900"
            />
            <button
              type="submit"
              disabled={searching}
              className="px-3 py-1.5 rounded-xl bg-slate-900/90 text-white font-semibold disabled:opacity-50"
            >
              {searching ? '…' : 'Find'}
            </button>
          </form>

          <label className="lg:col-span-2 space-y-0.5">
            <span className="text-[10px] uppercase text-slate-500 font-semibold">Lat</span>
            <input
              type="number"
              step="0.01"
              value={lat}
              onChange={(e) => setLat(e.target.value)}
              className="glass-control w-full px-2.5 py-1.5 rounded-xl text-slate-900 tabular-nums"
            />
          </label>

          <label className="lg:col-span-2 space-y-0.5">
            <span className="text-[10px] uppercase text-slate-500 font-semibold">Lon</span>
            <input
              type="number"
              step="0.01"
              value={lon}
              onChange={(e) => setLon(e.target.value)}
              className="glass-control w-full px-2.5 py-1.5 rounded-xl text-slate-900 tabular-nums"
            />
          </label>

          <button
            type="button"
            onClick={() => {
              setSource('live')
              loadWeather('live', lat, lon, locationName || `${lat}, ${lon}`)
            }}
            disabled={loading}
            className="lg:col-span-3 py-1.5 px-3 rounded-xl bg-teal-700/90 hover:bg-teal-700 text-white font-semibold disabled:opacity-50"
          >
            {loading ? 'Loading…' : 'Load Location'}
          </button>
        </div>

        {/* Presets */}
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="text-[10px] uppercase tracking-[0.08em] text-slate-500 font-semibold mr-1">
            Presets:
          </span>
          {PRESET_LOCATIONS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setLocationName(p.name)
                setLat(String(p.lat))
                setLon(String(p.lon))
                setSource('live')
                loadWeather('live', String(p.lat), String(p.lon), p.name)
              }}
              className="glass-control px-2.5 py-1 rounded-full text-slate-700 hover:bg-white/85 font-medium"
            >
              {p.label}
            </button>
          ))}
        </div>

        {searchResults.length > 0 && (
          <div className="glass-card rounded-xl p-2 flex flex-wrap gap-1.5 text-[11px]">
            {searchResults.map((place) => (
              <button
                key={`${place.id}-${place.latitude}-${place.longitude}`}
                type="button"
                onClick={() => handleSelectPlace(place)}
                className="glass-control px-2.5 py-1 rounded-lg text-slate-900 hover:bg-white/90 font-medium"
              >
                {[place.name, place.admin1, place.country].filter(Boolean).join(', ')} ({place.latitude.toFixed(2)}, {place.longitude.toFixed(2)})
              </button>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="glass-danger rounded-2xl px-4 py-3 text-xs text-red-900">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs tabular-nums">
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Stations</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{stations.length}</p>
          <p className="text-[11px] text-slate-500 mt-0.5 truncate">{locationName}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Avg Temp</p>
          <p className="text-2xl font-bold text-orange-700 mt-1">{fmtNum(metrics.avgTemp, ' °C')}</p>
          <p className="text-[11px] text-slate-500 mt-0.5">
            {metrics.minTemp !== null && metrics.maxTemp !== null
              ? `${fmtNum(metrics.minTemp, '°')} – ${fmtNum(metrics.maxTemp, '°')}`
              : '—'}
          </p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Avg Humidity</p>
          <p className="text-2xl font-bold text-sky-800 mt-1">{fmtNum(metrics.avgHumidity, '%')}</p>
        </div>
        <div className="glass-card rounded-2xl p-4">
          <p className="text-[10px] uppercase tracking-[0.1em] text-slate-500 font-semibold">Avg Wind</p>
          <p className="text-2xl font-bold text-teal-800 mt-1">{fmtNum(metrics.avgWind, ' km/h')}</p>
        </div>
      </div>

      {stations.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3.5">
          {stations.map((st, idx) => (
            <div key={st.station_id ?? idx} className="glass-card rounded-2xl p-4 space-y-2 tabular-nums">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="glass-control inline-block px-2 py-0.5 rounded-full text-[9.5px] font-semibold text-teal-800">
                    {st.station_id ?? `ST-${idx + 1}`}
                  </span>
                  <h3 className="text-sm font-semibold text-slate-900 mt-1">{st.name || 'Station'}</h3>
                  <p className="text-[10.5px] text-slate-500">
                    {st.latitude !== undefined && st.longitude !== undefined
                      ? `${Number(st.latitude).toFixed(4)}, ${Number(st.longitude).toFixed(4)}`
                      : '—'}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-lg font-bold text-orange-700">{fmtNum(st.temperature, '°')}</p>
                  <p className="text-[10px] text-slate-500">{st.condition || 'Live'}</p>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                <div className="glass-control rounded-xl px-2.5 py-1.5">
                  <span className="text-slate-500">Humidity: </span>
                  <strong className="text-slate-900">{fmtNum(st.humidity, '%')}</strong>
                </div>
                <div className="glass-control rounded-xl px-2.5 py-1.5">
                  <span className="text-slate-500">Wind: </span>
                  <strong className="text-slate-900">
                    {fmtNum(st.wind_speed ?? st.wind_kmh, ' km/h')} ({st.wind_direction || '—'})
                  </strong>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {forecast.length > 0 && (
        <div className="glass-surface rounded-2xl p-4 space-y-2">
          <h3 className="text-xs font-semibold text-slate-900 uppercase tracking-[0.08em]">
            Hourly Forecast
          </h3>
          <div className="glass-card rounded-2xl overflow-x-auto max-h-60 overflow-y-auto">
            <table className="w-full text-left border-collapse text-xs tabular-nums">
              <thead className="bg-white/45 border-b glass-divider text-[10px] uppercase text-slate-600 sticky top-0">
                <tr>
                  <th className="py-2 px-3 font-semibold">Time</th>
                  <th className="py-2 px-3 font-semibold">Temp</th>
                  <th className="py-2 px-3 font-semibold">Humidity</th>
                  <th className="py-2 px-3 font-semibold">Wind</th>
                </tr>
              </thead>
              <tbody className="divide-y glass-divider">
                {forecast.slice(0, 12).map((row, idx) => (
                  <tr key={row.time ?? idx} className="hover:bg-white/40">
                    <td className="py-1.5 px-3 font-medium text-slate-800">{row.time || `+${idx}h`}</td>
                    <td className="py-1.5 px-3 text-orange-800">{fmtNum(row.temperature, ' °C')}</td>
                    <td className="py-1.5 px-3 text-sky-800">{fmtNum(row.humidity, '%')}</td>
                    <td className="py-1.5 px-3 text-slate-700">{fmtNum(row.wind_speed, ' km/h')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {showRaw && weather && (
        <pre className="glass-card rounded-2xl p-3 text-[11px] text-slate-800 overflow-x-auto max-h-64">
          {JSON.stringify(weather, null, 2)}
        </pre>
      )}
    </div>
  )
}
