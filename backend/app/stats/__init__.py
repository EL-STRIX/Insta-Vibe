"""Statistics, scoring, and archetype exports (TRD §8, AI Analysis §3)."""

from backend.app.stats.baselines import (
    SizeBand,
    calculate_baseline_category_scores,
    calculate_overall_rating,
    get_rating_label,
    get_size_band,
)
from backend.app.stats.derived import (
    process_module_analytics,
    process_module_collaboration,
    process_module_external_links,
    process_module_hashtags,
    process_module_history,
    process_module_likes,
    process_module_locations,
    process_module_mentions,
)
from backend.app.stats.dossier import (
    build_analyst_dossier,
    build_writer_digest,
    compute_profile_facts,
)
from backend.app.stats.metrics import (
    clamp,
    cv,
    mean,
    median,
    norm,
    stdev,
    weighted_sum,
)
from backend.app.stats.persistence import (
    save_all_statistics,
    save_statistic,
)
from backend.app.stats.scoring import (
    ARCHETYPE_REGISTRY,
    ArchetypeInfo,
    RadarScores,
    calculate_radar_axes,
    calculate_vibe_score,
    determine_archetype,
)

__all__ = [
    "ARCHETYPE_REGISTRY",
    "ArchetypeInfo",
    "RadarScores",
    "SizeBand",
    "build_analyst_dossier",
    "build_writer_digest",
    "calculate_baseline_category_scores",
    "calculate_overall_rating",
    "calculate_radar_axes",
    "calculate_vibe_score",
    "clamp",
    "compute_profile_facts",
    "cv",
    "determine_archetype",
    "get_rating_label",
    "get_size_band",
    "mean",
    "median",
    "norm",
    "process_module_analytics",
    "process_module_collaboration",
    "process_module_external_links",
    "process_module_hashtags",
    "process_module_history",
    "process_module_likes",
    "process_module_locations",
    "process_module_mentions",
    "save_all_statistics",
    "save_statistic",
    "stdev",
    "weighted_sum",
]
