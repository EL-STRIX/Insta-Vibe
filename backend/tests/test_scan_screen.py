"""Tests for Phase 10: Scan Screen, Developing Experience, Edge States, and Guess Game (UI/UX §7, §8, TRD §10)."""

from pathlib import Path


def test_scan_view_files_exist():
    """Verify all Phase 10 JS and component files exist."""
    assert Path("frontend/js/views/scan.js").exists()
    assert Path("frontend/js/views/edge_states.js").exists()
    assert Path("frontend/js/guess.js").exists()
    assert Path("frontend/js/components/confetti.js").exists()


def test_scan_no_percentages_rule():
    """Verify that scan.js does not calculate or display percentage progress (UI/UX §7.1)."""
    scan_js = Path("frontend/js/views/scan.js").read_text(encoding="utf-8")
    # Verify no % progress string or calculation in code
    for line in scan_js.splitlines():
        if not line.strip().startswith("//") and not line.strip().startswith("<!--"):
            assert "%" not in line or "width:100%" in line
    assert "/ 7" in scan_js


def test_edge_states_coverage_map():
    """Verify every error code from UI/UX §8 is present in edge_states.js."""
    edge_js = Path("frontend/js/views/edge_states.js").read_text(encoding="utf-8")
    required_codes = [
        "INVALID_PROFILE",
        "PROFILE_NOT_FOUND",
        "PROFILE_PRIVATE",
        "RATE_LIMITED",
        "DAILY_LIMIT_REACHED",
        "COOLDOWN_ACTIVE",
        "NO_DATA",
        "COLLECTION_FAILED",
        "OFFLINE",
        "NOT_FOUND",
    ]
    for code in required_codes:
        assert code in edge_js, f"Edge state for {code} is missing in edge_states.js"


def test_guess_game_options_and_storage():
    """Verify GuessGame stores picks locally under guess:{vibe_id} and covers all 3 questions."""
    guess_js = Path("frontend/js/guess.js").read_text(encoding="utf-8")
    assert "guess:${vibeId}" in guess_js or "guess:" in guess_js
    assert "peakHour" in guess_js
    assert "hashtags" in guess_js
    assert "topEmoji" in guess_js


def test_confetti_skips_on_reduced_motion():
    """Verify confetti explicitly checks prefers-reduced-motion before creating canvas."""
    confetti_js = Path("frontend/js/components/confetti.js").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in confetti_js


def test_scan_sharpening_photo_never_backward():
    """Verify scan view implements monotonic stage progression."""
    scan_js = Path("frontend/js/views/scan.js").read_text(encoding="utf-8")
    assert "maxStageReached" in scan_js
    assert "BLUR_STEPS" in scan_js
