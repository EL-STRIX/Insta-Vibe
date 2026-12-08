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


# All 12 public & derived modules (zero-login, 100% extractable from public profiles)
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
        key="posts",
        number=2,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="content",
        description="Shortcode, caption, timestamp, type, counts, hashtags, mentions, location",
    ),
    ModuleDefinition(
        key="reels",
        number=3,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="content",
        description="Stored once with posts as post_type='reel'",
    ),
    ModuleDefinition(
        key="likes",
        number=4,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="engagement",
        description="Counts only; hidden counts treated as null; no liker identities",
    ),
    ModuleDefinition(
        key="mentions",
        number=5,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="network",
        description="Derived from captions and bio",
    ),
    ModuleDefinition(
        key="locations",
        number=6,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="places",
        description="Post location metadata; no GPS inference",
    ),
    ModuleDefinition(
        key="hashtags",
        number=7,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="text",
        description="Hashtags extracted from collected captions",
    ),
    ModuleDefinition(
        key="audio",
        number=8,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="audio",
        description="Reel and video audio metadata derived from collected posts",
    ),
    ModuleDefinition(
        key="collaboration",
        number=9,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="commercial",
        description="Exposed sponsor and co-author fields only",
    ),
    ModuleDefinition(
        key="external-links",
        number=10,
        module_class=ModuleClass.DIRECT,
        phase="MVP",
        vibe_section="identity",
        description="External URLs listed on profile",
    ),
    ModuleDefinition(
        key="analytics",
        number=11,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="metrics",
        description="Estimates from public counters, not official Instagram Insights",
    ),
    ModuleDefinition(
        key="history",
        number=12,
        module_class=ModuleClass.DERIVED,
        phase="MVP",
        vibe_section="history",
        description="Snapshots comparison across scans; starts at first scan",
    ),
]

REGISTRY_BY_KEY: dict[str, ModuleDefinition] = {m.key: m for m in MODULE_REGISTRY}

MODULE_NAMES: dict[str, str] = {
    "profile": "Profile Identity",
    "posts": "Posts & Grid Media",
    "reels": "Reels & Video Media",
    "likes": "Post Likes & Reach",
    "mentions": "Account Mentions",
    "locations": "Geo Locations",
    "hashtags": "Hashtags & Trends",
    "audio": "Reel Audio Tracks",
    "collaboration": "Brand Collaborations",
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
