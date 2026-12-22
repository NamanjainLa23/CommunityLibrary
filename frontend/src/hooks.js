import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "./services/api";

/** Run an async loader, ignoring responses that arrive out of order. */
export function useLoad(loader, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  const latest = useRef(0);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(loader, deps);

  const reload = useCallback(async () => {
    const run = ++latest.current;
    try {
      const data = await load();
      if (run === latest.current) setState({ data, loading: false, error: "" });
    } catch (e) {
      if (run === latest.current) setState((s) => ({ ...s, loading: false, error: errorMessage(e) }));
    }
  }, [load]);

  useEffect(() => {
    reload();
    return () => { latest.current++; };
  }, [reload]);

  return { ...state, reload };
}
