import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer, type Server } from "node:https";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { type BrowserContext, chromium, expect, test } from "@playwright/test";

const extension = fileURLToPath(new URL("../../extension", import.meta.url));
const forms = fileURLToPath(new URL("./forms/", import.meta.url));
const REQUEST = JSON.parse(readFileSync(join(forms, "request.json"), "utf8"));
const FORMS = readdirSync(forms).filter((name) => name.endsWith(".html"));

let context: BrowserContext;
let server: Server;
let folder: string;

test.describe.configure({ mode: "serial" });

/** Answer every address from this folder. The browser below cannot reach any real site. */
function startServer() {
  const key = join(folder, "key.pem");
  const certificate = join(folder, "cert.pem");
  execFileSync(
    "openssl",
    [
      "req",
      "-x509",
      "-newkey",
      "rsa:2048",
      "-nodes",
      "-days",
      "1",
      "-subj",
      "/CN=test",
      "-keyout",
      key,
      "-out",
      certificate,
    ],
    { stdio: "ignore", env: { ...process.env, MSYS_NO_PATHCONV: "1" } },
  );
  const options = { key: readFileSync(key), cert: readFileSync(certificate) };
  return createServer(options, (request, response) => {
    const parts = (request.url ?? "/").split(/[/?]/);
    const name = parts.find((part) => FORMS.includes(`${part}.html`));
    if (parts[1] === "moved") {
      response.writeHead(302, { Location: `https://job-boards.greenhouse.io/acme/${name}` });
      response.end();
      return;
    }
    const isSite = request.headers.host === "rolevani.vercel.app";
    response.writeHead(name || isSite ? 200 : 404, { "Content-Type": "text/html; charset=utf-8" });
    response.end(name ? readFileSync(join(forms, `${name}.html`)) : "<title>Rolevani</title>");
  });
}

test.beforeAll(async () => {
  folder = mkdtempSync(join(tmpdir(), "rolevani-extension-"));
  server = startServer();
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address() as AddressInfo;
  context = await chromium.launchPersistentContext(join(folder, "profile"), {
    channel: "chromium",
    args: [
      `--disable-extensions-except=${extension}`,
      `--load-extension=${extension}`,
      `--host-resolver-rules=MAP * 127.0.0.1:${port}`,
      "--ignore-certificate-errors",
    ],
  });
});

test.afterAll(async () => {
  await context?.close();
  server?.close();
  rmSync(folder, { recursive: true, force: true });
});

async function fill(url: string, timeout = 5000) {
  const site = await context.newPage();
  await site.goto("https://rolevani.vercel.app/apply");
  await expect(site.locator("html")).toHaveAttribute("data-rolevani-extension", "ready");
  const [form] = await Promise.all([
    context.waitForEvent("page"),
    site.evaluate((request) => window.postMessage(request, window.location.origin), { ...REQUEST, url }),
  ]);
  await site.close();
  await expect(form.locator("#rolevani-report")).toBeVisible({ timeout });
  return form;
}

const score = {
  forms: 0,
  fields: 0,
  filled_correctly: 0,
  left_blank_correctly: 0,
  wrong: 0,
  blank_but_known: 0,
};
test.afterAll(() => {
  // For the evaluation report: SAVE_FORM_SCORE=1 npx playwright test extension --project=chromium --workers=1
  if (process.env.SAVE_FORM_SCORE)
    writeFileSync(
      fileURLToPath(new URL("../../eval/forms.json", import.meta.url)),
      `${JSON.stringify(score, null, 1)}\n`,
    );
});

for (const file of FORMS) {
  const name = file.replace(".html", "");
  test(`fills ${name} correctly and submits nothing`, async () => {
    const hosts = { gh: "job-boards.greenhouse.io", lv: "jobs.lever.co", ab: "jobs.ashbyhq.com" };
    const host = hosts[name.slice(0, 2) as keyof typeof hosts];
    const form = await fill(`https://${host}/acme/${name}`);
    const fields = await form.locator("[data-expect]").evaluateAll((elements) =>
      elements.map((element) => {
        const field = element as HTMLInputElement;
        const value = field.type === "file" ? (field.files?.[0]?.name ?? "") : field.value;
        return { name: field.name || field.id, expected: field.dataset.expect, value };
      }),
    );
    expect(fields.length).toBeGreaterThan(0);
    for (const { expected, value } of fields) {
      score.fields += 1;
      if (value === expected) score[value ? "filled_correctly" : "left_blank_correctly"] += 1;
      else score[value ? "wrong" : "blank_but_known"] += 1;
    }
    score.forms += 1;
    expect(fields.filter((field) => field.value !== field.expected)).toEqual([]);
    expect(await form.locator("input:checked").count()).toBe(0);
    expect(await form.evaluate(() => document.title)).not.toBe("SUBMITTED");
    await form.close();
  });
}

test("an old Greenhouse address that forwards to the new one is still filled", async () => {
  const name = FORMS.find((file) => file.startsWith("gh"))?.replace(".html", "");
  const form = await fill(`https://boards.greenhouse.io/moved/${name}`);
  expect(new URL(form.url()).hostname).toBe("job-boards.greenhouse.io");
  await expect(form.locator("#rolevani-report")).toContainText("Rolevani filled");
  await form.close();
});

test("a page without a form says so", async () => {
  test.slow();
  const form = await fill("https://jobs.lever.co/acme/closed", 15_000);
  await expect(form.locator("#rolevani-report")).toContainText("could not find the form");
  await form.close();
});

test("a page on another address gets no details", async () => {
  const site = await context.newPage();
  await site.goto("https://rolevani.vercel.app/apply");
  const problem = site.evaluate(
    () =>
      new Promise((resolve) =>
        window.addEventListener("message", ({ data }) => {
          if (data.type === "rolevani:problem") resolve(data.problem);
        }),
      ),
  );
  const before = context.pages().length;
  await site.evaluate((request) => window.postMessage(request, window.location.origin), {
    ...REQUEST,
    url: "https://jobs.lever.co.evil.test/acme/lv-1",
  });
  expect(await problem).toContain("does not fill");
  expect(context.pages().length).toBe(before);
  const plain = await context.newPage();
  await plain.goto(
    `https://jobs.lever.co/acme/${FORMS.find((name) => name.startsWith("lv"))?.replace(".html", "")}/apply`,
  );
  await plain.waitForTimeout(700);
  await expect(plain.locator("#rolevani-report")).toHaveCount(0);
});
