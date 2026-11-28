"""Validated context and result for one transient task-review turn."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated


class ReviewModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]


class ReviewMessage(ReviewModel):
    role: Literal["student", "assistant"]
    text: str = Field(max_length=5000)


class ReviewItem(ReviewModel):
    label: Label
    checked: bool
    status: Literal["unreviewed", "needs_review", "noticed"]
    basis: str = Field(max_length=500)


class ReviewTurn(ReviewModel):
    problem: str = Field(min_length=1, max_length=6000, pattern=r"\S")
    draft_work: str = Field(max_length=6000)
    previous_draft_work: str | None = Field(default=None, max_length=6000)
    answer: str = Field(max_length=3000)
    action: Literal["opening", "reply", "focus", "revision"]
    messages: list[ReviewMessage] = Field(max_length=24)
    items: list[ReviewItem] = Field(max_length=24)
    active: int | None


class Evidence(ReviewModel):
    index: int
    status: Literal["needs_review", "noticed"]
    basis: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ReviewResult(ReviewModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]
    new_items: list[Label] = Field(max_length=1)
    active: int | None
    evidence: list[Evidence] = Field(max_length=24)
