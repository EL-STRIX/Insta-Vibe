"""Instagram handle and URL normalization logic (API §4.1)."""

import re
from urllib.parse import urlparse

from backend.app.core.exceptions import InvalidProfileException

# Valid Instagram username regex:
# Letters, numbers, periods, underscores; 1-30 chars; does not end with a period.
HANDLE_REGEX = re.compile(r"^[a-z0-9._]{1,30}$")


def normalize_instagram_input(input_val: str) -> str:
    """Normalize user-submitted Instagram profile string or URL to standard username."""
    if not input_val or not isinstance(input_val, str):
        raise InvalidProfileException("Username or profile URL cannot be empty.")

    cleaned = input_val.strip()

    # Strip leading @
    if cleaned.startswith("@"):
        cleaned = cleaned[1:].strip()

    # Handle URLs (e.g., https://www.instagram.com/username/?hl=en)
    if "instagram.com" in cleaned.lower() or cleaned.startswith(("http://", "https://")):
        if not cleaned.startswith(("http://", "https://")):
            cleaned = "https://" + cleaned

        parsed = urlparse(cleaned)
        path = parsed.path.strip("/")
        # Path might be 'username' or 'p/shortcode' or 'reel/shortcode'
        parts = [p for p in path.split("/") if p]
        if not parts:
            raise InvalidProfileException("No username found in Instagram URL.")

        # Ignore special Instagram route segments if entered accidentally
        if parts[0] in ("p", "reel", "stories", "tv", "explore"):
            raise InvalidProfileException(f"Direct link to '{parts[0]}' is not a profile URL.")

        cleaned = parts[0]

    # Lowercase
    username = cleaned.lower()

    # Validation: length, characters, not ending with '.'
    if not HANDLE_REGEX.match(username) or username.endswith("."):
        raise InvalidProfileException(f"'{input_val}' is not a valid Instagram username or URL.")

    return username
