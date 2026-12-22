import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 45000, // free hosting can be slow to wake
});

export const setAuthToken = (token) => {
  if (token) api.defaults.headers.common["Authorization"] = `Bearer ${token}`;
  else delete api.defaults.headers.common["Authorization"];
};

let onUnauthorized = null;
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

api.interceptors.response.use(
  (res) => res,
  (error) => {
    const isLogin = error.config?.url?.startsWith("/auth/");
    const status = error.response?.status;
    // HTTPBearer answers 403 "Not authenticated" when the header is missing
    const expired = status === 401 || (status === 403 && error.response?.data?.detail === "Not authenticated");
    if (expired && !isLogin) onUnauthorized?.();
    return Promise.reject(error);
  },
);

/** Always returns a string: FastAPI validation errors arrive as an array. */
export function errorMessage(error, fallback = "Something went wrong") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const { loc = [], msg = "" } = detail[0];
    const field = String(loc[loc.length - 1] ?? "").replace("_", " ");
    return `${field ? field[0].toUpperCase() + field.slice(1) + ": " : ""}${msg.replace("Value error, ", "")}`;
  }
  if (error?.request && !error.response) return "Can't reach the server. Check your connection and try again.";
  return fallback;
}

export default api;
