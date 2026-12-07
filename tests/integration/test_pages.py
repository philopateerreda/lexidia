"""Server-rendered P1b pages, versioned assets, and dev-only styleguide."""

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.constants import APP_VERSION
from backend.app.main import create_app
from scripts.migrate import upgrade


def test_p1b_pages_and_assets(client: TestClient) -> None:
    """Every implemented page renders its workflow landmark and safe shell."""
    root = client.get("/", follow_redirects=False)
    assert root.status_code == 307
    assert root.headers["location"] == "/dictionary"
    for path, landmark in (
        ("/dictionary", 'id="dictionary-query"'),
        ("/review", 'id="review-reveal"'),
        ("/words", 'id="words-query"'),
        ("/chat", 'id="chat-input"'),
        ("/stories", 'id="story-form"'),
        ("/calibration", 'id="calibration-passages"'),
        ("/media", 'id="media-upload-form"'),
        ("/characters", 'id="character-form"'),
        ("/faults", 'id="faults-drill-category"'),
        ("/wordmap", 'id="wordmap-query"'),
        ("/phonetics", 'id="phonetics-word-input"'),
    ):
        response = client.get(path)
        assert response.status_code == 200
        assert landmark in response.text
        assert 'data-theme="light"' in response.text
        assert "Mock provider" in response.text
        assert f"/static/js/core/shell.js?v={APP_VERSION}" in response.text
        assert response.text.count("<script>") == 1
        assert 'href="/calibration"' in response.text
        assert 'href="/media"' in response.text
        assert 'href="/characters"' in response.text
        assert 'href="/faults"' in response.text
        assert 'href="/wordmap"' in response.text
        assert 'href="/phonetics"' in response.text
        assert 'id="word-tab-watch"' in response.text
        assert 'id="word-tab-image"' in response.text
        assert 'id="word-tab-related"' in response.text
    for asset in (
        "/static/css/base/tokens.css",
        "/static/css/components/modal.css",
        "/static/js/components/wordCapture.js",
        "/static/js/components/wordModal.js",
        "/static/js/components/youglish.js",
        "/static/js/pages/review.js",
        "/static/js/pages/chat.js",
        "/static/js/pages/stories.js",
        "/static/js/pages/calibration.js",
        "/static/js/pages/media.js",
        "/static/js/pages/characters.js",
        "/static/vendor/cytoscape.min.js",
        "/static/js/components/graphView.js",
        "/static/js/pages/faults.js",
        "/static/js/pages/wordmap.js",
        "/static/js/pages/phonetics.js",
        "/static/css/pages/chat.css",
        "/static/css/pages/stories.css",
        "/static/css/pages/calibration.css",
        "/static/css/pages/media.css",
        "/static/css/pages/characters.css",
        "/static/css/pages/faults.css",
        "/static/css/pages/wordmap.css",
        "/static/css/pages/phonetics.css",
    ):
        assert client.get(asset).status_code == 200


def test_styleguide_is_dev_only(client: TestClient, settings: Settings) -> None:
    """The design reference is absent in test mode and explicitly enabled in dev."""
    assert client.get("/dev/styleguide").status_code == 404
    dev_settings = settings.model_copy(update={"ENV": "dev"})
    upgrade(dev_settings.DATABASE_URL)
    with TestClient(create_app(dev_settings)) as dev_client:
        response = dev_client.get("/dev/styleguide")
        assert response.status_code == 200
        assert 'id="styleguide-dialog"' in response.text
        assert 'href="/dev/styleguide"' in response.text
        assert f"/static/js/pages/styleguide.js?v={APP_VERSION}" in response.text
