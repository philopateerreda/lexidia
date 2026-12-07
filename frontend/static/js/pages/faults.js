import { openWordModal } from "../components/wordModal.js";
import { get, post } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";

let drills = [];
let drillIndex = 0;
let attempts = 0;
let score = 0;

function updateScoreChip() {
  byId("faults-drill-score").textContent = `Score ${score} / ${attempts}`;
}

function renderCategories(summary) {
  const list = byId("faults-categories-list");
  clear(list);
  const categories = summary.categories || [];
  byId("faults-categories-empty").hidden = categories.length > 0;
  if (!categories.length) return;
  const maxOccurrences = Math.max(...categories.map((item) => item.occurrences), 1);

  const select = byId("faults-drill-category");
  const currentValue = select.value;
  clear(select);
  select.appendChild(makeElement("option", { text: "All categories", attributes: { value: "" } }));

  categories.forEach((item) => {
    select.appendChild(
      makeElement("option", {
        text: `${item.label} (${item.occurrences})`,
        attributes: { value: item.category },
      }),
    );

    const row = makeElement("article", { className: "faults-bar-row" });
    const top = makeElement("div", { className: "faults-bar-row__top" });
    top.appendChild(makeElement("span", { className: "faults-bar-row__title", text: item.label }));
    top.appendChild(makeElement("span", {
      className: `chip${item.milestone_achieved ? " chip--success" : ""}`,
      text: item.milestone_achieved ? "Mastered" : `${item.occurrences}x`,
    }));
    row.appendChild(top);
    row.appendChild(makeElement("progress", {
      className: `progress-bar ${item.milestone_achieved ? "progress-bar--success" : ""}`,
      attributes: { value: String(item.occurrences), max: String(maxOccurrences) },
    }));
    const meta = makeElement("div", { className: "faults-bar-row__meta text-small text-muted" });
    meta.appendChild(makeElement("span", { text: `Clean streak: ${item.clean_streak} / ${item.streak_target}` }));
    if (item.last_error_at) {
      meta.appendChild(makeElement("span", { text: `Last: ${new Date(item.last_error_at).toLocaleDateString()}` }));
    }
    row.appendChild(meta);
    list.appendChild(row);
  });
  if (currentValue) select.value = currentValue;
}

function renderMilestones(summary) {
  const list = byId("faults-milestones-list");
  clear(list);
  const items = summary.milestones || [];
  byId("faults-milestones-empty").hidden = items.length > 0;
  items.forEach((item) => {
    const card = makeElement("article", { className: "faults-milestone" });
    card.appendChild(makeElement("span", { className: "faults-milestone__title", text: item.title }));
    card.appendChild(makeElement("p", { className: "text-small", text: item.description }));
    card.appendChild(makeElement("span", {
      className: "text-small text-muted",
      text: `Achieved ${new Date(item.achieved_at).toLocaleDateString()}`,
    }));
    list.appendChild(card);
  });
}

function renderRecentErrors(summary) {
  const body = byId("faults-recent-body");
  clear(body);
  const items = summary.recent_errors || [];
  byId("faults-recent-empty").hidden = items.length > 0;
  byId("faults-recent-wrap").hidden = items.length === 0;
  items.forEach((item) => {
    const tr = document.createElement("tr");
    tr.appendChild(makeElement("td", { text: item.category_label }));
    tr.appendChild(makeElement("td", { className: "faults-span-wrong", text: item.original_span }));
    tr.appendChild(makeElement("td", { className: "faults-span-right", text: item.correction }));
    tr.appendChild(makeElement("td", { text: item.explanation }));
    const wordCell = document.createElement("td");
    if (item.related_lemma) {
      const btn = makeElement("button", {
        className: "button button--ghost button--small",
        text: item.related_lemma,
        attributes: { type: "button" },
      });
      btn.addEventListener("click", () => openWordModal(item.related_lemma, item.source_sentence || ""));
      wordCell.appendChild(btn);
    } else {
      wordCell.textContent = "—";
    }
    tr.appendChild(wordCell);
    body.appendChild(tr);
  });
}

function showFeedback(result) {
  const panel = byId("faults-drill-feedback");
  const status = byId("faults-feedback-status");
  panel.classList.toggle("faults-feedback--ok", result.correct);
  panel.classList.toggle("faults-feedback--bad", !result.correct);
  status.className = result.correct ? "faults-feedback__status--ok" : "faults-feedback__status--bad";
  status.textContent = result.correct ? "Correct" : `Expected: ${result.expected_correction}`;
  byId("faults-feedback-body").textContent = result.feedback;
  byId("faults-feedback-explanation").textContent = result.explanation;
  panel.hidden = false;
}

