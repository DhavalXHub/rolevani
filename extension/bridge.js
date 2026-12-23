// Runs on Rolevani only. Passes a fill request from the page to the extension.
document.documentElement.dataset.rolevaniExtension = "ready";

window.addEventListener("message", async (event) => {
  if (event.source !== window || event.origin !== window.location.origin) return;
  if (event.data?.type !== "rolevani:fill") return;
  const answer = await chrome.runtime
    .sendMessage(event.data)
    .catch(() => ({ problem: "The extension was updated. Reload this page and try again." }));
  if (answer?.problem)
    window.postMessage({ type: "rolevani:problem", problem: answer.problem }, window.location.origin);
});
