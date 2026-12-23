// Use the public site in clean browser sessions, as Phase 7 asks, and record a voice search.
// From web/:  node ../scripts/check_live.mjs https://rolevani.vercel.app <folder for screenshots>
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const { chromium, devices } = createRequire(`${process.cwd()}/package.json`)("@playwright/test");
const [origin, folder] = process.argv.slice(2);
const clip = fileURLToPath(new URL("../web/e2e/clips/paid-ai-internships-near-ahmedabad.wav", import.meta.url));
mkdirSync(`${folder}/voice`, { recursive: true });

const failed = [];
let passed = 0;
async function check(name, action) {
  let note = "";
  try {
    const result = await action();
    if (result === false) throw new Error("not as expected");
    if (typeof result === "string") note = result;
    passed += 1;
  } catch (problem) {
    failed.push(name);
    note = String(problem.message).split("\n")[0].slice(0, 200);
  }
  console.log(failed.includes(name) ? "FAIL" : "ok  ", name, note && `(${note})`);
}

const browser = await chromium.launch();
const listener = await chromium.launch({
  args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${clip}`],
});

async function open(options = {}, from = browser) {
  const context = await from.newContext({ viewport: { width: 1280, height: 800 }, ...options });
  const page = await context.newPage();
  page.on("pageerror", (error) => failed.push(`page error: ${error.message}`));
  page.on("console", (message) => message.type() === "error" && failed.push(`console: ${message.text().slice(0, 160)}`));
  return page;
}
const rows = (page) => page.locator("[aria-label='Matching openings'] [data-listing]");
const box = (page) => page.getByLabel("What are you looking for?");
async function search(page, text) {
  const answer = page.waitForResponse((reply) => reply.url().includes("/api/py/listings?"));
  await box(page).fill(text);
  await box(page).press("Enter");
  const found = await (await answer).json();
  await page.waitForTimeout(400);
  return found;
}

async function typed() {
  const page = await open();
  const asked = [];
  page.on("request", (request) => asked.push(new URL(request.url()).pathname));
  await page.goto(origin);
  await check("openings show without signing in", async () => (await rows(page).count()) > 0);
  await check("the page asks sources for changes", async () => {
    await page.waitForTimeout(3000);
    return asked.includes("/api/py/listings/check") && "live check requested";
  });
  await check("typed search", async () => {
    const found = await search(page, "marketing internships");
    if (!found.items.every((item) => item.level === "internship")) return false;
    return `${found.totals.confirmed} openings`;
  });
  await check("results are newest first, and missing dates come last", async () => {
    const { items } = await search(page, "software jobs");
    const dates = items.map((item) => (item.posted_at ? Date.parse(item.posted_at) : 0));
    return dates.every((date, index) => index === 0 || date <= dates[index - 1]);
  });
  await check("sorting by pay puts the highest first", async () => {
    const { items } = await search(page, "software jobs highest paid first");
    const pay = items.map((item) => (item.pay_period === "year" ? item.pay_max / 12 : item.pay_max) ?? 0);
    return pay[0] > 0 && pay.every((amount, index) => index === 0 || amount <= pay[index - 1]);
  });
  await check("paid search never shows unstated pay as a match", async () => {
    const { items, totals } = await search(page, "paid internships");
    return items.every((item) => item.pay_status === "paid") && `${totals.confirmed} paid, ${totals.unstated} do not say`;
  });
  await check("a follow-up changes the search", async () => {
    await search(page, "marketing internships");
    const { items } = await search(page, "only remote ones");
    return items.length > 0 && items.every((item) => item.workplace === "remote" && item.level === "internship");
  });
  await check("nearby search around Ahmedabad", async () => {
    const { items, totals } = await search(page, "jobs in ahmedabad");
    return items.every((item) => item.distance <= 50) && `${totals.confirmed} openings`;
  });
  await check("a filter can be removed", async () => {
    await page.getByRole("button", { name: "Clear place" }).click();
    await page.waitForTimeout(1500);
    return !page.url().includes("Ahmedabad");
  });
  await check("no results offers changes with counts", async () => {
    await search(page, "legal internships in kochi paying at least 90000");
    await page.getByText("Nothing matches all of these filters right now.").waitFor();
    return page.locator("main").getByRole("button", { name: /\(\d[\d,]*\)$/ }).first().innerText();
  });
  await page.screenshot({ path: `${folder}/no-results.png` });
  await check("links open the original pages", async () => {
    const { items } = await search(page, "software jobs in bengaluru");
    // Himalayas shows a bot check to scripts, so an employer's own page is opened here.
    const index = items.findIndex((item) => item.source !== "himalayas");
    await rows(page).nth(index).click();
    const link = page.getByRole("complementary").getByRole("link").first();
    const address = await link.getAttribute("href");
    const reply = await page.request.get(address);
    return reply.status() < 400 && `${new URL(address).host} ${reply.status()}`;
  });
  await page.screenshot({ path: `${folder}/details.png` });
  await check("someone who is not signed in reaches no private data", async () => {
    for (const path of ["profile", "resume", "applications", "applications/1", "export"])
      if ((await page.request.get(`${origin}/api/py/${path}`)).status() !== 401) return false;
    return (await page.request.get(`${origin}/api/py/admin`)).status() === 401;
  });
}

async function phone() {
  const page = await open(devices["Pixel 7"]);
  await page.goto(origin);
  await check("phone: search and no sideways scroll", async () => {
    const { items } = await search(page, "remote internships");
    const isWide = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    return items.length > 0 && !isWide;
  });
  await page.screenshot({ path: `${folder}/phone.png` });
}

async function voice() {
  const page = await open({ viewport: { width: 900, height: 620 }, permissions: ["microphone"] }, listener);
  // This browser has no speech service of its own, so the recording goes to the site's own one.
  await page.addInitScript(() => Object.assign(window, { SpeechRecognition: undefined, webkitSpeechRecognition: undefined }));
  await page.goto(origin);
  await page.getByRole("button", { name: "Search by voice" }).waitFor();
  let number = 0;
  let isRecording = true;
  const frames = (async () => {
    while (isRecording) {
      await page.screenshot({ path: `${folder}/voice/${String(number++).padStart(3, "0")}.png` });
      await page.waitForTimeout(120);
    }
  })();
  await check("voice search gives filters and results", async () => {
    await page.waitForTimeout(700);
    await page.getByRole("button", { name: "Search by voice" }).click();
    await page.waitForTimeout(3600);
    await page.getByRole("button", { name: "Stop listening" }).click();
    await page.getByRole("button", { name: "Within 50 km of Ahmedabad" }).waitFor({ timeout: 15000 });
    await page.waitForTimeout(2500);
    return box(page).inputValue();
  });
  isRecording = false;
  await frames;
}

await Promise.all([typed(), phone(), voice()]);
await Promise.all([browser.close(), listener.close()]);
console.log(`${passed} passed, ${failed.length} failed`, failed);
process.exit(failed.length ? 1 : 0);
