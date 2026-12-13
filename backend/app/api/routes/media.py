"""Media proxy route for Instagram CDN images with disk cache and SSRF protection (API §7, TRD §9, Security §3)."""

import hashlib
import ipaddress
import logging
import os
import socket
import tempfile
import urllib.parse
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db
from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import (
    MediaForbiddenHostException,
    MediaTooLargeException,
)
from backend.app.core.limiter import limiter
from backend.app.db.repositories.counter_repository import CounterRepository

router = APIRouter(tags=["Media Proxy"])
logger = logging.getLogger(__name__)

# Allowed Instagram CDN host domains (TRD §9, Security §3)
ALLOWED_MEDIA_DOMAINS = (
    ".cdninstagram.com",
    ".fbcdn.net",
    ".instagram.com",
    "cdninstagram.com",
    "fbcdn.net",
    "instagram.com",
)

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}

PLACEHOLDER_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="150" height="150" viewBox="0 0 150 150">'
    b'<rect width="100%" height="100%" fill="#262626"/>'
    b'<text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" '
    b'fill="#8e8e8e" font-family="sans-serif" font-size="14">No Image</text>'
    b"</svg>"
)


def is_private_ip(ip_str: str) -> bool:
    """Check if an IP string is private, loopback, link-local, or reserved."""
    try:
        ip = ipaddress.ip_address(ip_str)
        return bool(
            ip.is_private
            or ip.is_loopback
            or ip.is_reserved
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_unspecified
        )
    except ValueError:
        return False


def is_allowed_host(host: str) -> bool:
    """Verify host domain is in the allowed Instagram CDN list and does not resolve to private IP."""
    if not host:
        return False

    host_lower = host.lower()

    # Reject if direct IP
    try:
        ipaddress.ip_address(host_lower)
        return False  # Reject direct IPs for Instagram CDN
    except ValueError:
        pass  # Host is domain name

    domain_allowed = any(host_lower == d or host_lower.endswith(d) for d in ALLOWED_MEDIA_DOMAINS)
    if not domain_allowed:
        return False

    # SSRF protection: resolve hostname to ensure it doesn't resolve to private/loopback IP
    try:
        resolved_ips = socket.getaddrinfo(host_lower, None)
        for entry in resolved_ips:
            ip_str = entry[4][0]
            if is_private_ip(ip_str):
                return False
    except (socket.gaierror, OSError):
        # Could not resolve; allow domain checks to fail or reject
        pass

    return True


@router.get("/media/proxy")
@limiter.limit("60/minute")
def media_proxy(
    request: Request,
    u: str = Query(..., description="Target Instagram image URL"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Safe proxy and disk-cache for Instagram CDN images with strict SSRF protections."""
    # If the URL query string has 'u=', recover the full target URL in case query parameters
    # were split across '&' characters (such as Instagram CDN signature tokens)
    raw_query = request.url.query
    if "u=http" in raw_query:
        parts = raw_query.split("u=", 1)
        raw_u = parts[1]
        unquoted = urllib.parse.unquote(raw_u)
        if unquoted.startswith(("http://", "https://")):
            u = unquoted

    parsed = urlparse(u)
    if not parsed.scheme or not parsed.netloc:
        raise MediaForbiddenHostException(parsed.netloc or "unknown")

    # Only http and https schemes are permitted
    if parsed.scheme.lower() not in ("http", "https"):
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

    if cache_file.exists():
        media_type = asset.content_type if asset else "image/jpeg"
        return FileResponse(
            path=str(cache_file),
            media_type=media_type,
            headers={
                "Cache-Control": "public, max-age=604800, immutable",
                "X-Proxy-Cache": "HIT",
            },
        )

    # In testing with mock image requests, serve fallback SVG
    if settings.APP_ENV == "testing" and "test_mock_fetch" not in u:
        return Response(
            content=PLACEHOLDER_SVG,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    # Live or mock-tested fetching with HTTPX, streaming size limit, and SSRF redirect handling
    try:
        data: bytes | None = None
        content_type = "image/jpeg"

        def _read_bounded_stream(
            client: httpx.Client, target_url: str
        ) -> tuple[int, str, str | None, bytes]:
            with client.stream("GET", target_url) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    return resp.status_code, "", resp.headers.get("location"), b""
                if resp.status_code != 200:
                    return resp.status_code, "", None, b""
                ctype = resp.headers.get("Content-Type", "image/jpeg").split(";")[0].strip().lower()
                if ctype not in ALLOWED_CONTENT_TYPES:
                    return 415, ctype, None, b""
                raw_len = resp.headers.get("Content-Length")
                if raw_len and raw_len.isdigit() and int(raw_len) > settings.MEDIA_MAX_BYTES:
                    raise MediaTooLargeException(
                        size=int(raw_len), max_bytes=settings.MEDIA_MAX_BYTES
                    )
                chunks: list[bytes] = []
                total = 0
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > settings.MEDIA_MAX_BYTES:
                        raise MediaTooLargeException(size=total, max_bytes=settings.MEDIA_MAX_BYTES)
                    chunks.append(chunk)
                return resp.status_code, ctype, None, b"".join(chunks)

        # Use HTTPX client without automatic cross-host redirects
        with httpx.Client(
            follow_redirects=False,
            timeout=10.0,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
        ) as client:
            status_code, content_type, redirect_url, data = _read_bounded_stream(client, u)

            if status_code in (301, 302, 303, 307, 308):
                if not redirect_url:
                    return Response(
                        content=PLACEHOLDER_SVG,
                        media_type="image/svg+xml",
                        headers={"Cache-Control": "public, max-age=300"},
                    )
                redirect_parsed = urlparse(redirect_url)
                redirect_host = (redirect_parsed.netloc or "").split(":")[0]
                if not is_allowed_host(redirect_host):
                    raise MediaForbiddenHostException(redirect_host)
                status_code, content_type, _, data = _read_bounded_stream(client, redirect_url)

            if status_code != 200 or data is None:
                return Response(
                    content=PLACEHOLDER_SVG,
                    media_type="image/svg+xml",
                    headers={"Cache-Control": "public, max-age=300"},
                )

        # Write atomically to disk cache and commit metadata to database
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=cache_dir, suffix=".tmp", delete=False) as tmp:
                tmp.write(data)
                tmp_path = tmp.name
            os.replace(tmp_path, cache_file)
            tmp_path = None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

        counter_repo.create_media_asset(
            url_hash=url_hash,
            file_path=str(cache_file),
            content_type=content_type,
            bytes_count=len(data),
        )
        db.commit()

        return Response(
            content=data,
            media_type=content_type,
            headers={
                "Cache-Control": "public, max-age=604800, immutable",
                "X-Proxy-Cache": "MISS",
            },
        )
    except (MediaForbiddenHostException, MediaTooLargeException):
        raise
    except Exception as e:
        logger.warning("Media proxy fetch error for %s: %s", u[:60] if u else "empty", e)
        # Graceful placeholder fallback on network errors
        return Response(
            content=PLACEHOLDER_SVG,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=300"},
        )
