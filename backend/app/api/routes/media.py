"""Media proxy route for Instagram CDN images with disk cache and SSRF protection (API §7, Security §3)."""

import hashlib
import ipaddress
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db
from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import MediaForbiddenHostException, MediaTooLargeException
from backend.app.db.repositories.counter_repository import CounterRepository

router = APIRouter(tags=["Media Proxy"])

# Allowed Instagram CDN host domains (Security §3)
ALLOWED_MEDIA_DOMAINS = (
    ".cdninstagram.com",
    ".fbcdn.net",
    ".instagram.com",
    "cdninstagram.com",
    "fbcdn.net",
    "instagram.com",
)

PLACEHOLDER_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="150" height="150" viewBox="0 0 150 150">'
    b'<rect width="100%" height="100%" fill="#262626"/>'
    b'<text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" '
    b'fill="#8e8e8e" font-family="sans-serif" font-size="14">No Image</text>'
    b"</svg>"
)


def is_allowed_host(host: str) -> bool:
    """Verify host domain is in the allowed Instagram CDN list and not a private/loopback IP."""
    if not host:
        return False

    host_lower = host.lower()

    # Block IP addresses (SSRF protection)
    try:
        ip = ipaddress.ip_address(host_lower)
        if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local:
            return False
        return False  # Reject direct IPs altogether for Instagram CDN
    except ValueError:
        pass  # Not an IP address, proceed with domain validation

    return any(host_lower == d or host_lower.endswith(d) for d in ALLOWED_MEDIA_DOMAINS)


@router.get("/media/proxy")
def media_proxy(
    u: str = Query(..., description="Target Instagram image URL"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Safe proxy and disk-cache for Instagram CDN images."""
    parsed = urlparse(u)
    if not parsed.scheme or not parsed.netloc:
        raise MediaForbiddenHostException(parsed.netloc or "unknown")

    host = parsed.netloc.split(":")[0]
    if not is_allowed_host(host):
        raise MediaForbiddenHostException(host)

    # Compute URL hash for disk caching
    url_hash = hashlib.sha256(u.encode("utf-8")).hexdigest()
    cache_dir = Path(settings.MEDIA_CACHE_DIR)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{url_hash}.bin"

    counter_repo = CounterRepository(db, settings)
    asset = counter_repo.get_media_asset(url_hash)

    if cache_file.exists() and asset:
        return FileResponse(
            path=str(cache_file),
            media_type=asset.content_type,
            headers={
                "Cache-Control": "public, max-age=604800, immutable",
                "X-Proxy-Cache": "HIT",
            },
        )

    # In testing, demo mode, or when offline, serve placeholder directly
    if settings.APP_ENV == "testing" or settings.DEMO_MODE:
        return Response(
            content=PLACEHOLDER_SVG,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    # Live fetching (only runs in live production if upstream allows)
    try:
        import urllib.request

        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            content_type = resp.headers.get("Content-Type", "image/jpeg")
            data = resp.read()

        if len(data) > settings.MEDIA_MAX_BYTES:
            raise MediaTooLargeException(size=len(data), max_bytes=settings.MEDIA_MAX_BYTES)

        with open(cache_file, "wb") as f:
            f.write(data)

        counter_repo.create_media_asset(
            url_hash=url_hash,
            file_path=str(cache_file),
            content_type=content_type,
            bytes_count=len(data),
        )

        return Response(
            content=data,
            media_type=content_type,
            headers={
                "Cache-Control": "public, max-age=604800, immutable",
                "X-Proxy-Cache": "MISS",
            },
        )
    except MediaTooLargeException:
        raise
    except Exception:
        # On upstream network failure, return graceful placeholder with 200 OK (API §7)
        return Response(
            content=PLACEHOLDER_SVG,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=300"},
        )
