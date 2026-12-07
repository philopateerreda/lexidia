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

function cefrChipClass(level) {
  if (!level) return "chip--accent";
  if (level.startsWith("A")) return "chip--cefr-a";
  if (level.startsWith("B")) return "chip--cefr-b";
  return "chip--cefr-c";
}

function chevronSvg() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "dictionary-result__chevron");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "m9 6 6 6-6 6");
  svg.appendChild(path);
  return svg;
}

function resultButton(entry) {
  const button = makeElement("button", { className: "dictionary-result", attributes: { type: "button" } });
  const main = makeElement("div", { className: "dictionary-result__main" });
  const heading = makeElement("div", { className: "dictionary-result__heading" });
  heading.appendChild(makeElement("span", { className: "dictionary-result__word", text: entry.headword }));
  if (entry.pos) heading.appendChild(makeElement("span", { className: "chip", text: entry.pos }));
  if (entry.cefr_level) {
    const label = `${entry.cefr_is_approximate ? "Approx. " : ""}${entry.cefr_level}`;
    heading.appendChild(makeElement("span", { className: `chip ${cefrChipClass(entry.cefr_level)}`, text: label }));
  }
  if (entry.ipa) heading.appendChild(makeElement("span", { className: "ipa text-small text-muted", text: entry.ipa }));
  main.appendChild(heading);
  main.appendChild(makeElement("span", { className: "dictionary-result__definition", text: entry.definition }));
  button.appendChild(main);
  button.appendChild(chevronSvg());
  button.addEventListener("click", () => openWordModal(entry.headword, entry.example_sentence || ""));
  return button;
}

async function search() {
  const query = byId("dictionary-query").value.trim();
  const countLabel = byId("dictionary-count");
  const sequence = ++searchSequence;
  if (!query) {
    clear(byId("dictionary-results"));
    countLabel.hidden = true;
    showOnly(states(), "initial");
    return;
  }
  countLabel.hidden = true;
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
    if (payload.results.length) {
      countLabel.textContent = `${payload.results.length} matching definition${payload.results.length === 1 ? "" : "s"}`;
      countLabel.hidden = false;
    }
    showOnly(states(), payload.results.length ? "results" : "empty");
  } catch (error) {
    if (sequence !== searchSequence) return;
    clear(byId("dictionary-results"));
    byId("dictionary-error-text").textContent = friendlyError(error);
    showOnly(states(), "error");
  }
}

function initializeDictionary() {
  const input = byId("dictionary-query");
  input.addEventListener("input", () => {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(search, 220);
  });
  byId("dictionary-retry").addEventListener("click", search);
  document.querySelectorAll("[data-sample]").forEach((button) => {
    button.addEventListener("click", () => {
      input.value = button.dataset.sample;
      search();
      input.focus();
    });
  });
}

initializeDictionary();
