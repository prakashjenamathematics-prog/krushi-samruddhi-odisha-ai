import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
});

// Lightweight in-memory GET cache + in-flight request deduplication for instant screen switching
const _getCache = new Map();
const _inFlight = new Map();

function _ttlForUrl(url) {
  if (!url) return 0;
  if (
    url.includes("refresh=1") ||
    url.includes("/auth/") ||
    url.includes("/admin/") ||
    url.includes("/sathi/") ||
    url.includes("/reports/export")
  ) {
    return 0;
  }
  if (
    url.startsWith("/districts") ||
    url.startsWith("/blocks/district/") ||
    url.startsWith("/gps/block/") ||
    url.startsWith("/villages/gp/") ||
    url.startsWith("/gis/districts") ||
    url.startsWith("/gis/metadata")
  ) {
    return 10 * 60 * 1000; // 10 minutes for static Odisha hierarchy & district polygons
  }
  if (
    url.startsWith("/dashboard/overview") ||
    url.startsWith("/reports/summary") ||
    url.startsWith("/alerts") ||
    url.startsWith("/weather") ||
    url.startsWith("/models")
  ) {
    return 60 * 1000; // 60 seconds for live dashboards, weather & alerts
  }
  return 0;
}

export function clearApiCache() {
  _getCache.clear();
}

const _rawGet = api.get.bind(api);
api.get = function cachedGet(url, config = {}) {
  const ttl = config.noCache ? 0 : _ttlForUrl(url);
  if (ttl <= 0 || config.responseType === "blob") {
    return _rawGet(url, config);
  }
  const key = config.params ? `${url}::${JSON.stringify(config.params)}` : url;
  const now = Date.now();
  const hit = _getCache.get(key);
  if (hit && now - hit.ts < ttl) {
    return Promise.resolve(hit.resp);
  }
  if (_inFlight.has(key)) {
    return _inFlight.get(key);
  }
  const req = _rawGet(url, config)
    .then((resp) => {
      if (resp && resp.status === 200) {
        if (_getCache.size > 120) _getCache.clear();
        _getCache.set(key, { ts: Date.now(), resp });
      }
      return resp;
    })
    .finally(() => {
      _inFlight.delete(key);
    });
  _inFlight.set(key, req);
  return req;
};

api.interceptors.request.use((config) => {
  const method = (config.method || "get").toLowerCase();
  if (method !== "get") {
    _getCache.clear();
  }
  const token = localStorage.getItem("krushi_token") || sessionStorage.getItem("krushi_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (resp) => resp,
  (err) => {
    if (err.response && err.response.status === 401) {
      const url = err.config?.url || "";
      if (!url.includes("/auth/login") && !url.includes("/auth/change-password")) {
        localStorage.removeItem("krushi_token");
        sessionStorage.removeItem("krushi_token");
      }
    }
    return Promise.reject(err);
  }
);

export default api;
