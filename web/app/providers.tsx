"use client";

import { LinkProvider } from "@astryxdesign/core/Link";
import { Theme } from "@astryxdesign/core/theme";
import Link from "next/link";
import type { ReactNode } from "react";
import { rolevaniTheme } from "@/theme/rolevani.js";

export function Providers({ children }: { children: ReactNode }) {
  return (
    <Theme theme={rolevaniTheme}>
      <LinkProvider component={Link}>{children}</LinkProvider>
    </Theme>
  );
}
