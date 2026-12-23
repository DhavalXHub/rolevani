import { test as base } from "@playwright/test";

export { expect, type Page } from "@playwright/test";

const part = () => Math.floor(Math.random() * 255);

/** Every test is a visitor from its own address, so tests do not use up each other's request limits. */
export const test = base.extend({
  extraHTTPHeaders: async ({ baseURL: _ }, use) => {
    await use({ "x-vercel-forwarded-for": `10.${part()}.${part()}.${part()}` });
  },
});
