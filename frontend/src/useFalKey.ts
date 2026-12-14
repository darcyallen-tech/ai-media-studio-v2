import { useEffect, useState } from "react";

/**
 * null until /health answers. true when a Fal key is saved.
 * false only when the API confirms the key is missing.
 * A failed health check stays null so the UI does not claim the key is absent.
 */
export function useFalKey(): boolean | null {
  const [hasFal, setHasFal] = useState<boolean | null>(null);
  useEffect(() => {
    const ac = new AbortController();
    const load = () => {
      fetch("/health", { signal: ac.signal })
        .then((res) => (res.ok ? res.json() : null))
        .then((body: { keys?: { fal?: boolean } } | null) => {
          if (!body || typeof body.keys?.fal !== "boolean") {
            setHasFal(null);
            return;
          }
          setHasFal(body.keys.fal);
        })
        .catch(() => {
          if (!ac.signal.aborted) setHasFal(null);
        });
    };
    load();
    const id = window.setInterval(load, 8000);
    return () => {
      ac.abort();
      window.clearInterval(id);
    };
  }, []);
  return hasFal;
}
