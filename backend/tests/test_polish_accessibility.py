"""Tests for Phase 13: Polish, Accessibility, Performance, and Anti-Slop (UI/UX §1.1, §5, §13, §16, Development Phases §15)."""

import math
from pathlib import Path


def _relative_luminance(hex_color: str) -> float:
    """Calculate WCAG relative luminance for a hex color."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) == 3:
        hex_color = "".join(c * 2 for c in hex_color)
    r, g, b = (int(hex_color[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def _adjust(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else math.pow((c + 0.055) / 1.055, 2.4)

    return 0.2126 * _adjust(r) + 0.7152 * _adjust(g) + 0.0722 * _adjust(b)


def _contrast_ratio(hex1: str, hex2: str) -> float:
    """Calculate WCAG contrast ratio between two hex colors."""
    l1 = _relative_luminance(hex1)
    l2 = _relative_luminance(hex2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def test_theme_contrast_meets_wcag_aa_and_aaa():
    """Verify background and ink contrast in both Darkroom and Paper themes meets WCAG AA (>= 4.5:1) and AAA (>= 7:1)."""
    tokens_css = Path("frontend/css/tokens.css").read_text(encoding="utf-8")

    # Darkroom theme
    assert "--bg: #0A0A0B;" in tokens_css
    assert "--ink: #F4F1EA;" in tokens_css
    dark_ratio = _contrast_ratio("#0A0A0B", "#F4F1EA")
    assert dark_ratio >= 14.0, f"Darkroom contrast {dark_ratio:.2f}:1 does not meet WCAG AAA"

    # Paper theme
    assert "--bg: #F3EFE6;" in tokens_css
    assert "--ink: #141414;" in tokens_css
    paper_ratio = _contrast_ratio("#F3EFE6", "#141414")
    assert paper_ratio >= 13.0, f"Paper contrast {paper_ratio:.2f}:1 does not meet WCAG AAA"


def test_focus_rings_and_touch_targets():
    """Verify visible focus rings and minimum touch targets (44px) are implemented in CSS (UI/UX §13)."""
    base_css = Path("frontend/css/base.css").read_text(encoding="utf-8")
    components_css = Path("frontend/css/components.css").read_text(encoding="utf-8")

    # Focus-visible rings
    assert ":focus-visible" in base_css
    assert "outline: 2px solid var(--acid)" in base_css

    # 44px touch targets on buttons & controls
    assert "min-height: 44px" in components_css or "height: 54px" in components_css
    assert ".dock-btn" in components_css
    assert "min-width: 44px" in components_css
    assert ".sheet-close-btn" in components_css


def test_reduced_motion_parity():
    """Verify reduced motion overrides in CSS and JS (UI/UX §5, §13)."""
    motion_css = Path("frontend/css/motion.css").read_text(encoding="utf-8")
    settings_js = Path("frontend/js/settings.js").read_text(encoding="utf-8")
    frames_js = Path("frontend/js/views/frames.js").read_text(encoding="utf-8")
    scan_js = Path("frontend/js/views/scan.js").read_text(encoding="utf-8")

    # CSS reduced motion overrides
    assert "@media (prefers-reduced-motion: reduce)" in motion_css
    assert '[data-reduced-motion="reduce"]' in motion_css
    assert "animation: none !important" in motion_css

    # Settings reduced motion support
    assert "reducedMotion: 'auto'" in settings_js or 'reducedMotion: "auto"' in settings_js
    assert "isReducedMotion" in settings_js
    assert "data-reduced-motion" in settings_js

    # JS reduced motion parity: scratch revealed immediately, confetti disabled
    assert "isReducedMotion()" in frames_js
    assert "isReducedMotion()" in scan_js


def test_sound_and_haptics_guarding():
    """Verify sound is off by default and guarded, and haptics has tap/success/error (UI/UX §5)."""
    settings_js = Path("frontend/js/settings.js").read_text(encoding="utf-8")
    a11y_js = Path("frontend/js/a11y.js").read_text(encoding="utf-8")

    # Sound is off by default
    assert "sound: false" in settings_js

    # Synthesizer methods defined
    assert "SoundSynthesizer" in a11y_js or "sound" in a11y_js
    assert "shutter()" in a11y_js
    assert "tick()" in a11y_js
    assert "chime()" in a11y_js
    assert "!settingsManager.settings.sound" in a11y_js

    # Haptics methods guarded
    assert "!settingsManager.settings.haptics" in a11y_js
    assert "tap:" in a11y_js
    assert "success:" in a11y_js
    assert "error:" in a11y_js


def test_anti_slop_checklist():
    """Verify compliance with UI/UX §1.1 Anti-slop rules (word count, no buzzwords, no decorative AI)."""
    landing_js = Path("frontend/js/views/landing.js").read_text(encoding="utf-8")
    copy_js = Path("frontend/js/copy.js").read_text(encoding="utf-8")

    # Banned phrases in copy.js
    banned_phrases = [
        "powered by ai",
        "welcome",
        "unlock insights",
        "discover",
        "magic of ai",
        "explore your profile",
        "game changer",
    ]
    copy_lower = copy_js.lower()
    for phrase in banned_phrases:
        assert phrase not in copy_lower, f"Banned phrase found in copy: '{phrase}'"

    # Landing visible word budget check:
    # "InstaVibe", "Dark", "Paper", "Your grid,", "developed.", "username or link", "Develop it"
    # Ensure no explanatory paragraphs or marketing hero blocks in landing.js
    assert "explainer" not in landing_js.lower()
    assert "features" not in landing_js.lower()

    # The word "AI" must not appear on main landing screen
    assert "AI Analysis" not in landing_js
    assert "Powered by AI" not in landing_js


def test_performance_bundle_budget():
    """Verify performance budget: total frontend JS source is under 250 KB (UI/UX §13)."""
    frontend_dir = Path("frontend/js")
    total_js_bytes = sum(f.stat().st_size for f in frontend_dir.rglob("*.js"))
    assert total_js_bytes < 250 * 1024, (
        f"Total frontend JS size {total_js_bytes / 1024:.1f} KB exceeds 250 KB budget"
    )
