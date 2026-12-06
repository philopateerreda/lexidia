import { get } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, showOnly } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";

let searchSequence = 0;
let debounceTimer;

function states() {
  return {
    loading: byId("dictionary-loading"),
    initial: byId("dictionary-initial"),
    empty: byId("dictionary-empty"),
    error: byId("dictionary-error"),
    results: byId("dictionary-results"),
  };
}

function resultButton(entry) {
  const button = makeElement("button", { className: "dictionary-result", attributes: { type: "button" } });
  const heading = makeElement("div", { className: "dictionary-result__heading" });
  heading.appendChild(makeElement("span", { className: "dictionary-result__word", text: entry.headword }));
  if (entry.pos) heading.appendChild(makeElement("span", { className: "chip", text: entry.pos }));
  if (entry.cefr_level) {
    const label = `${entry.cefr_is_approximate ? "Approx. " : ""}${entry.cefr_level}`;
    heading.appendChild(makeElement("span", { className: "chip chip--accent", text: label }));
  }
  if (entry.ipa) heading.appendChild(makeElement("span", { className: "ipa text-muted", text: entry.ipa }));
  button.appendChild(heading);
  button.appendChild(makeElement("span", { className: "dictionary-result__definition", text: entry.definition }));
  button.addEventListener("click", () => openWordModal(entry.headword, entry.example_sentence || ""));
  return button;
}

async function search() {
  const query = byId("dictionary-query").value.trim();
  const sequence = ++searchSequence;
  if (!query) {
    clear(byId("dictionary-results"));
    showOnly(states(), "initial");
    return;
  }
  showOnly(states(), "loading");
  try {
    const payload = await get("/api/dictionary/search", { q: query });
    if (sequence !== searchSequence) return;
    const results = byId("dictionary-results");
    clear(results);
    payload.results.forEach((entry) => {
      const item = makeElement("li");
      item.appendChild(resultButton(entry));
      results.appendChild(item);
    });
    showOnly(states(), payload.results.length ? "results" : "empty");
  } catch (error) {
    if (sequence !== searchSequence) return;
    clear(byId("dictionary-results"));
    byId("dictionary-error-text").textContent = friendlyError(error);
    showOnly(states(), "error");
  }
}

function initializeDictionary() {
  byId("dictionary-query").addEventListener("input", () => {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(search, 240);
  });
  byId("dictionary-retry").addEventListener("click", search);
}

initializeDictionary();
