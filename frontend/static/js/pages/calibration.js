import { get, post } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, showOnly } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";
import { showToast } from "../components/toast.js";

let sessionId = null;
let passageIds = [];
const selectedLemmas = new Set();

function states() {
  return {
    loading: byId("calibration-loading"),
    error: byId("calibration-error"),
    workspace: byId("calibration-workspace"),
    result: byId("calibration-result"),
  };
}

function updateSelectedCount() {
  const count = selectedLemmas.size;
  byId("calibration-selected-count").textContent = `${count} unknown word${count === 1 ? "" : "s"} selected`;
}

function renderPassage(passage) {
  const card = makeElement("article", { className: "card cal-passage" });
  const head = makeElement("div", { className: "cal-passage__head" });
  head.appendChild(makeElement("h2", { className: "cal-passage__title", text: passage.title }));
  head.appendChild(makeElement("span", { className: "chip chip--accent", text: passage.level_band }));
  card.appendChild(head);

  const paragraph = makeElement("p", { className: "cal-passage__text" });
  passage.tokens.forEach((token) => {
    if (token.is_selectable && token.lemma) {
      const btn = makeElement("button", {
        className: "cal-word",
        text: token.text,
        attributes: {
          type: "button",
          "data-lemma": token.lemma,
          "aria-pressed": String(selectedLemmas.has(token.lemma)),
        },
      });
      if (selectedLemmas.has(token.lemma)) btn.classList.add("cal-word--selected");
      btn.addEventListener("click", () => toggleLemma(token.lemma));
      paragraph.appendChild(btn);
    } else {
      paragraph.appendChild(document.createTextNode(token.text));
    }
    if (token.whitespace) {
      paragraph.appendChild(document.createTextNode(token.whitespace));
    }
  });
  card.appendChild(paragraph);
  return card;
}

function toggleLemma(lemma) {
  if (selectedLemmas.has(lemma)) selectedLemmas.delete(lemma);
  else selectedLemmas.add(lemma);
  document.querySelectorAll("[data-lemma]").forEach((button) => {
    if (button.dataset.lemma !== lemma) return;
    const active = selectedLemmas.has(lemma);
    button.classList.toggle("cal-word--selected", active);
    button.setAttribute("aria-pressed", String(active));
  });
  updateSelectedCount();
}

function clearSelections() {
  selectedLemmas.clear();
  document.querySelectorAll(".cal-word--selected").forEach((button) => {
    button.classList.remove("cal-word--selected");
    button.setAttribute("aria-pressed", "false");
  });
  updateSelectedCount();
}

async function loadStatus() {
  try {
    const status = await get("/api/calibration/status");
    const badge = byId("calibration-current-badge");
    const card = byId("calibration-status-card");
    if (status.label) {
      badge.textContent = status.label;
      byId("calibration-status-title").textContent = `Current level: ${status.label}`;
      byId("calibration-status-note").textContent = status.note;
      card.hidden = false;
    } else {
      badge.textContent = "Not calibrated yet";
      card.hidden = true;
    }
  } catch (error) {
    byId("calibration-current-badge").textContent = "Status unavailable";
  }
}

async function startCalibration() {
  showOnly(states(), "loading");
  selectedLemmas.clear();
  updateSelectedCount();
  try {
    const payload = await post("/api/calibration/sessions", {});
    sessionId = payload.session_id;
    passageIds = payload.passages.map((p) => p.id);
    const list = byId("calibration-passages");
    clear(list);
    payload.passages.forEach((passage) => list.appendChild(renderPassage(passage)));
    showOnly(states(), "workspace");
  } catch (error) {
    byId("calibration-error-text").textContent = friendlyError(error);
    showOnly(states(), "error");
  }
}

function renderResult(result) {
  byId("calibration-result-badge").textContent = result.label;
  byId("calibration-result-note").textContent = result.note;

  const metrics = byId("calibration-metrics");
  clear(metrics);
  [
    ["Approximate level", result.label],
    ["Added to learning", String(result.learning_added)],
    ["Known recorded", String(result.known_recorded)],
    ["Words evaluated", String(result.total_evaluated)],
  ].forEach(([label, value]) => {
    const box = makeElement("div", { className: "cal-metric" });
    box.appendChild(makeElement("span", { className: "text-small text-muted", text: label }));
    box.appendChild(makeElement("span", { className: "cal-metric__value", text: value }));
    metrics.appendChild(box);
  });

  const bands = byId("calibration-bands");
  clear(bands);
  result.band_breakdown.forEach((band) => {
    if (!band.total) return;
    const row = makeElement("div", { className: "cal-band" });
    row.appendChild(makeElement("span", { className: "cal-band__label", text: band.level }));
    row.appendChild(makeElement("progress", {
      className: "progress-bar",
      attributes: { value: band.known, max: band.total, "aria-label": `${band.level} familiarity` },
    }));
    row.appendChild(makeElement("span", { className: "text-small text-muted", text: `${band.known}/${band.total} known` }));
    bands.appendChild(row);
  });

  const savedWrap = byId("calibration-saved-wrap");
  const savedList = byId("calibration-saved-words");
  clear(savedList);
  savedWrap.hidden = result.unknown_words.length === 0;
  result.unknown_words.forEach((word) => {
    const chip = makeElement("button", {
      className: "chip chip--accent chip--button",
      text: word,
      attributes: { type: "button" },
    });
    chip.addEventListener("click", () => openWordModal(word, "", { source: "calibration" }));
    savedList.appendChild(chip);
  });
  showOnly(states(), "result");
}

async function submitSelections() {
  if (!sessionId) return;
  const button = byId("calibration-submit");
  button.disabled = true;
  button.textContent = "Saving…";
  try {
    const result = await post(`/api/calibration/${sessionId}/submit`, {
      unknown_words: [...selectedLemmas],
      passage_ids: passageIds,
    });
    renderResult(result);
    loadStatus();
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    document.dispatchEvent(new CustomEvent("lexidia:calibration-changed"));
    showToast(`Calibration saved: ${result.label}.`);
  } catch (error) {
    showToast(friendlyError(error), "error");
  } finally {
    button.disabled = false;
    button.textContent = "Finish & estimate CEFR";
  }
}

function initializeCalibration() {
  byId("calibration-clear").addEventListener("click", clearSelections);
  byId("calibration-submit").addEventListener("click", submitSelections);
  byId("calibration-retry").addEventListener("click", startCalibration);
  byId("calibration-restart").addEventListener("click", startCalibration);
  byId("calibration-again").addEventListener("click", startCalibration);
  loadStatus();
  startCalibration();
}

initializeCalibration();
