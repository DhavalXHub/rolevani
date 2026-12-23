"use client";

import { Button } from "@astryxdesign/core/Button";
import { Check, Copy as CopyIcon } from "lucide-react";
import { useState } from "react";

export function Copy({ text, what }: { text: string; what: string }) {
  const [state, setState] = useState<"ready" | "copied" | "failed">("ready");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
      setTimeout(() => setState("ready"), 2000);
    } catch {
      setState("failed");
    }
  }
  const icon = state === "copied" ? <Check size={16} /> : <CopyIcon size={16} />;
  const label = { ready: `Copy ${what}`, copied: "Copied", failed: "Select the text and copy it" }[state];
  return <Button label={label} icon={icon} onClick={copy} />;
}
