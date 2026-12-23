import { expect, type Page } from "@playwright/test";

let count = 0;

/** Create a user through the password sign-up that exists only in tests, and stay signed in as them. */
export async function signInAs(page: Page, name: string, email?: string) {
  count += 1;
  const address = email ?? `${name.toLowerCase()}-${Date.now()}-${process.pid}-${count}@example.test`;
  const data = { name, email: address, password: "only-for-browser-tests" };
  const headers = {
    Origin: new URL(page.url() === "about:blank" ? "http://localhost:3123" : page.url()).origin,
  };
  const made = await page.request.post("/api/auth/sign-up/email", { data, headers });
  if (!made.ok()) {
    const back = await page.request.post("/api/auth/sign-in/email", { data, headers });
    expect(back.ok(), await back.text()).toBe(true);
  }
  return address;
}
