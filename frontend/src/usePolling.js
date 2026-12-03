import { useCallback, useEffect, useRef, useState } from "react";

// Calls fn now and every `ms`. Keeps the last good data when a refresh fails. `key` restarts polling when it changes.
export function usePolling(fn, ms = 3000, key = "") {
  const [state, setState] = useState({ data: null, error: null });
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const refresh = useCallback(async () => {
    try {
      setState({ data: await fnRef.current(), error: null });
    } catch (e) {
      setState((s) => ({ data: s.data, error: e.message }));
    }
  }, []);

  useEffect(() => {
    setState({ data: null, error: null });
    refresh();
    const timer = setInterval(refresh, ms);
    return () => clearInterval(timer);
  }, [refresh, ms, key]);

  return { ...state, refresh };
}
