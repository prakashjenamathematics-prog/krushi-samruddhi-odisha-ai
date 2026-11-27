import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

api.interceptors.request.use((config) => {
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
