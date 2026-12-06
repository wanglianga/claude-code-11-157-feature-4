"""Pydantic 请求体模型。响应主要由 serializers 显式构造 DTO，避免保密字段外泄。"""
from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    username: str
    password: str


class ClockAdvanceIn(BaseModel):
    days: int = 0
    hours: int = 0
    to: str | None = None


class ManuscriptCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=256)
    direction: str = Field(min_length=2, max_length=128)
    abstract: str = ""
    content: str = Field(min_length=10)
    figures: list[dict] = []
    author_real_name: str | None = None
    author_institution: str | None = None
    corresponding_email: str | None = None


class AnonymityFixIn(BaseModel):
    content: str = Field(min_length=10)
    figures: list[dict] | None = None
    note: str = ""


class AnonymityReviewIn(BaseModel):
    decision: str = Field(pattern="^(pass|return)$")
    comment: str = ""


class InviteIn(BaseModel):
    reviewer_id: int
    deadline_days: int | None = None
    note: str = ""


class AssignmentActionIn(BaseModel):
    reason: str = ""


class ReportIn(BaseModel):
    confidential_note: str = ""
    reviewer_recommendation: str = ""   # accept/minor_revise/major_revise/reject/""
    public_summary: str
    points: list[dict] = []              # [{code?, content}]


class SupplementIn(BaseModel):
    public_text: str = ""
    confidential_note: str = ""


class ReleaseIn(BaseModel):
    editor_note: str = ""


class RecommendationIn(BaseModel):
    recommendation: str = Field(pattern="^(accept|revise|reject)$")
    rationale: str = ""


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(accept|minor_revise|major_revise|reject)$")
    letter: str = Field(min_length=1)
    requirements: list[str] = []


class AssignEditorIn(BaseModel):
    editor_id: int


class PrepDraftIn(BaseModel):
    title: str | None = None
    body: str = ""
    linked_refs: list[str] = []
    note: str = ""


class ResponseItemIn(BaseModel):
    requirement_id: int
    reply: str = ""
    resolution: str = "draft"          # changed / not_adopted / draft
    change_location: str = ""


class ResponsesSaveIn(BaseModel):
    responses: list[ResponseItemIn]


class RevisionSubmitIn(BaseModel):
    content: str = Field(min_length=10)
    figures: list[dict] = []
    change_summary: str = ""


class WithdrawIn(BaseModel):
    reason: str = ""


class ResetIn(BaseModel):
    confirm: bool = False


# ---------------- 插图使用许可（制作候选） ----------------

class ScopeIn(BaseModel):
    """授权范围：期刊/语言/渠道/改编/期限/署名要求（声明与许可共用）。"""
    journals: list[str] = []
    languages: list[str] = []          # zh / en
    channels: list[str] = []           # web / print
    allow_adaptation: bool = False
    valid_from: str = ""               # YYYY-MM-DD
    valid_until: str = ""
    credit_requirement: str = ""


class SourceCreateIn(BaseModel):
    label: str = Field(min_length=2, max_length=256)
    origin_type: str = Field(pattern="^(author_own|third_party)$")
    rightsholder_id: int | None = None
    note: str = ""


class FigureCreateIn(BaseModel):
    label: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=256)
    note: str = ""


class BlockCreateIn(BaseModel):
    slot: str = ""
    filename: str = Field(min_length=1, max_length=256)
    note: str = ""
    source_id: int | None = None


class BlockVerifyIn(BaseModel):
    source_id: int
    note: str = ""


class InstanceCreateIn(BaseModel):
    position: str = Field(min_length=1, max_length=256)
    planned_date: str
    journal: str = Field(min_length=1, max_length=128)
    language: str
    channel: str
    adapted: bool = False
    credit_text: str = ""
    block_ids: list[int] = []


class InstanceUpdateIn(BaseModel):
    position: str | None = None
    planned_date: str | None = None
    journal: str | None = None
    language: str | None = None
    channel: str | None = None
    adapted: bool | None = None
    credit_text: str | None = None


class DeclarationIn(ScopeIn):
    pass


class LicenseRequestIn(ScopeIn):
    request_note: str = ""


class NarrowIn(ScopeIn):
    note: str = ""


class CreditIn(BaseModel):
    credit_text: str = ""


class ReplaceBlockIn(BaseModel):
    filename: str = Field(min_length=1, max_length=256)
    note: str = ""


class NoteIn(BaseModel):
    note: str = ""
