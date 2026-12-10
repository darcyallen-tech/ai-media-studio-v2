import { useEffect, useState } from "react";

/** True when Settings has a Fal key. Enhance and generation both use it. */
export function useFalKey(): boolean {
  const [hasFal, setHasFal] = useState(false);
  useEffect(() => {
    const ac = new AbortController();
    const load = () => {
      fetch("/health", { signal: ac.signal })
        .then((res) => (res.ok ? res.json() : null))
        .then((body: { keys?: { fal?: boolean } } | null) => {
          if (body) setHasFal(Boolean(body.keys?.fal));
        })
        .catch(() => undefined);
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
