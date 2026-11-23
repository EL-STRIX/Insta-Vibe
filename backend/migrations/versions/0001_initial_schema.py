"""Initial MVP schema creation.

Revision ID: 0001
Revises: None
Create Date: 2026-11-24 02:00:00.000000

Aligned with Database Design v2.1.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE_KWARGS = {
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_unicode_ci",
    "mysql_engine": "InnoDB",
}

TinyInt = sa.SmallInteger().with_variant(mysql.TINYINT(), "mysql")
DateTime6 = sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")
BigIntPk = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    # 1. profiles
    op.create_table(
        "profiles",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("username", sa.VARCHAR(length=40), nullable=False),
        sa.Column("profile_url", sa.VARCHAR(length=300), nullable=True),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.Column("updated_at", DateTime6, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username", name="uq_profiles_username"),
        **TABLE_KWARGS,
    )

    # 2. collections
    op.create_table(
        "collections",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("profile_id", sa.BIGINT(), nullable=False),
        sa.Column("mode", sa.VARCHAR(length=10), nullable=False),
        sa.Column("provider", sa.VARCHAR(length=30), nullable=False),
        sa.Column("provider_version", sa.VARCHAR(length=30), nullable=True),
        sa.Column("status", sa.VARCHAR(length=10), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("started_at", DateTime6, nullable=True),
        sa.Column("completed_at", DateTime6, nullable=True),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.Column("expires_at", DateTime6, nullable=False),
        sa.Column("error_code", sa.VARCHAR(length=40), nullable=True),
        sa.Column("error_summary", sa.TEXT(), nullable=True),
        sa.CheckConstraint("mode IN ('standard', 'deep', 'custom')", name="chk_collections_mode"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'partial', 'failed')",
            name="chk_collections_status",
        ),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABLE_KWARGS,
    )
    op.create_index(
        "idx_collections_cache_lookup", "collections", ["profile_id", "mode", "created_at"]
    )
    op.create_index("idx_collections_expires", "collections", ["expires_at"])

    # 3. profile_snapshots
    op.create_table(
        "profile_snapshots",
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("full_name", sa.VARCHAR(length=150), nullable=True),
        sa.Column("biography", sa.TEXT(), nullable=True),
        sa.Column("external_url", sa.VARCHAR(length=500), nullable=True),
        sa.Column("avatar_source_url", sa.VARCHAR(length=1000), nullable=True),
        sa.Column("follower_count", sa.BIGINT(), nullable=True),
        sa.Column("following_count", sa.BIGINT(), nullable=True),
        sa.Column("media_count", sa.BIGINT(), nullable=True),
        sa.Column("is_verified", sa.BOOLEAN(), nullable=True),
        sa.Column("is_private", sa.BOOLEAN(), nullable=True),
        sa.Column("business_category", sa.VARCHAR(length=120), nullable=True),
        sa.Column("extra", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("collection_id"),
        **TABLE_KWARGS,
    )

    # 4. module_results
    op.create_table(
        "module_results",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("module_key", sa.VARCHAR(length=40), nullable=False),
        sa.Column("module_number", TinyInt, nullable=False),
        sa.Column("module_class", sa.VARCHAR(length=15), nullable=False),
        sa.Column("status", sa.VARCHAR(length=15), nullable=False),
        sa.Column("records_collected", sa.INT(), nullable=False),
        sa.Column("sampling", sa.JSON(), nullable=True),
        sa.Column("data", sa.JSON(), nullable=True),
        sa.Column("message", sa.VARCHAR(length=300), nullable=True),
        sa.Column("error_code", sa.VARCHAR(length=40), nullable=True),
        sa.Column("started_at", DateTime6, nullable=True),
        sa.Column("completed_at", DateTime6, nullable=True),
        sa.CheckConstraint(
            "module_class IN ('direct', 'conditional', 'derived', 'limited', 'unsupported')",
            name="chk_module_results_class",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'sampled', 'partial', 'restricted', 'unsupported', 'failed', 'skipped')",
            name="chk_module_results_status",
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "module_key", name="uq_module_results_col_key"),
        **TABLE_KWARGS,
    )

    # 5. posts
    op.create_table(
        "posts",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("shortcode", sa.VARCHAR(length=40), nullable=False),
        sa.Column("post_type", sa.VARCHAR(length=15), nullable=False),
        sa.Column("caption", sa.TEXT(), nullable=True),
        sa.Column("posted_at", DateTime6, nullable=True),
        sa.Column("likes_count", sa.BIGINT(), nullable=True),
        sa.Column("comments_count", sa.BIGINT(), nullable=True),
        sa.Column("views_count", sa.BIGINT(), nullable=True),
        sa.Column("carousel_count", sa.SMALLINT(), nullable=True),
        sa.Column("location_name", sa.VARCHAR(length=200), nullable=True),
        sa.Column("hashtags", sa.JSON(), nullable=True),
        sa.Column("mentions", sa.JSON(), nullable=True),
        sa.Column("is_sponsored", sa.BOOLEAN(), nullable=True),
        sa.Column("permalink", sa.VARCHAR(length=300), nullable=True),
        sa.Column("thumbnail_source_url", sa.VARCHAR(length=1000), nullable=True),
        sa.Column("selection_group", sa.VARCHAR(length=10), nullable=True),
        sa.Column("media_metadata", sa.JSON(), nullable=True),
        sa.CheckConstraint(
            "post_type IN ('image', 'video', 'carousel', 'reel')", name="chk_posts_type"
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "shortcode", name="uq_posts_col_shortcode"),
        **TABLE_KWARGS,
    )
    op.create_index("idx_posts_collection_posted", "posts", ["collection_id", "posted_at"])

    # 6. comments
    op.create_table(
        "comments",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("post_id", sa.BIGINT(), nullable=False),
        sa.Column("external_id", sa.VARCHAR(length=60), nullable=True),
        sa.Column("text", sa.TEXT(), nullable=False),
        sa.Column("commented_at", DateTime6, nullable=True),
        sa.Column("likes_count", sa.BIGINT(), nullable=True),
        sa.Column("author_hash", sa.CHAR(length=64), nullable=True),
        sa.Column("parent_id", sa.BIGINT(), nullable=True),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["comments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "external_id", name="uq_comments_post_ext_id"),
        **TABLE_KWARGS,
    )
    op.create_index("idx_comments_post", "comments", ["post_id"])

    # 7. tagged_posts
    op.create_table(
        "tagged_posts",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("shortcode", sa.VARCHAR(length=40), nullable=False),
        sa.Column("caption", sa.TEXT(), nullable=True),
        sa.Column("posted_at", DateTime6, nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "shortcode", name="uq_tagged_col_shortcode"),
        **TABLE_KWARGS,
    )

    # 8. hashtags
    op.create_table(
        "hashtags",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("hashtag", sa.VARCHAR(length=100), nullable=False),
        sa.Column("usage_count", sa.INT(), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "hashtag", name="uq_hashtags_col_tag"),
        **TABLE_KWARGS,
    )

    # 9. external_links
    op.create_table(
        "external_links",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("url", sa.VARCHAR(length=1000), nullable=False),
        sa.Column("link_type", sa.VARCHAR(length=40), nullable=True),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABLE_KWARGS,
    )
    op.create_index("idx_ext_links_col", "external_links", ["collection_id"])

    # 10. statistics
    op.create_table(
        "statistics",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("metric_key", sa.VARCHAR(length=60), nullable=False),
        sa.Column("value", sa.DECIMAL(precision=20, scale=6), nullable=True),
        sa.Column("sample_size", sa.INT(), nullable=True),
        sa.Column("period", sa.VARCHAR(length=60), nullable=True),
        sa.Column("is_estimate", sa.BOOLEAN(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("calculated_at", DateTime6, nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "metric_key", name="uq_stats_col_key"),
        **TABLE_KWARGS,
    )

    # 11. ai_reports
    op.create_table(
        "ai_reports",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("version", sa.INT(), nullable=False),
        sa.Column("tone", sa.VARCHAR(length=10), nullable=False),
        sa.Column("state", sa.VARCHAR(length=10), nullable=False),
        sa.Column("provider", sa.VARCHAR(length=30), nullable=False),
        sa.Column("model_name", sa.VARCHAR(length=150), nullable=True),
        sa.Column("prompt_version", sa.SMALLINT(), nullable=False),
        sa.Column("schema_version", sa.SMALLINT(), nullable=False),
        sa.Column("fallback", sa.BOOLEAN(), nullable=False),
        sa.Column("repair_level", TinyInt, nullable=False),
        sa.Column("sections_from_templates", sa.JSON(), nullable=True),
        sa.Column("facts", sa.JSON(), nullable=False),
        sa.Column("report_data", sa.JSON(), nullable=True),
        sa.Column("limitations", sa.JSON(), nullable=True),
        sa.Column("token_usage", sa.JSON(), nullable=True),
        sa.Column("latency_ms", sa.INT(), nullable=True),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.CheckConstraint(
            "tone IN ('wholesome', 'medium', 'unhinged')", name="chk_ai_reports_tone"
        ),
        sa.CheckConstraint(
            "state IN ('pending', 'ready', 'fallback', 'failed')",
            name="chk_ai_reports_state",
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "version", name="uq_ai_reports_col_version"),
        **TABLE_KWARGS,
    )
    op.create_index(
        "idx_ai_reports_cache",
        "ai_reports",
        ["collection_id", "tone", "schema_version", "prompt_version", "state"],
    )

    # 12. vibes
    op.create_table(
        "vibes",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("public_id", sa.CHAR(length=36), nullable=False),
        sa.Column("device_id", sa.CHAR(length=36), nullable=False),
        sa.Column("profile_id", sa.BIGINT(), nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=True),
        sa.Column("depth", sa.VARCHAR(length=5), nullable=False),
        sa.Column("tone_requested", sa.VARCHAR(length=10), nullable=False),
        sa.Column("tone_applied", sa.VARCHAR(length=10), nullable=False),
        sa.Column("status", sa.VARCHAR(length=10), nullable=False),
        sa.Column("stage", sa.VARCHAR(length=30), nullable=True),
        sa.Column("report_state", sa.VARCHAR(length=10), nullable=False),
        sa.Column("review_state", sa.VARCHAR(length=10), nullable=False, server_default="none"),
        sa.Column("from_cache", sa.BOOLEAN(), nullable=False),
        sa.Column("error_code", sa.VARCHAR(length=40), nullable=True),
        sa.Column("error_message", sa.VARCHAR(length=300), nullable=True),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.Column("updated_at", DateTime6, nullable=False),
        sa.CheckConstraint("depth IN ('quick', 'full')", name="chk_vibes_depth"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'partial', 'failed')",
            name="chk_vibes_status",
        ),
        sa.CheckConstraint(
            "report_state IN ('pending', 'ready', 'fallback', 'failed')",
            name="chk_vibes_report_state",
        ),
        sa.CheckConstraint(
            "review_state IN ('none', 'pending', 'ready', 'fallback', 'failed')",
            name="chk_vibes_review_state",
        ),
        sa.CheckConstraint(
            "tone_requested IN ('wholesome', 'medium', 'unhinged')",
            name="chk_vibes_tone_requested",
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id", name="uq_vibes_public_id"),
        **TABLE_KWARGS,
    )
    op.create_index("idx_vibes_device_created", "vibes", ["device_id", "created_at"])
    op.create_index(
        "idx_vibes_inflight_dup", "vibes", ["device_id", "profile_id", "depth", "status"]
    )
    op.create_index("idx_vibes_glowup", "vibes", ["profile_id", "device_id", "created_at"])

    # 13. vibe_reports
    op.create_table(
        "vibe_reports",
        sa.Column("vibe_id", sa.BIGINT(), nullable=False),
        sa.Column("report_id", sa.BIGINT(), nullable=False),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.ForeignKeyConstraint(["report_id"], ["ai_reports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vibe_id"], ["vibes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("vibe_id", "report_id"),
        **TABLE_KWARGS,
    )

    # 14. analysis_stages
    op.create_table(
        "analysis_stages",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.BIGINT(), nullable=False),
        sa.Column("kind", sa.VARCHAR(length=20), nullable=False),
        sa.Column("batch_no", sa.INT(), nullable=False, server_default="0"),
        sa.Column("prompt_version", sa.SMALLINT(), nullable=False),
        sa.Column("schema_version", sa.SMALLINT(), nullable=False),
        sa.Column("input_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("output", sa.JSON(), nullable=False),
        sa.Column("fallback", sa.BOOLEAN(), nullable=False),
        sa.Column("model_name", sa.VARCHAR(length=150), nullable=True),
        sa.Column("repair_level", TinyInt, nullable=True),
        sa.Column("token_usage", sa.JSON(), nullable=True),
        sa.Column("latency_ms", sa.INT(), nullable=True),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.CheckConstraint(
            "kind IN ('batch', 'analysis', 'synthesis', 'review')",
            name="chk_analysis_stage_kind",
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "collection_id", "kind", "batch_no", "input_hash", name="uq_stage_col_kind_batch_hash"
        ),
        **TABLE_KWARGS,
    )
    op.create_index(
        "idx_analysis_stage_lookup",
        "analysis_stages",
        ["collection_id", "kind", "prompt_version", "schema_version"],
    )

    # 15. jobs
    op.create_table(
        "jobs",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("job_type", sa.VARCHAR(length=15), nullable=False),
        sa.Column("vibe_id", sa.BIGINT(), nullable=True),
        sa.Column("collection_id", sa.BIGINT(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("status", sa.VARCHAR(length=10), nullable=False),
        sa.Column("stage", sa.VARCHAR(length=30), nullable=True),
        sa.Column("attempts", TinyInt, nullable=False),
        sa.Column("max_attempts", TinyInt, nullable=False),
        sa.Column("locked_by", sa.VARCHAR(length=100), nullable=True),
        sa.Column("heartbeat_at", DateTime6, nullable=True),
        sa.Column("run_after", DateTime6, nullable=False),
        sa.Column("started_at", DateTime6, nullable=True),
        sa.Column("completed_at", DateTime6, nullable=True),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.Column("error_code", sa.VARCHAR(length=40), nullable=True),
        sa.Column("error_message", sa.TEXT(), nullable=True),
        sa.CheckConstraint(
            "job_type IN ('collection', 'ai_analysis', 'ai_review', 'purge')",
            name="chk_jobs_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'partial', 'failed')",
            name="chk_jobs_status",
        ),
        sa.ForeignKeyConstraint(["collection_id"], ["collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vibe_id"], ["vibes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        **TABLE_KWARGS,
    )
    op.create_index("idx_jobs_claim", "jobs", ["status", "run_after"])
    op.create_index("idx_jobs_recovery", "jobs", ["status", "heartbeat_at"])
    op.create_index("idx_jobs_collection_type", "jobs", ["collection_id", "job_type"])

    # 16. system_state
    op.create_table(
        "system_state",
        sa.Column("key", sa.VARCHAR(length=60), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", DateTime6, nullable=False),
        sa.PrimaryKeyConstraint("key"),
        **TABLE_KWARGS,
    )

    # 17. scan_counters
    op.create_table(
        "scan_counters",
        sa.Column("counter", sa.VARCHAR(length=6), nullable=False),
        sa.Column("scope", sa.VARCHAR(length=6), nullable=False),
        sa.Column("scope_key", sa.CHAR(length=64), nullable=False),
        sa.Column("day", sa.DATE(), nullable=False),
        sa.Column("count", sa.INT(), nullable=False),
        sa.CheckConstraint("counter IN ('scan', 'review')", name="chk_scan_counters_kind"),
        sa.CheckConstraint("scope IN ('device', 'ip')", name="chk_scan_counters_scope"),
        sa.PrimaryKeyConstraint("counter", "scope", "scope_key", "day"),
        **TABLE_KWARGS,
    )

    # 18. media_assets
    op.create_table(
        "media_assets",
        sa.Column("id", BigIntPk, autoincrement=True, nullable=False),
        sa.Column("url_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("profile_id", sa.BIGINT(), nullable=True),
        sa.Column("file_path", sa.VARCHAR(length=300), nullable=False),
        sa.Column("content_type", sa.VARCHAR(length=40), nullable=False),
        sa.Column("bytes", sa.INT(), nullable=False),
        sa.Column("created_at", DateTime6, nullable=False),
        sa.Column("last_accessed_at", DateTime6, nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url_hash", name="uq_media_assets_hash"),
        **TABLE_KWARGS,
    )


def downgrade() -> None:
    op.drop_table("media_assets")
    op.drop_table("scan_counters")
    op.drop_table("system_state")
    op.drop_table("jobs")
    op.drop_table("analysis_stages")
    op.drop_table("vibe_reports")
    op.drop_table("vibes")
    op.drop_table("ai_reports")
    op.drop_table("statistics")
    op.drop_table("external_links")
    op.drop_table("hashtags")
    op.drop_table("tagged_posts")
    op.drop_table("comments")
    op.drop_table("posts")
    op.drop_table("module_results")
    op.drop_table("profile_snapshots")
    op.drop_table("collections")
    op.drop_table("profiles")
