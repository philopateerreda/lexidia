import { get, post, put, remove } from "../core/api.js";
import { byId, clear, friendlyError, makeElement } from "../core/dom.js";
import { isTtsSupported, listVoices, speakText } from "../core/tts.js";
import { showToast } from "../components/toast.js";

let editingId = null;

function populateVoices() {
  const select = byId("char-voice");
  const current = select.value;
  clear(select);
  select.appendChild(makeElement("option", { text: "System English fallback", attributes: { value: "" } }));
  if (!isTtsSupported()) {
    byId("char-voice-preview").disabled = true;
    byId("char-voice-note").textContent =
      "Browser speech synthesis is unavailable here; character voice preferences will fall back cleanly on supported browsers.";
    return;
  }
  const voices = listVoices().filter((v) => v.lang.toLowerCase().startsWith("en") || v.default);
  const all = voices.length ? voices : listVoices();
  all.forEach((voice) => {
    const opt = makeElement("option", {
      text: `${voice.name} (${voice.lang})`,
      attributes: { value: voice.voiceURI, "data-lang": voice.lang },
    });
    select.appendChild(opt);
  });
  if (current) select.value = current;
}

function resetForm() {
  editingId = null;
  byId("character-form").reset();
  byId("character-form-title").textContent = "Create custom character";
  byId("character-form-submit").textContent = "Save character";
  byId("character-form-cancel").hidden = true;
}

function fillForm(character) {
  editingId = character.id;
  byId("character-form-title").textContent = `Edit ${character.name}`;
  byId("character-form-submit").textContent = "Update character";
  byId("character-form-cancel").hidden = false;
  byId("char-name").value = character.name;
  byId("char-role").value = character.profile.role;
  byId("char-personality").value = character.profile.personality;
  byId("char-style").value = character.profile.speaking_style;
  byId("char-correction").value = character.profile.correction_style;
  byId("char-greeting").value = character.profile.sample_greeting;
  byId("char-voice").value = character.profile.voice_uri || "";
  byId("char-rate").value = String(character.profile.voice_rate || 1);
  byId("char-name").focus();
}

function characterCard(character) {
  const card = makeElement("article", { className: "card character-card" });
  const head = makeElement("div", { className: "character-card__head" });
  head.appendChild(makeElement("h2", { className: "card__title", text: character.name }));
  head.appendChild(makeElement("span", {
    className: `chip ${character.is_builtin ? "chip--accent" : ""}`,
    text: character.is_builtin ? "Built-in" : "Custom",
  }));
  card.appendChild(head);
  card.appendChild(makeElement("p", { className: "character-card__role", text: character.profile.role }));
  card.appendChild(makeElement("p", { className: "text-small", text: character.profile.personality }));
  const chips = makeElement("div", { className: "chip-list" });
  chips.appendChild(makeElement("span", { className: "chip", text: `Correction: ${character.profile.correction_style}` }));
  chips.appendChild(makeElement("span", { className: "chip", text: `${character.profile.voice_lang} · ${character.profile.voice_rate}x` }));
  card.appendChild(chips);
  card.appendChild(makeElement("p", { className: "character-card__greeting", text: character.profile.sample_greeting }));

  const actions = makeElement("div", { className: "character-card__actions" });
  const chatBtn = makeElement("button", { className: "button button--small", text: "Chat", attributes: { type: "button" } });
  chatBtn.addEventListener("click", async () => {
    chatBtn.disabled = true;
    try {
      const session = await post("/api/chat/sessions", {
        mode: "free",
        character_id: character.id,
        title: `With ${character.name}`,
      });
      window.location.assign(`/chat?session_id=${session.id}`);
    } catch (error) {
      chatBtn.disabled = false;
      showToast(friendlyError(error), "error");
    }
  });
  actions.appendChild(chatBtn);

  if (!character.is_builtin) {
    const editBtn = makeElement("button", {
      className: "button button--secondary button--small",
      text: "Edit",
      attributes: { type: "button" },
    });
    editBtn.addEventListener("click", () => fillForm(character));
    const delBtn = makeElement("button", {
      className: "button button--danger-ghost button--small",
      text: "Delete",
      attributes: { type: "button" },
    });
    delBtn.addEventListener("click", async () => {
      delBtn.disabled = true;
      try {
        await remove(`/api/characters/${character.id}`);
        if (editingId === character.id) resetForm();
        showToast(`${character.name} deleted.`);
        await loadCharacters();
      } catch (error) {
        delBtn.disabled = false;
        showToast(friendlyError(error), "error");
      }
    });
    actions.append(editBtn, delBtn);
  }
  card.appendChild(actions);
  return card;
}

async function loadCharacters() {
  byId("characters-loading").hidden = false;
  byId("characters-error").hidden = true;
  clear(byId("characters-grid"));
  try {
    const payload = await get("/api/characters");
    const grid = byId("characters-grid");
    payload.items.forEach((item) => grid.appendChild(characterCard(item)));
  } catch (error) {
    byId("characters-error-text").textContent = friendlyError(error);
    byId("characters-error").hidden = false;
  } finally {
    byId("characters-loading").hidden = true;
  }
}

async function saveCharacter(event) {
  event.preventDefault();
  const voiceSelect = byId("char-voice");
  const selectedOpt = voiceSelect.selectedOptions?.[0];
  const lang = selectedOpt?.dataset?.lang || "en-US";
  const body = {
    name: byId("char-name").value.trim(),
    profile: {
      role: byId("char-role").value.trim(),
      personality: byId("char-personality").value.trim(),
      speaking_style: byId("char-style").value.trim(),
      correction_style: byId("char-correction").value,
      sample_greeting: byId("char-greeting").value.trim(),
      voice_uri: voiceSelect.value || null,
      voice_lang: lang,
      voice_rate: Number(byId("char-rate").value),
    },
  };
  const submit = byId("character-form-submit");
  submit.disabled = true;
  try {
    if (editingId) {
      await put(`/api/characters/${editingId}`, body);
      showToast("Character updated.");
    } else {
      await post("/api/characters", body);
      showToast("Character created.");
    }
    resetForm();
    await loadCharacters();
  } catch (error) {
    showToast(friendlyError(error), "error");
  } finally {
    submit.disabled = false;
  }
}

function initializeCharacters() {
  populateVoices();
  if (isTtsSupported()) {
    window.speechSynthesis.addEventListener("voiceschanged", populateVoices);
  }
  byId("char-voice-preview").addEventListener("click", () => {
    const sample = byId("char-greeting").value.trim() || "Hello, ready to practice English together?";
    const voiceSelect = byId("char-voice");
    const lang = voiceSelect.selectedOptions?.[0]?.dataset?.lang || "en-US";
    speakText(sample, {
      voiceURI: voiceSelect.value,
      lang,
      rate: Number(byId("char-rate").value),
    });
  });
  byId("character-form").addEventListener("submit", saveCharacter);
  byId("character-form-cancel").addEventListener("click", resetForm);
  byId("characters-retry").addEventListener("click", loadCharacters);
  loadCharacters();
}

initializeCharacters();