function renderCurrentDrill() {
  const stage = byId("faults-drill-stage");
  const empty = byId("faults-drill-empty");
  if (!drills.length) {
    stage.hidden = true;
    empty.hidden = false;
    return;
  }
  empty.hidden = true;
  stage.hidden = false;
  const item = drills[drillIndex];
  byId("faults-drill-mode-chip").textContent = item.mode === "fix_sentence" ? "Fix sentence" : "Choose correct";
  byId("faults-drill-cat-chip").textContent = item.category_label;
  byId("faults-drill-progress").textContent = `${drillIndex + 1} of ${drills.length}`;
  byId("faults-drill-prompt").textContent = item.prompt;
  const contextEl = byId("faults-drill-context");
  contextEl.textContent = item.context_sentence || "";
  contextEl.hidden = !item.context_sentence;
  byId("faults-drill-feedback").hidden = true;

  const fixForm = byId("faults-drill-fix-form");
  const choicesEl = byId("faults-drill-choices");
  clear(choicesEl);

  if (item.mode === "fix_sentence") {
    fixForm.hidden = false;
    choicesEl.hidden = true;
    const input = byId("faults-drill-input");
    input.value = "";
    input.disabled = false;
    byId("faults-drill-submit").disabled = false;
  } else {
    fixForm.hidden = true;
    choicesEl.hidden = false;
    item.choices.forEach((choice) => {
      const btn = makeElement("button", {
        className: "button button--secondary faults-choice-btn",
        text: choice,
        attributes: { type: "button" },
      });
      btn.addEventListener("click", () => submitDrillAnswer(item, choice));
      choicesEl.appendChild(btn);
    });
  }
}

async function submitDrillAnswer(item, answer) {
  if (!answer.trim()) return;
  byId("faults-drill-submit").disabled = true;
  byId("faults-drill-choices").querySelectorAll("button").forEach((btn) => { btn.disabled = true; });
  try {
    const result = await post(`/api/faults/drills/${item.error_id}/answer`, {
      mode: item.mode,
      answer,
    });
    attempts += 1;
    if (result.correct) score += 1;
    updateScoreChip();
    showFeedback(result);
  } catch (error) {
    byId("faults-drill-submit").disabled = false;
    byId("faults-drill-choices").querySelectorAll("button").forEach((btn) => { btn.disabled = false; });
    byId("faults-error-text").textContent = friendlyError(error);
  }
}

async function loadDrills() {
  const category = byId("faults-drill-category").value;
  byId("faults-drill-loading").hidden = false;
  byId("faults-drill-stage").hidden = true;
  byId("faults-drill-empty").hidden = true;
  try {
    const params = category ? { category } : {};
    const payload = await get("/api/faults/drills", params);
    drills = payload.items || [];
    drillIndex = 0;
    renderCurrentDrill();
  } finally {
    byId("faults-drill-loading").hidden = true;
  }
}

async function loadPage() {
  byId("faults-loading").hidden = false;
  byId("faults-error").hidden = true;
  byId("faults-content").hidden = true;
  try {
    const summary = await get("/api/faults/summary");
    const errCount = summary.total_errors || 0;
    const msCount = summary.total_milestones || 0;
    byId("faults-total-chip").textContent = `${errCount} ${errCount === 1 ? "error" : "errors"} logged`;
    byId("faults-milestones-chip").textContent = `${msCount} ${msCount === 1 ? "milestone" : "milestones"} unlocked`;
    byId("faults-streak-hint").textContent = `${summary.streak_target} clean messages unlocks a milestone`;
    renderCategories(summary);
    renderMilestones(summary);
    renderRecentErrors(summary);
    byId("faults-content").hidden = false;
    await loadDrills();
  } catch (error) {
    byId("faults-error-text").textContent = friendlyError(error);
    byId("faults-error").hidden = false;
  } finally {
    byId("faults-loading").hidden = true;
  }
}

function initialize() {
  updateScoreChip();
  byId("faults-retry").addEventListener("click", loadPage);
  byId("faults-drill-category").addEventListener("change", loadDrills);
  byId("faults-drill-fix-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const current = drills[drillIndex];
    if (current) submitDrillAnswer(current, byId("faults-drill-input").value);
  });
  byId("faults-drill-next").addEventListener("click", () => {
    if (!drills.length) return;
    drillIndex = (drillIndex + 1) % drills.length;
    renderCurrentDrill();
  });
  loadPage();
}

initialize();
