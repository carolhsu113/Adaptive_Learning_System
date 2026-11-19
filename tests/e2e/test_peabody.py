"""Verify the task review flow through the browser and Peabody API."""

import json

import pytest
from playwright.sync_api import expect

from tests.e2e.test_student_flow import Runtime, student_page  # noqa: F401


class ReviewRuntime(Runtime):
    def __init__(self):
        self.calls = []

    def review(self, instructions, context, schema):
        turn = json.loads(context)
        self.calls.append(turn)
        assert "Do not grade" in instructions
        assert schema["additionalProperties"] is False
        if turn["action"] == "opening":
            return json.dumps({
                "message": "What does your problem ask you to show?",
                "new_items": ["Check the requested result"], "active": 0, "evidence": [],
            })
        return json.dumps({
            "message": "Now compare your draft with the problem.",
            "new_items": ["Compare the draft with the problem"], "active": 1,
            "evidence": [{"index": 0, "status": "noticed", "basis": "Student named the response requirement."}],
        })


@pytest.mark.parametrize("student_page", [ReviewRuntime()], indirect=True)
def test_review_updates_context_progress_and_exits(student_page, request):
    page, origin, data_dir = student_page
    runtime = request.node.callspec.params["student_page"]
    page.goto(origin)
    problem = page.get_by_label("Problem", exact=True)
    draft = page.get_by_label("Draft Work", exact=True)
    answer = page.get_by_label("My answer", exact=True)
    expect(problem).to_have_value("")
    problem.fill("Solve 9x - 3 = 15. Explain your steps.")
    page.get_by_role("button", name="Review problem").click()
    expect(page.locator("#review-count")).to_have_text("0 / 1")
    expect(page.locator("#review-checks .active-check")).to_have_text("Check the requested result")
    page.get_by_role("checkbox", name="Reviewed: Check the requested result").check()
    expect(page.locator("#review-count")).to_have_text("1 / 1")
    assert len(runtime.calls) == 1
    draft.fill("I will show each step.")
    answer.fill("x = 2")
    page.get_by_label("Message to Mrs. Peabody").fill("I need to explain my steps.")
    page.locator("#review-send").click()
    expect(page.locator("#review-count")).to_have_text("1 / 2")
    assert runtime.calls[-1]["draft_work"] == "I will show each step."
    assert runtime.calls[-1]["answer"] == "x = 2"
    assert runtime.calls[-1]["messages"][-1]["role"] == "student"
    expect(page.locator("#review-checks .active-check")).to_have_text("Compare the draft with the problem")

    for index in range(5):
        page.get_by_role("button", name="Submit Assignment").click()
        expect(page.locator("#examples")).to_have_value(str(index))
        expect(answer).to_have_value("")
        expect(page.locator("#review-count")).to_have_text("0 / 1")
    page.get_by_role("button", name="Submit Assignment").click()
    expect(problem).to_have_value("")
    expect(draft).to_have_value("")
    expect(page.locator("#review-checks li")).to_have_count(0)
    assert not list((data_dir / "snapshots").glob("*.json"))
    assert not list((data_dir / "sessions").glob("*.json"))
