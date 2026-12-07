import { get } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";
import { speakText } from "../core/tts.js";

const NOTATION_KEY = "lexidia-phonetics-notation";

let notation = "ipa";
let chartData = null;
let lastPronunciation = null;
let drillMode = "pairs";
let drills = [];
let drillIndex = 0;
let attempts = 0;
let score = 0;

function readSavedNotation() {
  try {
    return localStorage.getItem(NOTATION_KEY) === "simple" ? "simple" : "ipa";
  } catch {
    return "ipa";
  }
}

function saveNotation(value) {
  notation = value === "simple" ? "simple" : "ipa";
  try {
    localStorage.setItem(NOTATION_KEY, notation);
  } catch {
    /* localStorage may be unavailable */
  }
  byId("phonetics-notation-ipa").setAttribute("aria-pressed", String(notation === "ipa"));
  byId("phonetics-notation-simple").setAttribute("aria-pressed", String(notation === "simple"));
  if (chartData) renderChart(chartData);
  if (lastPronunciation) renderPronunciation(lastPronunciation);
  renderCurrentDrill();
}

function renderSymbolGrid(gridId, items) {
  const grid = byId(gridId);
  clear(grid);
  items.forEach((item) => {
    const tile = makeElement("button", {
      className: "phonetics-tile",
      attributes: { type: "button", "aria-label": `${item.example_word}: ${item.cue}` },
    });
    const top = makeElement("div", { className: "phonetics-tile__top" });
    top.appendChild(makeElement("span", {
      className: "phonetics-tile__symbol",
      text: notation === "simple" ? item.simple : `/${item.ipa}/`,
    }));
    top.appendChild(makeElement("span", { className: "phonetics-tile__arpabet", text: item.arpabet }));
    tile.appendChild(top);
    tile.appendChild(makeElement("span", { className: "text-small", text: item.example_word }));
    tile.addEventListener("click", () => {
      speakText(item.example_word);
      byId("phonetics-selected-cue").textContent =
        `/${item.ipa}/ (${item.simple}) in "${item.example_word}" — ${item.cue}`;
    });
    grid.appendChild(tile);
  });
}

function renderChart(data) {
  chartData = data;
  renderSymbolGrid("phonetics-vowels-grid", data.vowels || []);
  renderSymbolGrid("phonetics-consonants-grid", data.consonants || []);
}

function renderPronunciation(data) {
  lastPronunciation = data;
  const notFound = byId("phonetics-word-notfound");
  const result = byId("phonetics-word-result");
  if (!data.found) {
    byId("phonetics-word-notfound-text").textContent = data.message || "Not found in cmudict.";
    notFound.hidden = false;
    result.hidden = true;
    return;
  }
  notFound.hidden = true;
  result.hidden = false;
  byId("phonetics-word-title").textContent = data.word;
  byId("phonetics-word-transcription").textContent = notation === "simple" ? data.simplified : data.ipa;
  const steps = byId("phonetics-word-steps");
  clear(steps);
  data.phonemes.forEach((step) => {
    const tile = makeElement("button", {
      className: "phonetics-step-tile",
      attributes: { type: "button", title: `Hear "${step.example_word}"` },
    });
    tile.appendChild(makeElement("span", {
      className: "phonetics-step-tile__sym",
      text: notation === "simple" ? step.simple : step.ipa,
    }));
    tile.appendChild(makeElement("span", { className: "text-small text-muted", text: step.example_word }));
    tile.addEventListener("click", () => speakText(step.example_word));
    steps.appendChild(tile);
  });
}

async function lookupWord(word) {
  const cleaned = word.trim();
  if (!cleaned) return;
  try {
    const data = await get(`/api/phonetics/pronounce/${encodeURIComponent(cleaned)}`);
    renderPronunciation(data);
  } catch (error) {
    byId("phonetics-word-notfound-text").textContent = friendlyError(error);
    byId("phonetics-word-notfound").hidden = false;
    byId("phonetics-word-result").hidden = true;
  }
}

