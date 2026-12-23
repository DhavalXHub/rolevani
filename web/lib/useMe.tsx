"use client";

import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getMe, type Me } from "./account";
import { authClient } from "./authClient";

const RETRY_AFTER_MS = 2000;

type Value = { me: Me | null; refresh: () => void };
const MeContext = createContext<Value>({ me: null, refresh: () => undefined });

export function MeProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const refresh = useCallback(() => {
    // If the account cannot be read twice, the public pages still work as they do for a guest.
    const again = () => new Promise((done) => setTimeout(done, RETRY_AFTER_MS)).then(getMe);
    getMe()
      .catch(again)
      .then(
        (found) => {
          setMe(found);
          // Only this address extends a sign-in, so that someone who comes back each week stays signed in.
          if (found.signed_in) void authClient.getSession();
        },
        () => setMe({ signed_in: false }),
      );
  }, []);
  useEffect(refresh, [refresh]);
  const value = useMemo(() => ({ me, refresh }), [me, refresh]);
  return <MeContext.Provider value={value}>{children}</MeContext.Provider>;
}

/** `me` is null until the answer arrives. */
export const useMe = () => useContext(MeContext);
