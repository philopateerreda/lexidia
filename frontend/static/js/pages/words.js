import { get, put, remove } from "../core/api.js";
import { byId, clear, formatDue, friendlyError, makeElement, showOnly } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";
import { showToast } from "../components/toast.js";

let page = 1;
let pages = 0;
let pageSize = 25;

function states() {
  return {
    loading: byId("words-loading"),
    empty: byId("words-empty"),
    error: byId("words-error"),
    content: byId("words-table"),
  };
}

function statusSelect(word) {
  const select = makeElement("select", {
    className: "input__select words__status",
    attributes: { "aria-label": `Status for ${word.lemma}` },
  });
  ["learning", "known", "ignored"].forEach((status) => {
    const option = makeElement("option", { text: status[0].toUpperCase() + status.slice(1), attributes: { value: status } });
    option.selected = word.status === status;
    select.appendChild(option);
  });
  select.addEventListener("change", () => changeStatus(word.id, select.value));
  return select;
}

function actionButton(text, className, handler) {
  const button = makeElement("button", {
    className: `button button--small ${className}`,
    text,
    attributes: { type: "button" },
  });
  button.addEventListener("click", () => handler(button));
  return button;
}

function masteryCell(word) {
  const cell = makeElement("td", { attributes: { "data-label": "Mastery" } });
  const wrap = makeElement("div", { className: "words__mastery" });
  const pct = Math.round((word.mastery_weight || 0) * 100);
  wrap.appendChild(makeElement("span", { className: "text-small", text: `${pct}%` }));
  wrap.appendChild(makeElement("progress", {
    className: "progress-bar progress-bar--sm progress-bar--success",
    attributes: { value: pct, max: 100, "aria-label": `Mastery for ${word.lemma}: ${pct}%` },
  }));
  cell.appendChild(wrap);
  return cell;
}

function targetCell(word) {
  const cell = makeElement("td", { attributes: { "data-label": "Target" } });
  if (word.status !== "learning") {
    cell.appendChild(makeElement("span", { className: "text-small text-muted", text: "—" }));
    return cell;
  }
  const btn = actionButton(
    word.is_target ? "Pinned" : "Pin",
    word.is_target ? "button--pinned" : "button--secondary",
    (control) => {
      control.disabled = true;
      toggleTarget(word.id, !word.is_target, word.lemma);
    },
  );
  btn.setAttribute("aria-pressed", String(Boolean(word.is_target)));
  cell.appendChild(btn);
  return cell;
}

function wordRow(word) {
  const row = makeElement("tr");
  const wordCell = makeElement("td");
  const button = makeElement("button", {
    className: "words__word",
    text: word.lemma,
    attributes: { type: "button" },
  });
  button.addEventListener("click", () => openWordModal(word.lemma, word.context_sentence || ""));
  wordCell.appendChild(button);
  if (word.definition) wordCell.appendChild(makeElement("div", { className: "words__definition", text: word.definition }));
  row.appendChild(wordCell);

  const statusCell = makeElement("td", { attributes: { "data-label": "Status" } });
  statusCell.appendChild(statusSelect(word));
  row.appendChild(statusCell);

  row.appendChild(masteryCell(word));
  row.appendChild(targetCell(word));

  row.appendChild(makeElement("td", {
    className: "text-small text-muted words__due",
    text: word.status === "learning" ? formatDue(word.due) : "—",
    attributes: { "data-label": "Due" },
  }));

  const sourceCell = makeElement("td", { attributes: { "data-label": "Source" } });
  sourceCell.appendChild(makeElement("span", { className: "chip", text: word.source }));
  row.appendChild(sourceCell);

  const actions = makeElement("td", { className: "words__actions" });
  const nextStatus = word.status === "ignored" ? "learning" : "ignored";
  actions.appendChild(actionButton(word.status === "ignored" ? "Restore" : "Ignore", "button--secondary", (control) => {
    control.disabled = true;
    changeStatus(word.id, nextStatus);
  }));
  actions.appendChild(actionButton("Remove", "button--danger-ghost", (control) => {
    control.disabled = true;
    removeWord(word.id);
  }));
  row.appendChild(actions);
  return row;
}

async function refreshTargetBadge() {
  try {
    const targets = await get("/api/words", { is_target: true, page_size: 1 });
    byId("words-target-count").textContent = `${targets.total} target${targets.total === 1 ? "" : "s"} pinned`;
  } catch (error) {
    // Keep last target count if auxiliary summary fails.
  }
}

async function toggleTarget(wordId, nextState, lemma) {
  try {
    await put(`/api/words/${wordId}/target`, { is_target: nextState });
    showToast(nextState ? `${lemma} pinned as active target.` : `${lemma} unpinned.`);
    await loadWords();
  } catch (error) {
    showToast(friendlyError(error), "error");
    await loadWords();
  }
}

async function changeStatus(wordId, status) {
  try {
    await put(`/api/words/${wordId}/status`, { status });
    showToast(`Word moved to ${status}.`);
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    await loadWords();
  } catch (error) {
    showToast(friendlyError(error), "error");
    await loadWords();
  }
}

async function removeWord(wordId) {
  try {
    await remove(`/api/words/${wordId}`);
    showToast("Word and its review history removed.");
    document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    await loadWords();
  } catch (error) {
    showToast(friendlyError(error), "error");
    await loadWords();
  }
}

async function loadWords() {
  showOnly(states(), "loading");
  byId("words-pagination").hidden = true;
  try {
    const targetValue = byId("words-target-filter").value;
    const payload = await get("/api/words", {
      q: byId("words-query").value.trim(),
      status: byId("words-status").value,
      is_target: targetValue === "true" ? "true" : "",
      page,
      page_size: pageSize,
    });
    pages = payload.pages;
    if (payload.total > 0 && payload.items.length === 0 && page > pages) {
      page = Math.max(1, pages);
      await loadWords();
      return;
    }
    clear(byId("words-body"));
    payload.items.forEach((word) => byId("words-body").appendChild(wordRow(word)));
    showOnly(states(), payload.items.length ? "content" : "empty");
    byId("words-pagination").hidden = payload.total === 0;
    byId("words-page-label").textContent = `Page ${payload.page} of ${Math.max(1, payload.pages)} · ${payload.total} words`;
    byId("words-previous").disabled = payload.page <= 1;
    byId("words-next").disabled = payload.page >= payload.pages;
    refreshTargetBadge();
  } catch (error) {
    byId("words-error-text").textContent = friendlyError(error);
    showOnly(states(), "error");
  }
}

function initializeWords() {
  byId("words-filters").addEventListener("submit", (event) => {
    event.preventDefault();
    page = 1;
    loadWords();
  });
  byId("words-query").addEventListener("input", () => {
    page = 1;
    loadWords();
  });
  byId("words-status").addEventListener("change", () => {
    page = 1;
    loadWords();
  });
  byId("words-target-filter").addEventListener("change", () => {
    page = 1;
    loadWords();
  });
  byId("words-retry").addEventListener("click", loadWords);
  byId("words-previous").addEventListener("click", () => { page -= 1; loadWords(); });
  byId("words-next").addEventListener("click", () => { page += 1; loadWords(); });
  document.addEventListener("lexidia:words-changed", loadWords);
  loadWords();
}

initializeWords();
