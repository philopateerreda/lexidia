import { get, post } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, renderMarked } from "../core/dom.js";
import { openWordModal } from "../components/wordModal.js";

let activeId = null;
let sending = false;

function sessionStates(visible) {
  ["loading", "empty", "error"].forEach((name) => {
    byId(`chat-sessions-${name}`).hidden = name !== visible;
  });
}

function threadStates(visible) {
  byId("chat-loading").hidden = visible !== "loading";
  byId("chat-error").hidden = visible !== "error";
  byId("chat-empty").hidden = visible !== "empty";
  byId("chat-thread").hidden = visible !== "none";
}

function updateMessageCount(count) {
  byId("chat-message-badge").textContent = `${count} message${count === 1 ? "" : "s"}`;
}

function scrollThreadToBottom() {
  const scroller = byId("chat-scroll");
  scroller.scrollTop = scroller.scrollHeight;
}

function sessionButton(item) {
  const button = makeElement("button", {
    className: `chat-session${item.id === activeId ? " chat-session--active" : ""}`,
    attributes: { type: "button", "aria-label": `Open ${item.title}` },
  });
  if (item.id === activeId) button.setAttribute("aria-current", "page");
  button.appendChild(makeElement("span", { className: "chat-session__title", text: item.title }));
  button.appendChild(makeElement("span", {
    className: "chat-session__count",
    text: `${item.message_count} messages`,
  }));
  button.addEventListener("click", () => loadSession(item.id));
  return button;
}

async function loadSessions(selectFirst = false) {
  sessionStates("loading");
  clear(byId("chat-session-list"));
  try {
    const payload = await get("/api/chat/sessions");
    const list = byId("chat-session-list");
    payload.items.forEach((item) => list.appendChild(sessionButton(item)));
    sessionStates(payload.items.length ? "none" : "empty");
    if (selectFirst && payload.items.length) await loadSession(payload.items[0].id);
  } catch (error) {
    byId("chat-sessions-error-text").textContent = friendlyError(error);
    sessionStates("error");
  }
}

function usedTargetChips(message) {
  const used = message.meta?.used_targets;
  if (!Array.isArray(used) || !used.length) return null;
  const row = makeElement("div", { className: "chat-used-targets", attributes: { "aria-label": "Used learning words" } });
  used.forEach((lemma) => {
    const chip = makeElement("button", {
      className: "chip chip--success chip--button",
      text: `used: ${lemma}`,
      attributes: { type: "button" },
    });
    chip.addEventListener("click", () => openWordModal(lemma, message.content, { source: "chat", sourceRefId: message.id }));
    row.appendChild(chip);
  });
  return row;
}

function messageElement(message) {
  const item = makeElement("li", { className: `chat-message chat-message--${message.role}` });
  const bubble = makeElement("article", {
    className: `chat-bubble chat-bubble--${message.role}`,
    attributes: {
      "data-capture-source": "chat",
      "data-source-ref-id": message.id,
    },
  });
  const role = message.role === "user" ? "You" : "Lexidia";
  bubble.appendChild(makeElement("div", { className: "chat-bubble__meta", text: role }));
  const content = makeElement("div", {
    className: "chat-message__content",
    attributes: { "data-capture-context": "" },
  });
  renderMarked(content, message.content);
  bubble.appendChild(content);
  item.appendChild(bubble);
  const targets = usedTargetChips(message);
  if (targets) item.appendChild(targets);
  return item;
}

function renderThread(payload) {
  const thread = byId("chat-thread");
  clear(thread);
  payload.messages.forEach((message) => thread.appendChild(messageElement(message)));
  byId("chat-title").textContent = payload.title;
  updateMessageCount(payload.messages.length);
  threadStates(payload.messages.length ? "none" : "empty");
  scrollThreadToBottom();
}

async function loadSession(sessionId) {
  activeId = sessionId;
  threadStates("loading");
  clear(byId("chat-thread"));
  try {
    const payload = await get(`/api/chat/sessions/${sessionId}`);
    if (activeId === sessionId) renderThread(payload);
    await loadSessions(false);
  } catch (error) {
    byId("chat-error-text").textContent = friendlyError(error);
    threadStates("error");
  }
}

function startNewChat() {
  activeId = null;
  clear(byId("chat-thread"));
  byId("chat-title").textContent = "New conversation";
  updateMessageCount(0);
  byId("chat-send-error").hidden = true;
  threadStates("empty");
  loadSessions(false);
  byId("chat-input").focus();
}

function setSending(value) {
  sending = value;
  byId("chat-send").disabled = value;
  byId("chat-input").disabled = value;
  byId("chat-new").disabled = value;
  byId("chat-typing").hidden = !value;
  if (value) {
    byId("chat-send-error").hidden = true;
    scrollThreadToBottom();
  }
}

async function ensureSession() {
  if (activeId !== null) return activeId;
  const created = await post("/api/chat/sessions", { mode: "free" });
  activeId = created.id;
  byId("chat-title").textContent = created.title;
  return activeId;
}

async function sendMessage() {
  const input = byId("chat-input");
  const content = input.value.trim();
  if (sending || !content) {
    if (!content) input.focus();
    return;
  }
  setSending(true);
  try {
    const sessionId = await ensureSession();
    const payload = await post(`/api/chat/sessions/${sessionId}/messages`, { content });
    const thread = byId("chat-thread");
    thread.appendChild(messageElement(payload.user_message));
    thread.appendChild(messageElement(payload.assistant_message));
    threadStates("none");
    updateMessageCount(payload.session.message_count);
    scrollThreadToBottom();
    byId("chat-title").textContent = payload.session.title;
    input.value = "";
    if (payload.user_message.meta?.used_targets?.length) {
      document.dispatchEvent(new CustomEvent("lexidia:review-changed"));
    }
    await loadSessions(false);
  } catch (error) {
    byId("chat-send-error-text").textContent = `${friendlyError(error)} Your text is still here.`;
    byId("chat-send-error").hidden = false;
  } finally {
    setSending(false);
    input.focus();
  }
}

function initializeChat() {
  byId("chat-new").addEventListener("click", startNewChat);
  byId("chat-composer").addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage();
  });
  byId("chat-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendMessage();
    }
  });
  byId("chat-send-retry").addEventListener("click", sendMessage);
  byId("chat-sessions-retry").addEventListener("click", () => loadSessions(false));
  byId("chat-retry").addEventListener("click", () => {
    if (activeId !== null) loadSession(activeId);
  });
  document.querySelectorAll("[data-starter]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = byId("chat-input");
      input.value = button.dataset.starter;
      input.focus();
    });
  });
  loadSessions(true);
}

initializeChat();
