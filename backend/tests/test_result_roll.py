"""Tests for Phase 11: Result Roll, Nine Frames, Stamps, and Story Viewer (UI/UX §9, API §5, AI Analysis §6-7)."""

from pathlib import Path


def test_phase_11_files_exist():
    """Verify all Phase 11 JS and view files exist."""
    assert Path("frontend/js/views/vibe.js").exists()
    assert Path("frontend/js/views/frames.js").exists()


def test_nine_frames_renderers_defined():
    """Verify all 9 individual frame renderers are implemented in frames.js."""
    frames_js = Path("frontend/js/views/frames.js").read_text(encoding="utf-8")
    expected_renderers = [
        "renderFrame1Aura",
        "renderFrame2Roast",
        "renderFrame3TheFullTea",
        "renderFrame4ContactSheet",
        "renderFrame5Dial",
        "renderFrame6Flags",
        "renderFrame7PlotTwist",
        "renderFrame8Quests",
        "renderFrame9Share",
    ]
    for renderer in expected_renderers:
        assert renderer in frames_js, f"Missing frame renderer: {renderer}"


def test_frame1_shows_profile_type_and_aura():
    """Verify Frame 1 renders profile_type label and aura gradient (UI/UX §9.1, v2.1 addition)."""
    frames_js = Path("frontend/js/views/frames.js").read_text(encoding="utf-8")
    assert "profile_type" in frames_js
    assert "getAuraGradient" in frames_js
    assert "tagline-box" in frames_js


def test_frame2_scratch_and_tap_alternative():
    """Verify Frame 2 roast offers scratch and tap reveal alternatives."""
    frames_js = Path("frontend/js/views/frames.js").read_text(encoding="utf-8")
    assert "scratch-overlay" in frames_js
    assert "btn-reveal-all" in frames_js


def test_story_viewer_stamps_and_navigation():
    """Verify vibe.js includes Demo data stamp, Backup roast stamp, and keyboard/touch navigation."""
    vibe_js = Path("frontend/js/views/vibe.js").read_text(encoding="utf-8")
    assert "Demo data" in vibe_js
    assert "Backup roast" in vibe_js
    assert "ArrowLeft" in vibe_js
    assert "ArrowRight" in vibe_js
    assert "dock-react" in vibe_js
    assert "dock-share" in vibe_js
