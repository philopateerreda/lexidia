const WIDGET_SCRIPT_URL = "https://youglish.com/public/emb/widget.js";
let widgetLoader = null;

export function buildYouglishUrl(lemma) {
  return `https://youglish.com/pronounce/${encodeURIComponent(String(lemma || "").trim())}/english`;
}

function loadWidgetScript() {
  if (window.YG?.Widget) return Promise.resolve(true);
  if (typeof navigator !== "undefined" && navigator.onLine === false) {
    return Promise.resolve(false);
  }
  if (widgetLoader) return widgetLoader;
  widgetLoader = new Promise((resolve) => {
    const existing = document.querySelector(`script[src="${WIDGET_SCRIPT_URL}"]`);
    if (existing) {
      window.setTimeout(() => resolve(Boolean(window.YG?.Widget)), 2000);
      return;
    }
    const script = document.createElement("script");
    script.src = WIDGET_SCRIPT_URL;
    script.async = true;
    const timer = window.setTimeout(() => resolve(false), 3000);
    script.addEventListener("load", () => {
      window.clearTimeout(timer);
      resolve(Boolean(window.YG?.Widget));
    });
    script.addEventListener("error", () => {
      window.clearTimeout(timer);
      resolve(false);
    });
    document.head.appendChild(script);
  });
  return widgetLoader;
}

export async function mountYouglishWatch({ lemma, linkEl, statusEl, frameEl, mountEl }) {
  const container = frameEl || mountEl;
  const word = String(lemma || "").trim();
  linkEl.href = buildYouglishUrl(word);
  if (!word) {
    statusEl.textContent = "Look up a word to watch real spoken clips.";
    container.hidden = true;
    return;
  }
  if (document.body.dataset.youglishEnabled === "false") {
    statusEl.textContent = "Embedded YouGlish widget is disabled by settings. Use the external link to open spoken clips.";
    container.hidden = true;
    return;
  }
  statusEl.textContent = "Loading YouGlish spoken clips…";
  container.hidden = true;
  const ready = await loadWidgetScript();
  if (!ready || !window.YG?.Widget) {
    statusEl.textContent = "YouGlish widget could not load offline or in this view. Open YouGlish in a new tab to hear real speakers.";
    container.hidden = true;
    return;
  }
  try {
    container.hidden = false;
    const width = Math.max(260, Math.min(540, Math.floor((container.clientWidth || 540) - 24)));
    const widget = new window.YG.Widget(mountEl.id, {
      width,
      components: 9,
      events: {
        onFetchDone: (event) => {
          statusEl.textContent = event?.totalResult
            ? `Showing ${event.totalResult} real spoken clips for "${word}".`
            : `No embedded clips returned for "${word}". Try opening YouGlish directly.`;
        },
        onError: () => {
          container.hidden = true;
          statusEl.textContent = "YouGlish embed reported an error. Use the external link above.";
        },
      },
    });
    if (typeof widget["fetch"] === "function") widget["fetch"](word, "english");
  } catch {
    container.hidden = true;
    statusEl.textContent = "YouGlish widget could not initialize here. Use the Open in YouGlish button.";
  }
}
