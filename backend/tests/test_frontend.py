"""Tests for Phase 9: Frontend Foundation, Landing, and Static Assets (Phase 9 Gate, UI/UX §6, TRD §10)."""

import re
from pathlib import Path

from fastapi.testclient import TestClient


def test_index_html_served_at_root(client: TestClient):
    """GET / serves index.html with 200 OK and proper structure."""
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")
    assert '<div id="app"' in resp.text
    assert "/static/js/app.js" in resp.text


def test_static_css_and_js_served(client: TestClient):
    """Static assets under /static are served successfully."""
    # Check CSS
    css_res = client.get("/static/css/tokens.css")
    assert css_res.status_code == 200
    assert "--bg:" in css_res.text
    assert "--acid:" in css_res.text

    # Check Base CSS
    base_res = client.get("/static/css/base.css")
    assert base_res.status_code == 200
    assert "#app" in base_res.text

    # Check Components CSS
    comp_res = client.get("/static/css/components.css")
    assert comp_res.status_code == 200
    assert ".btn-primary" in comp_res.text

    # Check Motion CSS
    motion_res = client.get("/static/css/motion.css")
    assert motion_res.status_code == 200
    assert "prefers-reduced-motion" in motion_res.text

    # Check JS
    js_res = client.get("/static/js/app.js")
    assert js_res.status_code == 200
    assert "Router" in js_res.text


def test_frontend_no_inner_html_with_untrusted_data():
    """Lint check: verify frontend never uses innerHTML with raw dynamic/untrusted data (UI/UX §1.1)."""
    frontend_dir = Path("frontend/js")
    violations = []

    for path in frontend_dir.rglob("*.js"):
        content = path.read_text(encoding="utf-8")
        # Check for dangerously concatenating variables into innerHTML
        # Safe innerHTML with static template strings is allowed, but dynamic user variables must not be interpolated
        for line_no, line in enumerate(content.splitlines(), start=1):
            if "innerHTML" in line and (
                "${user" in line or "${input" in line or "${handle" in line
            ):
                violations.append(f"{path}:{line_no}: {line.strip()}")

    assert not violations, f"Found untrusted innerHTML interpolations: {violations}"


def test_frontend_no_secrets():
    """Verify frontend code contains no API keys, database credentials, or secret salts."""
    frontend_dir = Path("frontend")
    secret_patterns = [
        re.compile(r"gsk_[a-zA-Z0-9]{20,}", re.IGNORECASE),
        re.compile(r"password\s*[:=]\s*['\"][^'\"]+['\"]", re.IGNORECASE),
        re.compile(r"DATABASE_PASSWORD", re.IGNORECASE),
        re.compile(r"HASH_SALT\s*=", re.IGNORECASE),
    ]

    leaks = []
    for path in frontend_dir.rglob("*"):
        if path.is_file() and path.suffix in (".js", ".html", ".css"):
            content = path.read_text(encoding="utf-8")
            for pattern in secret_patterns:
                if pattern.search(content):
                    leaks.append(f"{path}: matched {pattern.pattern}")

    assert not leaks, f"Found secret leak in frontend files: {leaks}"


def test_color_tokens_contrast_definitions():
    """Verify dark and paper color tokens are fully defined in tokens.css."""
    tokens_file = Path("frontend/css/tokens.css")
    assert tokens_file.exists()
    content = tokens_file.read_text(encoding="utf-8")

    # Darkroom tokens
    assert "--bg: #0A0A0B;" in content
    assert "--surface: #141416;" in content
    assert "--line: #2A2A2E;" in content
    assert "--ink: #F4F1EA;" in content
    assert "--acid: #D4FF3A;" in content
    assert "--safelight: #FF4A2B;" in content

    # Paper tokens
    assert '[data-theme="paper"]' in content
    assert "--bg: #F3EFE6;" in content
    assert "--surface: #FBF8F1;" in content
    assert "--ink: #141414;" in content
    assert "--safelight: #D93A1D;" in content


def test_reduced_motion_rules():
    """Verify reduced-motion removes animations, shake, and shutter flash."""
    motion_file = Path("frontend/css/motion.css")
    assert motion_file.exists()
    content = motion_file.read_text(encoding="utf-8")

    assert "@media (prefers-reduced-motion: reduce)" in content
    assert ".shake" in content
    assert ".shutter-flash" in content
    assert ".cycle-word" in content
