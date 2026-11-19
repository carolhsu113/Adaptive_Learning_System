"""Orchestrate a Peabody turn without writing assignment records."""

from pathlib import Path

from app.core.peabody import ReviewResult, ReviewTurn


SKILL = Path(__file__).resolve().parents[2] / "skills" / "peabody" / "SKILL.md"


def review_assignment(runtime: object, turn: ReviewTurn) -> ReviewResult:
    if turn.active is not None and not 0 <= turn.active < len(turn.items):
        raise ValueError("invalid active check")
    if turn.action == "focus" and turn.active is None:
        raise ValueError("missing selected check")
    if turn.action == "reply" and (not turn.messages or turn.messages[-1].role != "student"):
        raise ValueError("missing student reply")

    result = ReviewResult.model_validate_json(
        runtime.review(SKILL.read_text(encoding="utf-8"), turn.model_dump_json(), ReviewResult.model_json_schema())
    )
    labels = [item.label.casefold() for item in turn.items] + [label.casefold() for label in result.new_items]
    size = len(labels)
    if size > 24 or size != len(set(labels)):
        raise ValueError("invalid checklist")
    if result.active is not None and not 0 <= result.active < size:
        raise ValueError("invalid result check")
    if turn.action == "focus" and result.active != turn.active:
        raise ValueError("focus turn changed the selected check")
    evidence_indexes = [item.index for item in result.evidence]
    if len(set(evidence_indexes)) != len(evidence_indexes) or any(not 0 <= index < size for index in evidence_indexes):
        raise ValueError("invalid evidence index")
    return result
