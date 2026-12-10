"""Tests for Feature 2: Dossier Receipts Post Strip."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.db.models.content import Post
from backend.app.db.models.vibe import Vibe
from backend.app.stats.receipts import select_receipt_posts

DEVICE_A = "11111111-1111-4111-8111-111111111111"
DEVICE_B = "22222222-2222-4222-8222-222222222222"


def test_select_receipt_posts_curates_unique_highlights():
    """select_receipt_posts picks up to 4 unique standout posts with badges."""
    assert select_receipt_posts([]) == []

    now = datetime.now(UTC)
    posts = [
        Post(
            collection_id=1,
            shortcode="TOP1",
            post_type="image",
            caption="Short",
            likes_count=500,
            comments_count=20,
            posted_at=now - timedelta(days=5),
            thumbnail_source_url="https://example.com/1.jpg",
        ),
        Post(
            collection_id=1,
            shortcode="HIDE1",
            post_type="carousel",
            caption="Quiet drop",
            likes_count=None,
            comments_count=2,
            posted_at=now - timedelta(days=3),
            thumbnail_source_url="https://example.com/2.jpg",
        ),
        Post(
            collection_id=1,
            shortcode="LONG1",
            post_type="image",
            caption="This is a much longer reflective caption about creative late night walks.",
            likes_count=50,
            comments_count=1,
            posted_at=now - timedelta(days=2),
        ),
        Post(
            collection_id=1,
            shortcode="NEW1",
            post_type="reel",
            caption="Fresh reel",
            likes_count=20,
            comments_count=0,
            posted_at=now - timedelta(hours=2),
        ),
    ]

    receipts = select_receipt_posts(posts, limit=4)
    assert len(receipts) == 4
    shortcodes = [r["shortcode"] for r in receipts]
    assert len(set(shortcodes)) == 4
    badges = {r["shortcode"]: r["badge"] for r in receipts}
    assert badges["TOP1"] == "Top Hype Drop"
    assert badges["HIDE1"] == "Hidden-Likes Mystery"
    assert badges["LONG1"] == "Caption Story"
    assert badges["NEW1"] == "Latest Drop"
    assert receipts[0]["thumbnail_url"].startswith("/api/v1/media/proxy?u=")


def test_get_vibe_receipts_endpoint(api_client: TestClient, db_session: Session):
    """GET /api/v1/vibes/{vibe_id}/receipts enforces ownership and returns curated receipts."""
    res = api_client.post(
        "/api/v1/vibes",
        headers={"X-Device-Id": DEVICE_A},
        json={"profile": "receipt_tester", "depth": "quick", "tone": "medium"},
    )
    assert res.status_code == 202
    vibe_id = res.json()["data"]["vibe_id"]

    # Wrong device -> 404
    wrong = api_client.get(
        f"/api/v1/vibes/{vibe_id}/receipts",
        headers={"X-Device-Id": DEVICE_B},
    )
    assert wrong.status_code == 404

    vibe = db_session.query(Vibe).filter(Vibe.public_id == vibe_id).one()
    now = datetime.now(UTC)
    db_session.add_all(
        [
            Post(
                collection_id=vibe.collection_id,
                shortcode="REC_A",
                post_type="reel",
                caption="Late night aesthetic reel #vibes",
                likes_count=250,
                comments_count=12,
                posted_at=now - timedelta(days=1),
                thumbnail_source_url="https://example.com/rec_a.jpg",
            ),
            Post(
                collection_id=vibe.collection_id,
                shortcode="REC_B",
                post_type="carousel",
                caption="Sunday photo dump with hidden likes",
                likes_count=None,
                comments_count=4,
                posted_at=now - timedelta(hours=3),
            ),
        ]
    )
    db_session.commit()

    ok = api_client.get(
        f"/api/v1/vibes/{vibe_id}/receipts",
        headers={"X-Device-Id": DEVICE_A},
    )
    assert ok.status_code == 200
    items = ok.json()["data"]["items"]
    assert len(items) == 2
    assert {i["shortcode"] for i in items} == {"REC_A", "REC_B"}
