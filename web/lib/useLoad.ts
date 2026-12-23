"use client";

import { useCallback, useEffect, useState } from "react";

/** Load something when the page opens. `load` must be a stable function. */
export function useLoad<T>(load: () => Promise<T>, isEnabled = true) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const reload = useCallback(() => {
    setError("");
    return load().then(setData, (problem: Error) => setError(problem.message));
  }, [load]);
  useEffect(() => {
    if (isEnabled) void reload();
  }, [isEnabled, reload]);
  return { data, setData, error, setError, reload };
}
