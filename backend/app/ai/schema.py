"""Pydantic schemas for Analysis, Report, Review, and Stage outputs (AI Analysis §6)."""

from typing import Any

from pydantic import BaseModel, Field, model_validator


# =============================================================================
# Common building blocks
# =============================================================================
class TextWithEvidence(BaseModel):
    text: str
    evidence: list[str] = Field(default_factory=list)
    is_estimate: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def normalize_text_or_dict(cls, data: Any) -> Any:
        if isinstance(data, str):
            return {"text": data, "evidence": []}
        if isinstance(data, dict):
            if "text" not in data:
                for alt in ("line", "quote", "finding", "value", "content", "note", "summary"):
                    if alt in data:
                        data["text"] = str(data[alt])
                        break
                if "text" not in data:
                    data["text"] = str(data)
            return data
        return data


class ScoreAdjustment(BaseModel):
    category: str
    delta: int = Field(..., ge=-15, le=15, description="Adjustment within [-15, +15]")
    reason: str
    evidence: list[str] = Field(default_factory=list)


# =============================================================================
# Pass 1: Analysis Schema (AI Analysis §6.2)
# =============================================================================
class ProfileTypeAnalysis(BaseModel):
    label: str
    confidence: str = "medium"  # high, medium, low
    evidence: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_confidence(cls, data: Any) -> Any:
        if isinstance(data, dict):
            c = data.get("confidence")
            if isinstance(c, (int, float)):
                data["confidence"] = (
                    "high" if c >= 0.7 or c >= 70 else ("low" if c < 0.4 else "medium")
                )
            elif isinstance(c, list):
                data["confidence"] = "medium"
        return data


class NicheAnalysis(BaseModel):
    primary: str
    secondary: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)


class AudienceAnalysis(BaseModel):
    summary: str
    interaction_quality: str = "medium"  # high, medium, low
    evidence: list[str] = Field(default_factory=list)


class ContentTheme(BaseModel):
    name: str
    weight: str = "medium"  # high, medium, low
    evidence: list[str] = Field(default_factory=list)


class ContentAnalysis(BaseModel):
    themes: list[ContentTheme] = Field(default_factory=list)
    caption_style: str
    formats: str
    best_pattern: str
    weak_pattern: str


class BrandingAnalysis(BaseModel):
    identity: str
    coherence: str = "medium"  # high, medium, low
    evidence: list[str] = Field(default_factory=list)


class BioReview(BaseModel):
    clarity: str
    has_call_to_action: bool = False
    issues: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)


class HashtagReview(BaseModel):
    summary: str = ""
    generic_share: str = "medium"  # high, medium, low
    evidence: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "summary" not in data and "strategy" in data:
                data["summary"] = str(data["strategy"])
            elif "summary" not in data:
                data["summary"] = "Standard hashtag usage"
        return data


class EngagementReview(BaseModel):
    vs_size_band: str = "typical"  # above, typical, below
    notes: list[str] = Field(default_factory=list)
    is_estimate: bool = True
    evidence: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_notes(cls, data: Any) -> Any:
        if isinstance(data, dict):
            n = data.get("notes")
            if isinstance(n, str):
                data["notes"] = [n]
        return data


class Analysis(BaseModel):
    profile_type: ProfileTypeAnalysis
    niche: NicheAnalysis
    audience: AudienceAnalysis
    content: ContentAnalysis
    branding: BrandingAnalysis
    bio_review: BioReview
    hashtag_review: HashtagReview
    engagement_review: EngagementReview
    strengths: list[TextWithEvidence] = Field(default_factory=list)
    weaknesses: list[TextWithEvidence] = Field(default_factory=list)
    score_adjustments: list[ScoreAdjustment] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


