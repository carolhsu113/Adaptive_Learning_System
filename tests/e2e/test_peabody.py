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
        if turn["action"] == "revision":
            return json.dumps({"message": "What changed in your work?", "new_items": [], "active": 0, "evidence": []})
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
    expect(page.locator("#review-thread")).to_contain_text("Enter your problem")
    assert not runtime.calls
    problem.fill("Solve 9x - 3 = 15. Explain your steps.")
    expect(page.locator("#review-thread")).to_contain_text("practice reading problems carefully")
    expect(page.locator("#review-count")).to_have_text("0 / 1")
    expect(page.locator("#review-checks .active-check")).to_have_text("Check the requested result")
    page.get_by_role("checkbox", name="Reviewed: Check the requested result").check()
    expect(page.locator("#review-count")).to_have_text("1 / 1")
    expect(page.locator("#review-checks li.reviewed")).to_have_count(1)
    assert len(runtime.calls) == 1
    draft.fill("I will show each step.")
    answer.fill("x = 2")
    expect(page.locator("#review-thread")).to_contain_text("What changed in your work?")
    assert runtime.calls[-1]["action"] == "revision"
    assert runtime.calls[-1]["previous_draft_work"] == ""
    page.get_by_label("Message to Mrs. Peabody").fill("I need to explain my steps.")
    page.locator("#review-send").click()
    expect(page.locator("#review-count")).to_have_text("1 / 2")
    assert runtime.calls[-1]["draft_work"] == "I will show each step."
    assert runtime.calls[-1]["answer"] == "x = 2"
    assert runtime.calls[-1]["messages"][-1]["role"] == "student"
    expect(page.locator("#review-checks .active-check")).to_have_text("Compare the draft with the problem")

    page.locator("#import-samples").click()
    boxes = page.locator("#sample-options input")
    assert all(box.is_checked() for box in boxes.all())
    for index in (0, 2, 4):
        boxes.nth(index).uncheck()
    page.locator("#start-batch").click()
    assert "delivery fee" in problem.input_value()
    expect(page.locator("#review-count")).to_have_text("0 / 1")
    answer.fill("My final steps and answer")
    page.locator("#submit-assignment").click()
    expect(page.locator("#practice-confirm")).to_be_visible()
    expect(page.locator("#submit-assignment")).to_be_hidden()
    page.get_by_role("button", name="Keep editing").click()
    expect(page.locator("#practice-confirm")).to_be_hidden()
    expect(answer).to_be_focused()
    expect(answer).to_have_value("My final steps and answer")
    page.locator("#submit-assignment").click()
    expect(page.locator("#practice-confirm")).to_be_visible()
    page.get_by_role("button", name="Confirm submission").click()
    expect(problem).to_have_value("Solve 5x - 7 = 18. Show your steps.")
    expect(page.locator("#batch-progress")).to_have_text("Assignment 2 of 2 · 1 submitted")
    expect(page.locator("#review-thread")).not_to_contain_text("Hi! I'm Mrs. Peabody")
    answer.fill("My final steps and answer")
    page.locator("#submit-assignment").click()
    expect(page.locator("#practice-confirm")).to_be_visible()
    page.get_by_role("button", name="Confirm submission").click()
    expect(problem).to_have_value("")
    expect(page.locator("#batch-progress")).to_contain_text("2 of 2 assignments completed")
    page.reload()
    for field in (problem, draft, answer, page.get_by_label("Message to Mrs. Peabody")):
        expect(field).to_have_value("")
    expect(page.locator("#review-thread .tutor-message")).to_have_count(1)
    expect(page.locator("#review-checks li")).to_have_count(0)
    assert not list((data_dir / "snapshots").glob("*.json"))
    assert not list((data_dir / "sessions").glob("*.json"))


@pytest.mark.parametrize("student_page", [ReviewRuntime()], indirect=True)
def test_connection_retry_student_question_and_handoff(student_page):
    page, origin, data_dir = student_page
    page.goto(origin)
    expect(page.get_by_role("button", name="Ask a teacher")).to_be_disabled()
    expect(page.locator("#review-thread")).to_contain_text("Enter your problem")
    page.locator("#problem-input").fill("Find x in 8x = 24. Explain your reasoning.")
    page.locator("#draft-work").fill("8x = 24")
    expect(page.locator("#review-count")).to_have_text("0 / 1")
    question = "What is this task asking me to find?"
    page.get_by_label("Message to Mrs. Peabody").fill(question)
    page.locator("#review-send").click()
    expect(page.locator("#review-thread .tutor-message")).to_have_count(4)
    expect(page.locator("#review-thread")).to_contain_text(question)
    expect(page.get_by_role("button", name="Retry connection")).to_be_hidden()
    assert page.locator("#review-thread").evaluate(
        'el => getComputedStyle(el).overflowY === "auto" && el.lastElementChild.id === "review-status"'
    )

    page.get_by_role("button", name="Ask a teacher").click()
    expect(page.locator("#brief-task")).to_have_text("Find x in 8x = 24. Explain your reasoning.")
    expect(page.locator("#brief-concern")).to_have_text(question)
    expect(page.locator("#tutor .tutor-message.assistant")).to_have_count(1)
    records = list((data_dir / "sessions").glob("*.json"))
    assert len(records) == 1
    task = json.loads(records[0].read_text(encoding="utf-8"))["task_input"]
    assert task["attempts"] == "8x = 24"
    assert f"Student: {question}" in task["other_known_information"]
    assert "Peabody: What does your problem ask you to show?" in task["other_known_information"]
