"""Static frontend module integrity and frozen interaction contracts."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS_ROOT = ROOT / "frontend" / "static" / "js"


def test_all_frontend_module_imports_resolve() -> None:
    """Every relative static and dynamic ES-module import points to a real file."""
    imports: list[tuple[Path, str]] = []
    for path in JS_ROOT.rglob("*.js"):
        source = path.read_text(encoding="utf-8")
        specifiers = re.findall(r'from\s+"([^"]+)"', source)
        specifiers += re.findall(r'import\("([^"]+)"\)', source)
        imports.extend((path, specifier) for specifier in specifiers)
    assert imports
    for path, specifier in imports:
        if specifier.startswith("."):
            assert (path.parent / specifier).resolve().is_file(), f"{path}: {specifier}"


def test_frontend_fetch_capture_and_review_contracts() -> None:
    """The sole fetch wrapper, two capture gestures, and keyboard review remain wired."""
    fetch_users = [
        path.relative_to(ROOT).as_posix()
        for path in JS_ROOT.rglob("*.js")
        if re.search(r"\bfetch\s*\(", path.read_text(encoding="utf-8"))
    ]
    assert fetch_users == ["frontend/static/js/core/api.js"]
    capture = (JS_ROOT / "components" / "wordCapture.js").read_text(encoding="utf-8")
    assert '"dblclick"' in capture and '"mouseup"' in capture
    assert "words.length > 3" in capture
    review = (JS_ROOT / "pages" / "review.js").read_text(encoding="utf-8")
    assert 'event.code === "Space"' in review
    assert '["1", "2", "3", "4"].includes(event.key)' in review
    assert 'document.querySelector("dialog[open]")' in review
    assert 'target?.closest("button, a")' in review
    dom = (JS_ROOT / "core" / "dom.js").read_text(encoding="utf-8")
    render = dom[dom.index("function renderMarked") :]
    assert "escapeHtml(value)" in render
    assert render.index("escapeHtml(value)") < render.index("innerHTML")


def test_chat_story_and_capture_frontend_contracts() -> None:
    """P1b modules retain keyboard, safe-rendering, picker, and provenance contracts."""
    chat = (JS_ROOT / "pages" / "chat.js").read_text(encoding="utf-8")
    assert 'event.key === "Enter" && !event.shiftKey' in chat
    assert "renderMarked(content, message.content)" in chat
    assert '"data-capture-source": "chat"' in chat
    assert "chat-send-retry" in chat and "chat-typing" in chat
    chat_css = (ROOT / "frontend" / "static" / "css" / "pages" / "chat.css").read_text(
        encoding="utf-8"
    )
    assert "field-sizing: content" in chat_css
    stories = (JS_ROOT / "pages" / "stories.js").read_text(encoding="utf-8")
    assert 'renderMarked(byId("story-output"), payload.story)' in stories
    assert "if (wordIds.length) payload.word_ids = wordIds" in stories
    assert '"story-missing"' in stories
    capture = (JS_ROOT / "components" / "wordCapture.js").read_text(encoding="utf-8")
    assert "sentenceContext" in capture and "data-source-ref-id" in capture
    modal = (JS_ROOT / "components" / "wordModal.js").read_text(encoding="utf-8")
    assert "source: currentSource" in modal
    assert "source_ref_id: currentSourceRefId" in modal


def test_p2a_calibration_targets_and_chat_chip_contracts() -> None:
    """P2a pages wire calibration submit, target toggles, mastery bars, and used chips."""
    calibration = (JS_ROOT / "pages" / "calibration.js").read_text(encoding="utf-8")
    assert "/api/calibration/sessions" in calibration
    assert "/submit" in calibration
    assert "lexidia:calibration-changed" in calibration
    words = (JS_ROOT / "pages" / "words.js").read_text(encoding="utf-8")
    assert "/target" in words and "mastery_weight" in words
    chat = (JS_ROOT / "pages" / "chat.js").read_text(encoding="utf-8")
    assert "used_targets" in chat and "used: " in chat
    modal = (JS_ROOT / "components" / "wordModal.js").read_text(encoding="utf-8")
    assert "word-modal-target" in modal and "word-modal-mastery-bar" in modal


def test_p2b_suggestions_insights_and_tts_contracts() -> None:
    """P2b wires suggestions card, contrast/scene actions, and localStorage TTS wrapper."""
    tts = (JS_ROOT / "core" / "tts.js").read_text(encoding="utf-8")
    assert "speechSynthesis" in tts and "localStorage" in tts
    chat = (JS_ROOT / "pages" / "chat.js").read_text(encoding="utf-8")
    assert "/suggestions" in chat and "chat-suggestions-dismiss" in chat
    assert "speakText" in chat and "chat-autoplay" in chat
    modal = (JS_ROOT / "components" / "wordModal.js").read_text(encoding="utf-8")
    assert "/contrast" in modal and "/scene" in modal
    assert "word-modal-contrast-btn" in modal and "word-modal-scene-btn" in modal


def test_p3a_media_importer_contracts() -> None:
    """P3a media page uses core/api.js upload(), dropzone, top-25 selection, and marked context."""
    media = (JS_ROOT / "pages" / "media.js").read_text(encoding="utf-8")
    assert 'upload("/api/media"' in media
    assert "/add-words" in media
    assert "index < 25" in media
    assert "renderMarked(contextEl" in media


def test_p3b_characters_and_media_chat_contracts() -> None:
    """P3b wires character voices, media summarize, and character-aware chat TTS."""
    chars = (JS_ROOT / "pages" / "characters.js").read_text(encoding="utf-8")
    assert "listVoices()" in chars and "voiceschanged" in chars
    assert "/api/characters" in chars and "char-voice-preview" in chars
    media = (JS_ROOT / "pages" / "media.js").read_text(encoding="utf-8")
    assert "/summarize" in media and "media-chat-btn" in media
    chat = (JS_ROOT / "pages" / "chat.js").read_text(encoding="utf-8")
    assert "chat-character-select" in chat and "activeVoice" in chat


def test_p3c_modal_tabs_watch_and_images_contracts() -> None:
    """P3c Word Modal wires four tabs, YouGlish wrapper, editable prompt, and selection."""
    modal = (JS_ROOT / "components" / "wordModal.js").read_text(encoding="utf-8")
    assert "mountYouglishWatch" in modal
    assert "word-modal-image-generate" in modal
    assert "/images/" in modal and "/select" in modal
    youglish = (JS_ROOT / "components" / "youglish.js").read_text(encoding="utf-8")
    assert "youglishEnabled" in youglish and "buildYouglishUrl" in youglish


def test_p4a_faults_dashboard_and_drill_contracts() -> None:
    """P4a Faults page consumes summary/drills APIs and opens Word Modal for related lemmas."""
    faults = (JS_ROOT / "pages" / "faults.js").read_text(encoding="utf-8")
    assert "/api/faults/summary" in faults and "/api/faults/drills" in faults
    assert "openWordModal" in faults and "/answer" in faults


def test_p4b_wordmap_cytoscape_and_modal_related_contracts() -> None:
    """P4b graph component uses Cytoscape tap/dbltap and wires WordMap + Modal Related tab."""
    graph = (JS_ROOT / "components" / "graphView.js").read_text(encoding="utf-8")
    assert "window.cytoscape" in graph and '"tap"' in graph and '"dbltap"' in graph
    wordmap = (JS_ROOT / "pages" / "wordmap.js").read_text(encoding="utf-8")
    assert "/api/wordmap/" in wordmap and "renderWordGraph" in wordmap
    modal = (JS_ROOT / "components" / "wordModal.js").read_text(encoding="utf-8")
    assert "loadWordRelated" in modal and "max_nodes: 20" in modal


def test_p4c_phonetics_notation_chart_and_drills_contracts() -> None:
    """P4c Phonetics page persists notation toggle in localStorage and drives TTS drills."""
    phonetics = (JS_ROOT / "pages" / "phonetics.js").read_text(encoding="utf-8")
    assert "localStorage" in phonetics and "lexidia-phonetics-notation" in phonetics
    assert "/api/phonetics/chart" in phonetics and "speakText" in phonetics
    assert "/api/phonetics/drills/minimal-pairs" in phonetics