function renderCurrentDrill() {
  const stage = byId("phonetics-drill-stage");
  if (!drills.length) {
    stage.hidden = true;
    return;
  }
  stage.hidden = false;
  const item = drills[drillIndex];
  byId("phonetics-drill-progress").textContent = `${drillIndex + 1} of ${drills.length}`;
  byId("phonetics-drill-feedback").hidden = true;
  const options = byId("phonetics-drill-options");
  clear(options);

  if (drillMode === "pairs") {
    byId("phonetics-drill-group").textContent = item.contrast_group;
    byId("phonetics-drill-prompt").textContent = "Listen closely and pick which word was spoken:";
    byId("phonetics-drill-cue").textContent = item.source === "cmudict_expanded" ? "cmudict neighbor" : "curated pair";
    [
      { word: item.word_a, ipa: item.ipa_a },
      { word: item.word_b, ipa: item.ipa_b },
    ].forEach((choice) => {
      const btn = makeElement("button", {
        className: "button button--secondary phonetics-option-btn",
        attributes: { type: "button" },
      });
      btn.appendChild(makeElement("strong", { text: choice.word }));
      btn.appendChild(makeElement("span", { className: "text-small text-muted", text: choice.ipa }));
      btn.addEventListener("click", () => {
        gradeChoice(choice.word === item.target_word, item.target_word, `${item.word_a} ${item.ipa_a} vs ${item.word_b} ${item.ipa_b}`);
      });
      options.appendChild(btn);
    });
  } else {
    byId("phonetics-drill-group").textContent = item.group;
    byId("phonetics-drill-prompt").textContent = `Which sound matches "${item.example_word}"?`;
    byId("phonetics-drill-cue").textContent = item.cue;
    item.choices.forEach((choice) => {
      const label = notation === "simple" ? choice.simple : `/${choice.ipa}/`;
      const btn = makeElement("button", {
        className: "button button--secondary phonetics-option-btn",
        attributes: { type: "button" },
      });
      btn.appendChild(makeElement("strong", { text: label }));
      btn.appendChild(makeElement("span", { className: "text-small text-muted", text: choice.arpabet }));
      btn.addEventListener("click", () => {
        const expected = notation === "simple" ? item.correct_simple : `/${item.correct_ipa}/`;
        gradeChoice(choice.ipa === item.correct_ipa, expected, `"${item.example_word}" — ${item.cue}`);
      });
      options.appendChild(btn);
    });
  }
}

function gradeChoice(correct, expectedLabel, detail) {
  attempts += 1;
  if (correct) score += 1;
  byId("phonetics-drill-score").textContent = `Score ${score} / ${attempts}`;
  byId("phonetics-drill-options").querySelectorAll("button").forEach((btn) => { btn.disabled = true; });
  byId("phonetics-feedback-title").textContent = correct ? "Correct" : `Target was: ${expectedLabel}`;
  byId("phonetics-feedback-detail").textContent = detail;
  byId("phonetics-drill-feedback").hidden = false;
}

async function loadDrills() {
  if (drillMode === "pairs") {
    const contrast = byId("phonetics-contrast-select").value;
    const expand = byId("phonetics-expand-toggle").checked;
    const params = { limit: 10, expand };
    if (contrast) params.contrast_group = contrast;
    const data = await get("/api/phonetics/drills/minimal-pairs", params);
    const select = byId("phonetics-contrast-select");
    const saved = select.value;
    clear(select);
    select.appendChild(makeElement("option", { text: "All contrast groups", attributes: { value: "" } }));
    (data.contrast_groups || []).forEach((group) => {
      select.appendChild(makeElement("option", { text: group, attributes: { value: group } }));
    });
    if (saved) select.value = saved;
    drills = data.items || [];
  } else {
    const data = await get("/api/phonetics/drills/symbol-match", { limit: 8 });
    drills = data.items || [];
  }
  drillIndex = 0;
  renderCurrentDrill();
}

function switchDrillMode(mode) {
  drillMode = mode;
  byId("phonetics-mode-pairs").setAttribute("aria-pressed", String(mode === "pairs"));
  byId("phonetics-mode-symbols").setAttribute("aria-pressed", String(mode === "symbols"));
  byId("phonetics-pair-filters").hidden = mode !== "pairs";
  loadDrills();
}

async function loadPage() {
  byId("phonetics-loading").hidden = false;
  byId("phonetics-error").hidden = true;
  byId("phonetics-content").hidden = true;
  try {
    const chart = await get("/api/phonetics/chart");
    renderChart(chart);
    await loadDrills();
    await lookupWord("resilient");
    byId("phonetics-content").hidden = false;
  } catch (error) {
    byId("phonetics-error-text").textContent = friendlyError(error);
    byId("phonetics-error").hidden = false;
  } finally {
    byId("phonetics-loading").hidden = true;
  }
}

function initialize() {
  saveNotation(readSavedNotation());
  byId("phonetics-retry").addEventListener("click", loadPage);
  byId("phonetics-notation-ipa").addEventListener("click", () => saveNotation("ipa"));
  byId("phonetics-notation-simple").addEventListener("click", () => saveNotation("simple"));
  byId("phonetics-lookup-form").addEventListener("submit", (event) => {
    event.preventDefault();
    lookupWord(byId("phonetics-word-input").value);
  });
  byId("phonetics-word-speak").addEventListener("click", () => {
    if (lastPronunciation?.word) speakText(lastPronunciation.word);
  });
  byId("phonetics-mode-pairs").addEventListener("click", () => switchDrillMode("pairs"));
  byId("phonetics-mode-symbols").addEventListener("click", () => switchDrillMode("symbols"));
  byId("phonetics-contrast-select").addEventListener("change", loadDrills);
  byId("phonetics-expand-toggle").addEventListener("change", loadDrills);
  byId("phonetics-drill-play").addEventListener("click", () => {
    const item = drills[drillIndex];
    if (!item) return;
    speakText(drillMode === "pairs" ? item.target_word : item.example_word);
  });
  byId("phonetics-drill-next").addEventListener("click", () => {
    if (!drills.length) return;
    drillIndex = (drillIndex + 1) % drills.length;
    renderCurrentDrill();
  });
  loadPage();
}

initialize();
