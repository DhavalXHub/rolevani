"use client";

import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getMe, type Me } from "./account";

type Value = { me: Me | null; refresh: () => void };
const MeContext = createContext<Value>({ me: null, refresh: () => undefined });

export function MeProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const refresh = useCallback(() => {
    // If the account cannot be read, the public pages still work as they do for a guest.
    getMe().then(setMe, () => setMe({ signed_in: false }));
  }, []);
  useEffect(refresh, [refresh]);
  const value = useMemo(() => ({ me, refresh }), [me, refresh]);
  return <MeContext.Provider value={value}>{children}</MeContext.Provider>;
}

/** `me` is null until the answer arrives. */
export const useMe = () => useContext(MeContext);
