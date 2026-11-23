"""Pydantic schemas for Analysis, Report, Review, and Stage outputs (AI Analysis §6)."""

from typing import Any

from pydantic import BaseModel, Field


# =============================================================================
# Common building blocks
# =============================================================================
class TextWithEvidence(BaseModel):
    text: str
    evidence: list[str] = Field(default_factory=list)
    is_estimate: bool | None = None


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
    summary: str
    generic_share: str = "medium"  # high, medium, low
    evidence: list[str] = Field(default_factory=list)


class EngagementReview(BaseModel):
    vs_size_band: str = "typical"  # above, typical, below
    notes: list[str] = Field(default_factory=list)
    is_estimate: bool = True
    evidence: list[str] = Field(default_factory=list)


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
    name: str
    tagline: str
    alt_taglines: list[str] = Field(default_factory=list)
    aura: str = "dusk-violet"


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
    why: str
    xp: int = 50


class RadarScores(BaseModel):
    main_character: int
    chaos: int
    aesthetic: int
    consistency: int
    hype: int
    mystery: int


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
    basis: str
    enough_data: bool = True


class HashtagStrategySection(BaseModel):
    keep: list[str] = Field(default_factory=list)
    drop: list[str] = Field(default_factory=list)
    try_: list[str] = Field(default_factory=list, alias="try")
    ideal_count: str = "5-8 targeted tags per post"


class CaptionTip(BaseModel):
    tip: str
    why: str


class ContentIdea(BaseModel):
    idea: str
    why: str


class BioRewriteSection(BaseModel):
    current: str
    suggested: list[str] = Field(default_factory=list)
    why: str


class ImprovementPlan(BaseModel):
    quick_wins: list[QuickWinItem] = Field(default_factory=list)
    thirty_day_plan: list[WeekPlanItem] = Field(default_factory=list)
    posting_times: PostingTimesSection
    hashtag_strategy: HashtagStrategySection
    caption_tips: list[CaptionTip] = Field(default_factory=list)
    content_ideas: list[ContentIdea] = Field(default_factory=list)
    bio_rewrite: BioRewriteSection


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