# =============================================================================
# Pass 2: Report Schema (AI Analysis §6)
# =============================================================================
class ArchetypeReport(BaseModel):
    key: str
    name: str = ""
    tagline: str = ""
    alt_taglines: list[str] = Field(default_factory=list)
    aura: str = "dusk-violet"

    @model_validator(mode="before")
    @classmethod
    def normalize_archetype(cls, data: Any) -> Any:
        if isinstance(data, str):
            from backend.app.stats.scoring import ARCHETYPE_REGISTRY

            info = ARCHETYPE_REGISTRY.get(data, ARCHETYPE_REGISTRY["the_main_character"])
            return {
                "key": info.key,
                "name": info.name,
                "tagline": info.tagline,
                "alt_taglines": [],
                "aura": "dusk-violet",
            }
        if isinstance(data, dict):
            from backend.app.stats.scoring import ARCHETYPE_REGISTRY

            key = data.get("key") or "the_main_character"
            info = ARCHETYPE_REGISTRY.get(key, ARCHETYPE_REGISTRY["the_main_character"])
            if not data.get("name"):
                data["name"] = info.name
            if not data.get("tagline"):
                data["tagline"] = info.tagline
            if "alt_taglines" not in data:
                data["alt_taglines"] = []
            if "aura" not in data:
                data["aura"] = "dusk-violet"
        return data


class ProfileTypeReport(BaseModel):
    label: str
    niche: str | None = None
    confidence: str = "medium"


class StoryItem(BaseModel):
    topic: str
    headline: str
    text: str
    chips: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)


class QuestItem(BaseModel):
    title: str
    why: str = "Level up your profile vibe."
    xp: int = 50

    @model_validator(mode="before")
    @classmethod
    def normalize_quest(cls, data: Any) -> Any:
        if isinstance(data, str):
            return {"title": data, "why": "Level up your profile vibe.", "xp": 50}
        if isinstance(data, dict):
            if "title" not in data:
                for alt in ("quest", "name", "action", "task"):
                    if alt in data:
                        data["title"] = str(data[alt])
                        break
                if "title" not in data:
                    data["title"] = "Profile Quest"
            if "why" not in data or not data["why"]:
                data["why"] = "Level up your profile vibe."
        return data


