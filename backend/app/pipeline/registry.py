"""InstaVibe Module Registry (PRD §8, API §9, Database §4.4).

Defines all 22 data modules, classification, implementation phase, and initialization helpers.
"""

from dataclasses import dataclass

from backend.app.core.constants import ModuleClass, ModuleStatus
from backend.app.db.models.module_result import ModuleResult


@dataclass(frozen=True)
class ModuleDefinition:
    key: str
    number: int
    module_class: ModuleClass
    phase: str  # MVP, Later, Never
    vibe_section: str
    description: str


# All 22 modules defined in API §9
MODULE_REGISTRY: list[ModuleDefinition] = [
    ModuleDefinition(
        key="profile",
        number=1,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="identity",
        description="Username, name, bio, avatar, counts, privacy, verified status",
    ),
    ModuleDefinition(
        key="followers",
        number=2,
        module_class=ModuleClass.CONDITIONAL,
        phase="Later",
        vibe_section="numbers",
        description="Needs login; never promise full lists",
    ),
    ModuleDefinition(
        key="following",
        number=3,
        module_class=ModuleClass.CONDITIONAL,
        phase="Later",
        vibe_section="numbers",
        description="Needs login; not collected in MVP",
    ),
    ModuleDefinition(
        key="posts",
        number=4,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="content",
        description="Shortcode, caption, timestamp, type, counts, hashtags, mentions, location",
    ),
    ModuleDefinition(
        key="reels",
        number=5,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="content",
        description="Stored once with posts as post_type='reel'",
    ),
    ModuleDefinition(
        key="comments",
        number=6,
        module_class=ModuleClass.LIMITED,
        phase="MVP",
        vibe_section="audience",
        description="Few posts, few comments; replies only when exposed",
    ),
    ModuleDefinition(
        key="likes",
        number=7,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="engagement",
        description="Counts only; hidden counts treated as null; no liker identities",
    ),
    ModuleDefinition(
        key="stories",
        number=8,
        module_class=ModuleClass.CONDITIONAL,
        phase="Later",
        vibe_section="content",
        description="Needs login; expired stories unrecoverable",
    ),
    ModuleDefinition(
        key="highlights",
        number=9,
        module_class=ModuleClass.CONDITIONAL,
        phase="Later",
        vibe_section="content",
        description="Needs login; max 10 highlights when enabled",
    ),
    ModuleDefinition(
        key="tagged-posts",
        number=10,
        module_class=ModuleClass.LIMITED,
        phase="MVP",
        vibe_section="network",
        description="Attempted, never required; public only",
    ),
    ModuleDefinition(
        key="mentions",
        number=11,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="network",
        description="Derived from captions, bio, and comments",
    ),
    ModuleDefinition(
        key="reposts",
        number=12,
        module_class=ModuleClass.UNSUPPORTED,
        phase="Never",
        vibe_section="network",
        description="No reliable source; never show counts or identities",
    ),
    ModuleDefinition(
        key="live",
        number=13,
        module_class=ModuleClass.UNSUPPORTED,
        phase="Never",
        vibe_section="content",
        description="No live archives or viewers",
    ),
    ModuleDefinition(
        key="locations",
        number=14,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="places",
        description="Post location metadata; no GPS inference",
    ),
    ModuleDefinition(
        key="hashtags",
        number=15,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="text",
        description="Hashtags extracted from collected captions",
    ),
    ModuleDefinition(
        key="audio",
        number=16,
        module_class=ModuleClass.LIMITED,
        phase="Later",
        vibe_section="audio",
        description="Reel audio metadata; attribution not guaranteed",
    ),
    ModuleDefinition(
        key="collaboration",
        number=17,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="commercial",
        description="Exposed sponsor and co-author fields only",
    ),
    ModuleDefinition(
        key="broadcast-channels",
        number=18,
        module_class=ModuleClass.UNSUPPORTED,
        phase="Never",
        vibe_section="network",
        description="No membership or messages",
    ),
    ModuleDefinition(
        key="fundraisers",
        number=19,
        module_class=ModuleClass.UNSUPPORTED,
        phase="Never",
        vibe_section="commercial",
        description="Unsupported; never infer donations from captions",
    ),
    ModuleDefinition(
        key="external-links",
        number=20,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="identity",
        description="External URLs listed on profile",
    ),
    ModuleDefinition(
        key="analytics",
        number=21,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="metrics",
        description="Estimates from public counters, not official Instagram Insights",
    ),
    ModuleDefinition(
        key="history",
        number=22,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="history",
        description="Snapshots comparison across scans; starts at first scan",
    ),
]

REGISTRY_BY_KEY: dict[str, ModuleDefinition] = {m.key: m for m in MODULE_REGISTRY}

MODULE_NAMES: dict[str, str] = {
    "profile": "Profile Identity",
    "followers": "Follower Network",
    "following": "Following Network",
    "posts": "Posts & Grid Media",
    "reels": "Reels & Video Media",
    "comments": "Audience Comments",
    "likes": "Post Likes & Reach",
    "stories": "Active Stories",
    "highlights": "Story Highlights",
    "tagged-posts": "Tagged Posts",
    "mentions": "Account Mentions",
    "reposts": "Shared Reposts",
    "live": "Live Streams",
    "locations": "Geo Locations",
    "hashtags": "Hashtags & Trends",
    "audio": "Reel Audio Tracks",
    "collaboration": "Brand Collaborations",
    "broadcast-channels": "Broadcast Channels",
    "fundraisers": "Fundraisers",
    "external-links": "External & Bio Links",
    "analytics": "Performance Analytics",
    "history": "Scan History",
}


def create_initial_module_results(collection_id: int) -> list[ModuleResult]:
    """Create the 22 initial ModuleResult rows for a newly created collection.

    Every module always gets a status row (API §9, Database §4.4).
    """
    results: list[ModuleResult] = []
    for mod in MODULE_REGISTRY:
        if mod.module_class == ModuleClass.UNSUPPORTED:
            init_status = ModuleStatus.UNSUPPORTED
            msg = "No reliable public source exists"
        elif mod.phase == "Later":
            init_status = ModuleStatus.SKIPPED
            msg = f"{mod.key.capitalize()} not collected in this version"
        else:
            init_status = ModuleStatus.PENDING
            msg = None

        result = ModuleResult(
            collection_id=collection_id,
            module_key=mod.key,
            module_number=mod.number,
            module_class=mod.module_class.value,
            status=init_status.value,
            records_collected=0,
            sampling=None,
            data=None,
            message=msg,
            error_code=None,
        )
        results.append(result)

    return results
