const SITE = "https://rolevani.vercel.app";
const FORM_HOSTS = /^(job-)?boards(\.eu)?\.greenhouse\.io$|^jobs(\.eu)?\.lever\.co$|^jobs\.ashbyhq\.com$/;
const KEEP_FOR_MS = 10 * 60_000;
// A quick form can ask for its details before they are stored, so it waits for this.
let opening = Promise.resolve();

/** An old Greenhouse address can forward to a new one, so the provider must match, not the exact host. */
const provider = (host) => host.split(".").slice(-2).join(".");

/** Greenhouse listings on an employer's own site carry the id that opens the plain form. */
function formAddress(address) {
  const url = new URL(address);
  if (url.protocol !== "https:" || !FORM_HOSTS.test(url.hostname)) return null;
  const path = url.pathname.replace(/\/$/, "");
  if (url.hostname.endsWith("lever.co") && !path.endsWith("/apply")) url.pathname = `${path}/apply`;
  if (url.hostname === "jobs.ashbyhq.com" && !path.endsWith("/application"))
    url.pathname = `${path}/application`;
  return url;
}

async function open(request) {
  const url = formAddress(request.url);
  if (!url) throw new Error("The form is on a site that Rolevani does not fill.");
  const tab = await chrome.tabs.create({ url: url.href });
  await chrome.storage.session.set({ [`tab-${tab.id}`]: { ...request, host: url.hostname, at: Date.now() } });
}

/** Give the details once, to the tab that was opened for them. */
async function take(sender) {
  await opening;
  const key = `tab-${sender.tab?.id}`;
  const { [key]: request } = await chrome.storage.session.get(key);
  const { protocol, hostname } = new URL(sender.url);
  const isRightPage =
    request &&
    sender.frameId === 0 &&
    protocol === "https:" &&
    FORM_HOSTS.test(hostname) &&
    provider(hostname) === provider(request.host);
  if (!isRightPage) return null;
  await chrome.storage.session.remove(key);
  return Date.now() - request.at < KEEP_FOR_MS ? request : null;
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.id !== chrome.runtime.id) return false;
  if (message.type === "rolevani:fill" && sender.origin === SITE) {
    const opened = open(message);
    opening = opened.catch(() => undefined);
    opened.then(
      () => reply({}),
      (problem) => reply({ problem: problem.message }),
    );
    return true;
  }
  if (message.type === "rolevani:take") {
    take(sender).then(reply);
    return true;
  }
  return false;
});
