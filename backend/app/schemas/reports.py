"""Pydantic schemas for Report creation, versioning, and payloads (API §4.4, §5)."""

from pydantic import BaseModel, Field

from backend.app.core.constants import Tone


class CreateReportRequest(BaseModel):
    tone: Tone = Field(default=Tone.MEDIUM, description="Requested report tone")


class ReportVersionSummary(BaseModel):
    version: int
    tone: str
    state: str
    created_at: str
    model: str | None = None
    fallback: bool = False


class ArchetypeData(BaseModel):
    key: str
    name: str
    tagline: str
    alt_taglines: list[str] = Field(default_factory=list)
    aura: str


class ProfileTypeData(BaseModel):
    label: str
    niche: str | None = None
    confidence: str = "medium"


class TextWithEvidence(BaseModel):
    text: str
    evidence: list[str] = Field(default_factory=list)
    is_estimate: bool | None = None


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
    fallback: bool = False
    created_at: str
    prompt_version: int = 2
    schema_version: int = 2


class ReportData(BaseModel):
    version: int
    tone: str
    state: str
    archetype: ArchetypeData
    profile_type: ProfileTypeData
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
