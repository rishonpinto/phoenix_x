const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");
const API_ORIGIN = API_BASE.replace(/\/api$/, "");

export const API_BASE_URL = API_BASE;

async function request(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = "";
    try {
      const errData = await res.json();
      detail = errData?.detail ? ` - ${errData.detail}` : "";
    } catch {
      // Response body wasn't JSON
    }
    throw new Error(`API error (${res.status}) on ${url}${detail}`);
  }
  return res.json();
}

export const apiService = {
  healthCheck: () => request(`${API_ORIGIN}/health`),

  getGrid: () => request(`${API_BASE}/grid`),
  getWeather: () => request(`${API_BASE}/weather`),
  getLiveWeather: (lat, lon, name = "Haralur, Bengaluru") =>
    request(
      `${API_BASE}/weather/live?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&name=${encodeURIComponent(name)}`
    ),

  getAlerts: () => request(`${API_BASE}/alerts`),
  createAlert: (payload) =>
    request(`${API_BASE}/alerts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getModels: () => request(`${API_BASE}/models`),

  updateAlertStatus: (id, status = "Acknowledged") =>
    request(`${API_BASE}/alerts/${encodeURIComponent(id)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),

  acknowledgeAlert: (id) => apiService.updateAlertStatus(id, "Acknowledged"),

  runDetection: (file, modelName, confThreshold = 0.35) => {
    const formData = new FormData();
    formData.append("file", file);
    if (modelName) {
      formData.append("model", modelName);
    }
    formData.append("conf_threshold", String(confThreshold));
    return request(`${API_BASE}/detection/run`, {
      method: "POST",
      body: formData,
    });
  },

  applyDetectionToGrid: (payload) =>
    request(`${API_BASE}/detection/apply-to-grid`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  restoreOriginalGrid: () =>
    request(`${API_BASE}/grid/restore`, {
      method: "POST",
    }),

  detectGrid: (payload = {}) =>
    request(`${API_BASE}/grid/detect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runSpreadPrediction: (payload) =>
    request(`${API_BASE}/predictions/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runSpreadTimeline: (payload) =>
    request(`${API_BASE}/predictions/timeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  runBenchmark: (payload) =>
    request(`${API_BASE}/benchmark/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getBenchmarkMap: (dataDir, scenarioId = "CAL01", cutoffStep = 18, threshold = 0.2) =>
    request(
      `${API_BASE}/benchmark/map?data_dir=${encodeURIComponent(dataDir)}&scenario_id=${encodeURIComponent(scenarioId)}&cutoff_step=${encodeURIComponent(cutoffStep)}&threshold=${encodeURIComponent(threshold)}`
    ),
};

export const api = apiService;
export default apiService;
