import { get, post, put } from "../core/api.js";
import { byId, clear, friendlyError, makeElement, renderMarked } from "../core/dom.js";
import { getTtsSettings, isTtsSupported, saveTtsSettings, speakText } from "../core/tts.js";
import { openWordModal } from "../components/wordModal.js";
import { showToast } from "../components/toast.js";

let activeId = null;
let sending = false;
let suggestionsDismissed = false;
let activeVoice = { voiceURI: "", lang: "en", rate: null };
let characterMap = new Map();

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

function speakerSvg() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  const poly = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
  poly.setAttribute("points", "11 5 6 9 2 9 2 15 6 15 11 19 11 5");
  const wave = document.createElementNS("http://www.w3.org/2000/svg", "path");
  wave.setAttribute("d", "M15.5 8.5a5 5 0 0 1 0 7");
  svg.append(poly, wave);
  return svg;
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
  if (message.role === "assistant" && isTtsSupported()) {
    const head = makeElement("div", { className: "chat-bubble__header" });
    head.appendChild(makeElement("div", { className: "chat-bubble__meta", text: role }));
    const speak = makeElement("button", {
      className: "icon-button chat-speak-btn",
      attributes: { type: "button", "aria-label": "Listen to assistant reply" },
    });
    speak.appendChild(speakerSvg());
    speak.addEventListener("click", () => speakText(message.content, activeVoice));
    head.appendChild(speak);
    bubble.appendChild(head);
  } else {
    bubble.appendChild(makeElement("div", { className: "chat-bubble__meta", text: role }));
  }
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

function suggestionChip(item) {
  const wrap = makeElement("div", { className: "chat-suggestion" });
  const wordBtn = makeElement("button", {
    className: "chat-suggestion__word",
    text: item.lemma,
    attributes: { type: "button", title: item.hint },
  });
  wordBtn.addEventListener("click", () => openWordModal(item.lemma, "", { source: "chat" }));

  const hint = makeElement("span", { className: "chat-suggestion__hint", text: item.hint, attributes: { title: item.hint } });

  const insertBtn = makeElement("button", {
    className: "button button--ghost button--small",
    text: "+",
    attributes: { type: "button", "aria-label": `Insert ${item.lemma} into message` },
  });
  insertBtn.addEventListener("click", () => {
    const input = byId("chat-input");
    const spacer = input.value && !input.value.endsWith(" ") ? " " : "";
    input.value = `${input.value}${spacer}${item.lemma} `;
    input.focus();
  });

  const pinBtn = makeElement("button", {
    className: `button button--small ${item.is_target ? "button--pinned" : "button--ghost"}`,
    text: item.is_target ? "Pinned" : "Pin",
    attributes: { type: "button", "aria-pressed": String(item.is_target) },
  });
  pinBtn.addEventListener("click", async () => {
    pinBtn.disabled = true;
    try {
      const updated = await put(`/api/words/${item.word_id}/target`, { is_target: !item.is_target });
      item.is_target = updated.is_target;
      pinBtn.classList.toggle("button--pinned", updated.is_target);
      pinBtn.classList.toggle("button--ghost", !updated.is_target);
      pinBtn.textContent = updated.is_target ? "Pinned" : "Pin";
      pinBtn.setAttribute("aria-pressed", String(updated.is_target));
    } catch (error) {
      showToast(friendlyError(error), "error");
    } finally {
      pinBtn.disabled = false;
    }
  });

  wrap.append(wordBtn, hint, insertBtn, pinBtn);
  wordBtn.title = item.hint || "";
  return wrap;
}

async function fetchSuggestions(sessionId) {
  const container = byId("chat-suggestions");
  if (!sessionId || suggestionsDismissed) {
    container.hidden = true;
    return;
  }
  try {
    const payload = await get(`/api/chat/sessions/${sessionId}/suggestions`);
    if (activeId !== sessionId || suggestionsDismissed || !payload.items.length) {
      container.hidden = true;
      return;
    }
    const list = byId("chat-suggestions-list");
    clear(list);
    payload.items.forEach((item) => list.appendChild(suggestionChip(item)));
    byId("chat-suggestions-source").textContent = payload.source === "fallback" ? "Deck fallback" : "Suggested";
    container.hidden = false;
  } catch (error) {
    container.hidden = true;
  }
}

async function loadTargetPicker() {
  const list = byId("chat-target-picker-list");
  clear(list);
  try {
    const payload = await get("/api/words", { status: "learning", page_size: 40 });
    if (!payload.items.length) {
      list.appendChild(makeElement("span", { className: "text-small text-muted", text: "No learning words in deck yet." }));
      return;
    }
    payload.items.forEach((word) => {
      const chip = makeElement("button", {
        className: `chip chip--button${word.is_target ? " chip--accent" : ""}`,
        text: word.is_target ? `Pinned: ${word.lemma}` : word.lemma,
        attributes: { type: "button", "aria-pressed": String(word.is_target) },
      });
      chip.addEventListener("click", async () => {
        chip.disabled = true;
        try {
          const updated = await put(`/api/words/${word.id}/target`, { is_target: !word.is_target });
          word.is_target = updated.is_target;
          chip.classList.toggle("chip--accent", updated.is_target);
          chip.textContent = updated.is_target ? `Pinned: ${word.lemma}` : word.lemma;
          chip.setAttribute("aria-pressed", String(updated.is_target));
          if (activeId !== null) fetchSuggestions(activeId);
        } catch (error) {
          showToast(friendlyError(error), "error");
        } finally {
          chip.disabled = false;
        }
      });
      list.appendChild(chip);
    });
  } catch (error) {
    list.appendChild(makeElement("span", { className: "text-small text-muted", text: friendlyError(error) }));
  }
}

