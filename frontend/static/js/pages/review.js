import { get, post } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, showOnly } from "../core/dom.js";
import { showToast } from "../components/toast.js";

let queue = [];
let currentIndex = 0;
let sessionTotal = 0;
let completed = 0;
let revealed = false;
let submitting = false;

function states() {
  return {
    loading: byId("review-loading"),
    error: byId("review-error"),
    empty: byId("review-empty"),
    active: byId("review-active"),
  };
}

function renderStats(stats) {
  const container = byId("review-stats");
  clear(container);
  [
    `${stats.learning} learning`,
    `${stats.reviewed_today} reviewed today`,
    `${stats.new_remaining} new remaining`,
  ].forEach((text) => container.appendChild(makeElement("span", { className: "chip", text })));
}

function renderCloze(context, lemma) {
  const container = byId("review-context");
  clear(container);
  if (!context) {
    container.textContent = "No saved context. Recall this card’s meaning, then reveal its definition.";
    return;
  }
  const escaped = lemma.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`(${escaped.replaceAll(" ", "\\s+")})`, "gi");
  context.split(pattern).forEach((part) => {
    if (part.toLowerCase().replace(/\s+/g, " ") === lemma.toLowerCase()) {
      container.appendChild(makeElement("span", {
        className: "review__blank",
        text: "_____",
        attributes: { "aria-label": "Hidden word" },
      }));
    } else if (part) {
      container.appendChild(document.createTextNode(part));
    }
  });
}

function renderCard() {
  const card = queue[currentIndex];
  revealed = false;
  submitting = false;
  byId("review-answer").hidden = true;
  byId("review-ratings").hidden = true;
  byId("review-reveal").hidden = false;
  byId("review-progress-label").textContent = `Card ${completed + 1} of ${sessionTotal}`;
  byId("review-available").textContent = `${queue.length} loaded`;
  byId("review-progress").max = sessionTotal;
  byId("review-progress").value = completed;
  renderCloze(card.context_sentence || card.example_sentence, card.lemma);
  byId("review-word").textContent = card.lemma;
  byId("review-ipa").textContent = card.ipa || "";
  byId("review-definition").textContent = card.definition || "No dictionary definition is attached.";
  byId("review-example").textContent = card.example_sentence ? `Example: ${card.example_sentence}` : "";
  byId("review-pos").textContent = card.pos || "";
  byId("review-pos").hidden = !card.pos;
  byId("review-cefr").textContent = card.cefr_level || "";
  byId("review-cefr").hidden = !card.cefr_level;
  Object.entries(card.intervals).forEach(([name, value]) => {
    document.querySelector(`[data-interval="${name}"]`).textContent = value;
  });
  document.querySelectorAll("[data-rating]").forEach((button) => { button.disabled = false; });
}

function revealAnswer() {
  if (!queue.length || revealed) return;
  revealed = true;
  byId("review-answer").hidden = false;
  byId("review-reveal").hidden = true;
  byId("review-ratings").hidden = false;
}

async function rate(rating) {
  if (!revealed || submitting || !queue[currentIndex]) return;
  submitting = true;
  document.querySelectorAll("[data-rating]").forEach((button) => { button.disabled = true; });
  const card = queue[currentIndex];
  try {
    await post(`/api/review/${card.user_word_id}`, { rating });
    completed += 1;
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    queue.splice(currentIndex, 1);
    if (!queue.length) await loadQueue();
    else {
      currentIndex %= queue.length;
      renderCard();
    }
  } catch (error) {
    submitting = false;
    document.querySelectorAll("[data-rating]").forEach((button) => { button.disabled = false; });
    showToast(friendlyError(error), "error");
  }
}

async function loadQueue() {
  showOnly(states(), "loading");
  try {
    const payload = await get("/api/review/due");
    renderStats(payload.stats);
    queue = payload.items;
    currentIndex = 0;
    completed = 0;
    sessionTotal = queue.length;
    if (!queue.length) {
      byId("review-empty-text").textContent = payload.stats.due > 0 && payload.stats.new_remaining === 0
        ? "Today’s new-card limit is reached. Previously studied cards due now will still appear here."
        : "No learning cards are due right now. Add a useful word or come back later.";
      showOnly(states(), "empty");
      return;
    }
    showOnly(states(), "active");
    renderCard();
  } catch (error) {
    byId("review-error-text").textContent = friendlyError(error);
    showOnly(states(), "error");
  }
}

function initializeReview() {
  byId("review-reveal").addEventListener("click", revealAnswer);
  byId("review-retry").addEventListener("click", loadQueue);
  document.querySelectorAll("[data-rating]").forEach((button) => {
    button.addEventListener("click", () => rate(Number(button.dataset.rating)));
  });
  document.addEventListener("keydown", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (target?.closest("input, textarea, select") || document.querySelector("dialog[open]")) return;
    if (byId("review-active").hidden) return;
    if (event.code === "Space") {
      if (target?.closest("button, a")) return;
      event.preventDefault();
      revealAnswer();
    } else if (revealed && ["1", "2", "3", "4"].includes(event.key)) {
      event.preventDefault();
      rate(Number(event.key));
    }
  });
  loadQueue();
}

initializeReview();
