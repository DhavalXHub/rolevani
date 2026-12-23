import { defineTheme } from "@astryxdesign/core/theme";
import { neutralTheme } from "@astryxdesign/theme-neutral";

export const rolevaniTheme = defineTheme({
  name: "rolevani",
  extends: neutralTheme,
  typography: {
    scale: { base: 15, ratio: 1.18 },
    body: { family: "var(--font-anek)", fallbacks: "system-ui, sans-serif" },
    heading: { family: "var(--font-anek)", fallbacks: "system-ui, sans-serif" },
  },
  radius: { base: 4, multiplier: 0.5 },
  motion: { fast: 120, medium: 160, ratio: 0.75 },
  components: {
    button: { base: { minHeight: "44px" } },
    "text-input": { base: { minHeight: "44px" } },
    selector: { base: { minHeight: "44px", paddingBlock: "0" } },
    "selector-option": { base: { minHeight: "44px" } },
  },
  tokens: {
    "--color-accent": ["#0b6b4f", "#5fd3a8"],
    "--color-on-accent": ["#ffffff", "#06261b"],
    "--color-text-accent": ["#0b6b4f", "#5fd3a8"],
    "--color-icon-accent": ["#0b6b4f", "#5fd3a8"],
    "--color-background-body": ["#f6f8f8", "#101415"],
    "--color-background-surface": ["#ffffff", "#171c1d"],
    "--color-background-card": ["#ffffff", "#171c1d"],
    "--color-background-muted": ["#ebefef", "#20272a"],
    "--color-text-primary": ["#141b1d", "#e9eeee"],
    "--color-text-secondary": ["#4f5b5e", "#a3b0b2"],
    "--color-border": ["#d9e0e0", "#2b3437"],
    "--color-border-emphasized": ["#a9b5b7", "#4b585c"],
    "--color-border-control": ["#7d8b8e", "#75858a"],
  },
});