function applySessionContext(payload) {
  const select = byId("chat-character-select");
  select.value = payload.character_id ? String(payload.character_id) : "";
  const mediaBadge = byId("chat-media-badge");
  mediaBadge.hidden = !payload.media_title;
  mediaBadge.textContent = payload.media_title ? `Media: ${payload.media_title}` : "";
  const char = payload.character_id ? characterMap.get(payload.character_id) : null;
  activeVoice = char
    ? {
        voiceURI: char.profile.voice_uri || "",
        lang: char.profile.voice_lang || "en",
        rate: char.profile.voice_rate || null,
      }
    : {
        voiceURI: payload.character_voice_uri || "",
        lang: payload.character_voice_lang || "en",
        rate: payload.character_voice_rate || null,
      };
}

function renderThread(payload) {
  const thread = byId("chat-thread");
  clear(thread);
  payload.messages.forEach((message) => thread.appendChild(messageElement(message)));
  byId("chat-title").textContent = payload.title;
  applySessionContext(payload);
  updateMessageCount(payload.messages.length);
  threadStates(payload.messages.length ? "none" : "empty");
  scrollThreadToBottom();
}

async function loadSession(sessionId) {
  activeId = sessionId;
  suggestionsDismissed = false;
  threadStates("loading");
  clear(byId("chat-thread"));
  try {
    const payload = await get(`/api/chat/sessions/${sessionId}`);
    if (activeId === sessionId) {
      renderThread(payload);
      if (payload.messages.length) fetchSuggestions(sessionId);
      else byId("chat-suggestions").hidden = true;
    }
    await loadSessions(false);
  } catch (error) {
    byId("chat-error-text").textContent = friendlyError(error);
    threadStates("error");
  }
}

function startNewChat() {
  activeId = null;
  suggestionsDismissed = false;
  byId("chat-suggestions").hidden = true;
  byId("chat-media-badge").hidden = true;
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
  const charValue = byId("chat-character-select").value;
  const created = await post("/api/chat/sessions", {
    mode: "free",
    character_id: charValue ? Number(charValue) : null,
  });
  activeId = created.id;
  byId("chat-title").textContent = created.title;
  applySessionContext(created);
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
    if (getTtsSettings().autoPlay) {
      speakText(payload.assistant_message.content, activeVoice);
    }
    fetchSuggestions(sessionId);
    await loadSessions(false);
  } catch (error) {
    byId("chat-send-error-text").textContent = `${friendlyError(error)} Your text is still here.`;
    byId("chat-send-error").hidden = false;
  } finally {
    setSending(false);
    input.focus();
  }
}

function syncTtsControls() {
  const supported = isTtsSupported();
  const autoPlayBtn = byId("chat-autoplay");
  const rateSelect = byId("chat-tts-rate");
  byId("chat-tts-unavailable").hidden = supported;
  autoPlayBtn.hidden = !supported;
  rateSelect.hidden = !supported;
  if (!supported) return;
  const settings = getTtsSettings();
  autoPlayBtn.textContent = `Auto-play: ${settings.autoPlay ? "On" : "Off"}`;
  autoPlayBtn.classList.toggle("button--pinned", settings.autoPlay);
  autoPlayBtn.setAttribute("aria-pressed", String(settings.autoPlay));
  rateSelect.value = String(settings.rate);
}

async function loadCharacterChoices() {
  const select = byId("chat-character-select");
  try {
    const payload = await get("/api/characters");
    characterMap = new Map(payload.items.map((item) => [item.id, item]));
    clear(select);
    select.appendChild(makeElement("option", { text: "Default tutor", attributes: { value: "" } }));
    payload.items.forEach((char) => {
      select.appendChild(makeElement("option", { text: char.name, attributes: { value: char.id } }));
    });
  } catch (error) {
    // Keep default tutor option if characters are unavailable.
  }
}

function initializeChat() {
  syncTtsControls();
  byId("chat-character-select").addEventListener("change", async (event) => {
    const charId = event.target.value ? Number(event.target.value) : null;
    if (activeId !== null) {
      try {
        const updated = await put(`/api/chat/sessions/${activeId}/character`, { character_id: charId });
        applySessionContext(updated);
      } catch (error) {
        showToast(friendlyError(error), "error");
      }
    } else {
      applySessionContext({ character_id: charId });
    }
  });
  byId("chat-autoplay").addEventListener("click", () => {
    const next = saveTtsSettings({ autoPlay: !getTtsSettings().autoPlay });
    syncTtsControls();
    showToast(next.autoPlay ? "Auto-play enabled for replies." : "Auto-play turned off.");
  });
  byId("chat-tts-rate").addEventListener("change", (event) => {
    saveTtsSettings({ rate: Number(event.target.value) });
  });
  byId("chat-targets-toggle").addEventListener("click", () => {
    const panel = byId("chat-target-picker");
    const open = panel.hidden;
    panel.hidden = !open;
    byId("chat-targets-toggle").setAttribute("aria-expanded", String(open));
    if (open) loadTargetPicker();
  });
  byId("chat-targets-close").addEventListener("click", () => {
    byId("chat-target-picker").hidden = true;
    byId("chat-targets-toggle").setAttribute("aria-expanded", "false");
  });
  byId("chat-suggestions-dismiss").addEventListener("click", () => {
    suggestionsDismissed = true;
    byId("chat-suggestions").hidden = true;
  });
  byId("chat-suggestions-refresh").addEventListener("click", () => {
    suggestionsDismissed = false;
    if (activeId !== null) fetchSuggestions(activeId);
  });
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
  loadCharacterChoices().then(async () => {
    const requested = new URLSearchParams(window.location.search).get("session_id");
    if (requested) {
      await loadSessions(false);
      await loadSession(Number(requested));
    } else {
      await loadSessions(true);
    }
  });
}

initializeChat();
