const STORAGE_KEY = "lexidia-tts";

function defaults() {
  return { autoPlay: false, voiceURI: "", rate: 1.0 };
}

export function isTtsSupported() {
  return (
    typeof window !== "undefined" &&
    "speechSynthesis" in window &&
    typeof SpeechSynthesisUtterance !== "undefined"
  );
}

export function getTtsSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaults();
    const parsed = JSON.parse(raw);
    return {
      autoPlay: Boolean(parsed.autoPlay),
      voiceURI: typeof parsed.voiceURI === "string" ? parsed.voiceURI : "",
      rate: typeof parsed.rate === "number" && parsed.rate >= 0.5 && parsed.rate <= 2.0 ? parsed.rate : 1.0,
    };
  } catch (error) {
    return defaults();
  }
}

export function saveTtsSettings(partial) {
  const next = { ...getTtsSettings(), ...partial };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch (error) {
    // Settings still apply in memory when storage is unavailable.
  }
  return next;
}

export function listVoices() {
  if (!isTtsSupported()) return [];
  return window.speechSynthesis.getVoices() || [];
}

export function resolveVoice(preferredUri = "", preferredLang = "en") {
  const voices = listVoices();
  if (!voices.length) return null;
  if (preferredUri) {
    const exact = voices.find((voice) => voice.voiceURI === preferredUri);
    if (exact) return exact;
  }
  return (
    voices.find((voice) => voice.lang.toLowerCase().startsWith(preferredLang.toLowerCase())) ||
    voices.find((voice) => voice.lang.toLowerCase().startsWith("en")) ||
    voices[0]
  );
}

export function stopSpeaking() {
  if (!isTtsSupported()) return;
  window.speechSynthesis.cancel();
}

export function speakText(text, overrides = {}) {
  if (!isTtsSupported()) return false;
  const cleaned = String(text || "").replace(/\*\*/g, "").trim();
  if (!cleaned) return false;
  const settings = getTtsSettings();
  const utterance = new SpeechSynthesisUtterance(cleaned);
  utterance.rate = typeof overrides.rate === "number" ? overrides.rate : settings.rate;
  const voice = resolveVoice(overrides.voiceURI ?? settings.voiceURI, overrides.lang || "en");
  if (voice) utterance.voice = voice;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
  return true;
}
