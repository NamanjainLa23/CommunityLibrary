/* The signed-in user and the badge counts, shared by every page. */
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import api from "../services/api";
import { saveToken } from "../services/auth";

const AppContext = createContext(null);
export const useApp = () => useContext(AppContext);

export function AppProvider({ children }) {
  const [me, setMe] = useState(null);
  const [counts, setCounts] = useState({ unread: 0, lending: 0, communities: 0 });
  const { pathname } = useLocation();

  const refresh = useCallback(async () => {
    try {
      setCounts((await api.get("/notifications/summary")).data);
    } catch { /* badges are optional */ }
  }, []);

  useEffect(() => {
    api.get("/users/me").then((r) => setMe(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
  api.post("/auth/refresh").then((r) => saveToken(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    const tick = () => document.visibilityState === "visible" && refresh();
    const timer = setInterval(tick, 45000);
    document.addEventListener("visibilitychange", tick);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", tick); };
  }, [refresh, pathname]);

  return <AppContext.Provider value={{ me, counts, refresh }}>{children}</AppContext.Provider>;
}