class RadarScores(BaseModel):
    main_character: int = 50
    chaos: int = 50
    aesthetic: int = 50
    consistency: int = 50
    hype: int = 50
    mystery: int = 50

    @model_validator(mode="before")
    @classmethod
    def round_scores(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for k in ("main_character", "chaos", "aesthetic", "consistency", "hype", "mystery"):
                val = data.get(k, 50)
                if isinstance(val, (int, float)):
                    data[k] = int(round(val))
                elif isinstance(val, str) and val.isdigit():
                    data[k] = int(val)
                else:
                    data[k] = 50
        return data


class ReportMeta(BaseModel):
    provider: str = "groq"
    model: str | None = None
    prompt_version: int = 2
    schema_version: int = 2
    fallback: bool = False
    analysis_from_python: bool = False
    created_at: str | None = None


class Report(BaseModel):
    archetype: ArchetypeReport
    profile_type: ProfileTypeReport
    vibe_score: int
    tldr: str
    full_summary: str
    profile_story: list[StoryItem] = Field(default_factory=list)
    roast_lines: list[TextWithEvidence] = Field(default_factory=list)
    radar: RadarScores
    red_flags: list[TextWithEvidence] = Field(default_factory=list)
    green_flags: list[TextWithEvidence] = Field(default_factory=list)
    plot_twist: TextWithEvidence
    key_findings: list[TextWithEvidence] = Field(default_factory=list)
    engagement_notes: list[TextWithEvidence] = Field(default_factory=list)
    quests: list[QuestItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    topics_covered: list[str] = Field(default_factory=list)
    meta: ReportMeta

    @model_validator(mode="before")
    @classmethod
    def normalize_report_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Normalise roast lines count to 3-5 with diverse, non-repeating fallbacks
            roasts = data.get("roast_lines") or []
            if isinstance(roasts, list):
                fallback_phrases = [
                    "Ghost mode is lowkey your natural aesthetic.",
                    "Dropping posts like an eclipse: rare, precious, and mysterious.",
                    "Your aesthetic speaks louder than your captions ever could.",
                    "Your photo dumps have cinematic energy with zero explanation.",
                    "Leaving everyone guessing is your primary content strategy.",
                ]
                idx = 0
                existing_texts = {r.get("text") for r in roasts if isinstance(r, dict)}
                while len(roasts) < 3:
                    cand = fallback_phrases[idx % len(fallback_phrases)]
                    idx += 1
                    if cand not in existing_texts:
                        roasts.append({"text": cand, "evidence": ["metric:general"]})
                        existing_texts.add(cand)
                if len(roasts) > 5:
                    roasts = roasts[:5]
                data["roast_lines"] = roasts

            # Normalise red / green flags
            reds = data.get("red_flags") or []
            if isinstance(reds, list):
                if len(reds) == 0:
                    reds = [{"text": "Inconsistent posting pace detected.", "evidence": []}]
                elif len(reds) > 5:
                    reds = reds[:5]
                data["red_flags"] = reds

            greens = data.get("green_flags") or []
            if isinstance(greens, list):
                if len(greens) == 0:
                    greens = [{"text": "Consistent authentic style preserved.", "evidence": []}]
                elif len(greens) > 5:
                    greens = greens[:5]
                data["green_flags"] = greens

            # Normalise quests to exactly 3
            quests = data.get("quests") or []
            if isinstance(quests, list):
                default_quests = [
                    {"title": "Audit Captions", "why": "Enhance audience hook.", "xp": 50},
                    {"title": "Experiment with Reels", "why": "Expand organic reach.", "xp": 75},
                    {"title": "Engage Commenters", "why": "Boost community loyalty.", "xp": 100},
                ]
                while len(quests) < 3:
                    quests.append(default_quests[len(quests)])
                if len(quests) > 3:
                    quests = quests[:3]
                data["quests"] = quests

            # Normalise plot twist
            if "plot_twist" not in data or not data["plot_twist"]:
                data["plot_twist"] = {
                    "text": "A multifaceted profile with hidden depth.",
                    "evidence": [],
                }
            elif isinstance(data["plot_twist"], str):
                data["plot_twist"] = {"text": data["plot_twist"], "evidence": []}
        return data


# =============================================================================
# Profile Review Schema (AI Analysis §6.3)
# =============================================================================
class CategoryScoreItem(BaseModel):
    score: int = Field(..., ge=0, le=100)
    baseline: int = Field(..., ge=0, le=100)
    reason: str
    evidence: list[str] = Field(default_factory=list)


class ReviewRating(BaseModel):
    overall: int = Field(..., ge=0, le=100)
    label: str
    categories: dict[str, CategoryScoreItem] = Field(default_factory=dict)


class QuickWinItem(BaseModel):
    title: str
    how: str
    why: str
    impact: str = "high"  # high, medium, low
    effort: str = "low"  # low, medium, high
    evidence: list[str] = Field(default_factory=list)


class WeekPlanItem(BaseModel):
    week: int
    focus: str
    actions: list[str] = Field(default_factory=list)


class PostingTimesSection(BaseModel):
    best_hours: list[str] = Field(default_factory=list)
    best_days: list[str] = Field(default_factory=list)
    basis: str = "Audience engagement analysis"
    enough_data: bool = True


class HashtagStrategySection(BaseModel):
    keep: list[str] = Field(default_factory=list)
    drop: list[str] = Field(default_factory=list)
    try_: list[str] = Field(default_factory=list, alias="try")
    ideal_count: str = "5-8 targeted tags per post"


class CaptionTip(BaseModel):
    tip: str
    why: str = "Improve hook rate."


class ContentIdea(BaseModel):
    idea: str
    why: str = "Engage target demographic."


class BioRewriteSection(BaseModel):
    current: str = ""
    suggested: list[str] = Field(default_factory=list)
    why: str = "Clarify value proposition."


class ImprovementPlan(BaseModel):
    quick_wins: list[QuickWinItem] = Field(default_factory=list)
    thirty_day_plan: list[WeekPlanItem] = Field(default_factory=list)
    posting_times: PostingTimesSection = Field(default_factory=PostingTimesSection)
    hashtag_strategy: HashtagStrategySection = Field(default_factory=HashtagStrategySection)
    caption_tips: list[CaptionTip] = Field(default_factory=list)
    content_ideas: list[ContentIdea] = Field(default_factory=list)
    bio_rewrite: BioRewriteSection = Field(default_factory=BioRewriteSection)

    @model_validator(mode="before")
    @classmethod
    def normalize_plan(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Ensure quick wins has 3-5 items
            qw = data.get("quick_wins") or []
            if isinstance(qw, list):
                defaults = [
                    {
                        "title": "Optimize Bio Hook",
                        "how": "State your clear niche.",
                        "why": "Improve visitor conversion.",
                        "evidence": [],
                    },
                    {
                        "title": "Refine Posting Cadence",
                        "how": "Stick to a 3-day rhythm.",
                        "why": "Build predictability.",
                        "evidence": [],
                    },
                    {
                        "title": "Trim Overused Tags",
                        "how": "Drop generic hashtags.",
                        "why": "Increase discovery quality.",
                        "evidence": [],
                    },
                ]
                while len(qw) < 3:
                    qw.append(defaults[len(qw)])
                if len(qw) > 5:
                    qw = qw[:5]
                data["quick_wins"] = qw
            if "posting_times" not in data or not isinstance(data["posting_times"], dict):
                data["posting_times"] = {
                    "best_hours": ["18:00-21:00"],
                    "best_days": ["Wednesday", "Saturday"],
                    "basis": "Peak engagement analysis",
                    "enough_data": True,
                }
            if "hashtag_strategy" not in data or not isinstance(data["hashtag_strategy"], dict):
                data["hashtag_strategy"] = {
                    "keep": [],
                    "drop": [],
                    "try": [],
                    "ideal_count": "5-8 targeted tags per post",
                }
            if "bio_rewrite" not in data or not isinstance(data["bio_rewrite"], dict):
                data["bio_rewrite"] = {
                    "current": "",
                    "suggested": ["Creator & Storyteller | Exploring authentic moments"],
                    "why": "Enhance clarity and hook.",
                }
        return data


class Review(BaseModel):
    profile_type: dict[str, Any]
    niche: dict[str, Any]
    rating: ReviewRating
    summary: str
    strengths: list[TextWithEvidence] = Field(default_factory=list)
    weaknesses: list[TextWithEvidence] = Field(default_factory=list)
    improvement_plan: ImprovementPlan
    limitations: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def normalize_review(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # If the LLM returned plan fields at root level, move them inside improvement_plan
            if "improvement_plan" not in data or not isinstance(data.get("improvement_plan"), dict):
                plan = {}
                for k in (
                    "quick_wins",
                    "thirty_day_plan",
                    "posting_times",
                    "hashtag_strategy",
                    "caption_tips",
                    "content_ideas",
                    "bio_rewrite",
                ):
                    if k in data:
                        plan[k] = data[k]
                data["improvement_plan"] = plan
            if not data.get("summary"):
                data["summary"] = (
                    "Profile displays strong visual consistency and notable growth opportunities."
                )
        return data


# =============================================================================
# Full Scan Batch Notes Schema
# =============================================================================
class BatchNotes(BaseModel):
    batch_no: int = 0
    themes: list[str] = Field(default_factory=list)
    caption_patterns: str = ""
    standout_posts: list[str] = Field(default_factory=list)
    weak_posts: list[str] = Field(default_factory=list)
    notes: str = ""
