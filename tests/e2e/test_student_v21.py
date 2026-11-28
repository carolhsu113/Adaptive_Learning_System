"""Regression coverage for the existing SK-01 tutoring path."""

from __future__ import annotations

import json

import pytest

from tests.e2e.test_student_flow import student_page  # noqa: F401
from tests.fixtures.runtime_results import structured_result


class FailFirstOpening:
    def __init__(self) -> None:
        self.calls = 0

    def invoke(self, invocation):
        self.calls += 1
        if self.calls == 1:
            raise TimeoutError("simulated provider timeout")
        return structured_result("Hello, John. What did the 3 multiply in your first step?", "continue", "examining")


class DelayedOpening:
    def __init__(self):
        from threading import Event
        self.release = Event()

    def invoke(self, invocation):
        if not invocation.student_input:
            self.release.wait(5)
            return structured_result("Hello, John. Mrs. Peabody shared your task and attempt. Which terms did the 3 multiply?", "continue", "examining")
        return structured_result("How would you check both terms?", "continue", "examining")


@pytest.mark.parametrize("student_page", [DelayedOpening()], indirect=True)
def test_enter_queues_reply_while_opening_is_pending_then_sends_once(student_page, request):
    from playwright.sync_api import expect
    page, origin, data_dir = student_page
    runtime = request.node.callspec.params["student_page"]
    try:
        page.goto(origin)
        page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
        page.get_by_role("button", name="Ask a teacher").click()
        page.locator("#tutor").get_by_text("Connecting to your teacher…", exact=True).wait_for()
        reply = page.get_by_label("Your reply")
        reply.fill("I multiplied x by 3.")
        expect(page.get_by_role("button", name="Send", exact=True)).to_be_enabled(timeout=1000)
        reply.press("Enter")
        expect(page.locator("#tutor .tutor-message.student.queued")).to_have_count(1)
        expect(reply).to_have_value("")
        runtime.release.set()
        expect(page.locator("#tutor .tutor-message.assistant")).to_have_count(2)
        expect(page.locator("#tutor .tutor-message.student:not(.queued)")).to_have_count(1)
    finally:
        runtime.release.set()


def test_hung_opening_request_stops_connecting_and_preserves_draft(student_page):
    page, origin, _ = student_page
    page.goto(origin)
    page.evaluate("""() => {
      const originalFetch = window.fetch;
      const originalTimeout = AbortSignal.timeout.bind(AbortSignal);
      AbortSignal.timeout = () => originalTimeout(200);
      window.fetch = (url, options) => url.endsWith('/turns')
        ? new Promise((resolve, reject) => options.signal?.addEventListener('abort', () => reject(new DOMException('Timed out', 'AbortError'))))
        : originalFetch(url, options);
    }""")
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_label("Your reply").fill("Keep my thought.")
    page.get_by_role("button", name="Retry", exact=True).wait_for(timeout=2000)
    assert page.get_by_label("Your reply").input_value() == "Keep my thought."
    assert page.get_by_role("button", name="Send", exact=True).is_enabled()


def test_homepage_hands_current_problem_to_tutoring_without_submission(student_page) -> None:
    page, origin, data_dir = student_page
    calls = []
    page.on("request", lambda request: calls.append((request.method, request.url)))

    page.goto(origin)
    assert page.get_by_role("heading", name="Draft work").is_visible()
    assert page.get_by_label("My answer").is_editable()
    assert page.get_by_role("button", name="Submit assignment").is_disabled()
    assert page.get_by_label("Message to Mrs. Peabody").is_disabled()
    assert page.get_by_role("button", name="Ask a teacher").is_disabled()
    assert not any("/api/sessions" in url for _, url in calls)

    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_label("Draft Work", exact=True).fill("9x = 18")
    page.get_by_label("My answer", exact=True).fill("x = 2")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_role("heading", name="Socratic").wait_for()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    assert page.get_by_label("Learning brief from Mrs. Peabody").is_visible()
    assert page.get_by_label("Shared whiteboard").is_visible()
    assert page.locator("#brief-task").inner_text() == "Solve 9x - 3 = 15."
    assert page.locator("#brief-attempt").inner_text() == "9x = 18\nx = 2"
    assert page.locator("#brief-concern-card").is_hidden()
    assert page.get_by_label("Socratic tutoring conversation").get_by_text("请检查 <script>alert(1)</script> 这一行。").count() == 1
    assert page.get_by_role("button", name="Ready to practice independently").is_enabled()
    page.get_by_role("button", name="Ready to practice independently").click()
    assert page.locator("#home").is_visible()
    assert page.get_by_label("Draft Work", exact=True).input_value() == "9x = 18"
    page.get_by_role("button", name="Return to tutoring").click()
    assert page.get_by_label("Socratic tutoring conversation").get_by_text("请检查 <script>alert(1)</script> 这一行。").is_visible()
    assert page.locator("#tutor").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 3
    assert page.get_by_text("When you wrote your first step, which terms inside the brackets", exact=False).count() == 0
    assert page.locator("script:not([src])").count() == 0
    assert any(method == "POST" and url.endswith("/api/sessions") for method, url in calls)
    assert any(method == "PUT" and url.endswith("/draft") for method, url in calls)
    assert any(method == "POST" and url.endswith("/turns") for method, url in calls)
    assert not any(url.endswith("/submit") or url.endswith("/final-answer") for _, url in calls)
    sessions = list((data_dir / "sessions").glob("*.json"))
    assert len(sessions) == 1
    stored = json.loads(sessions[0].read_text(encoding="utf-8"))
    assert stored["task_input"]["problem"] == "Solve 9x - 3 = 15."
    assert stored["task_input"]["original_answer"] == "x = 2"
    assert stored["task_input"]["attempts"] == "9x = 18"
    assert "No student chat reply recorded." in stored["task_input"]["other_known_information"]
    assert len([event for event in stored["events"] if event["type"] == "student_visible_output"]) == 1

    page.reload()
    assert page.get_by_role("heading", name="Draft work").is_visible()
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    page.get_by_label("Your reply").fill("I need to distribute the 3 first.")
    page.get_by_role("button", name="Send").click()
    page.get_by_text("I need to distribute the 3 first.").wait_for()
    from playwright.sync_api import expect
    expect(page.get_by_role("button", name="Ready to practice independently")).to_be_enabled()
    page.get_by_role("button", name="Ready to practice independently").click()
    expect(page.locator("#home")).to_be_visible()
    expect(page.locator(".wonder")).to_be_hidden()
    page.get_by_role("button", name="Return to tutoring").click()
    expect(page.locator("#tutor")).to_be_visible()
    expect(page.locator("#tutor")).to_contain_text("I need to distribute the 3 first.")
    assert not any(url.endswith("/submit") or url.endswith("/final-answer") for _, url in calls)


def test_homepage_assets_load_and_does_not_offer_legacy_start(student_page) -> None:
    page, origin, _ = student_page
    missing = []
    page.on("response", lambda response: missing.append(response.url) if response.status >= 400 else None)
    page.goto(origin)
    assert page.get_by_role("img", name="Mrs. Peabody").is_visible()
    assert page.get_by_role("heading", name="Task checklist").is_visible()
    assert page.get_by_role("heading", name="Task review progress").is_visible()
    assert page.get_by_role("button", name="开始对话").count() == 0
    assert not missing


def test_send_tracks_typed_text_and_rejects_blank_reply(student_page) -> None:
    page, origin, _ = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    send = page.get_by_role("button", name="Send", exact=True)
    reply = page.get_by_label("Your reply")
    assert send.is_disabled()
    reply.fill("I multiplied x by 3.")
    assert send.is_enabled()
    reply.fill("   ")
    assert send.is_disabled()


def test_returning_to_root_starts_a_fresh_session(student_page) -> None:
    page, origin, data_dir = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    sessions = set((data_dir / "sessions").glob("*.json"))
    assert len(sessions) == 1
    page.evaluate("(id) => localStorage.setItem('als.active_session_id', id)", next(iter(sessions)).stem)

    page.goto(origin)
    assert page.get_by_role("heading", name="Draft work").is_visible()
    assert page.get_by_role("heading", name="Socratic").count() == 0

    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    updated_sessions = set((data_dir / "sessions").glob("*.json"))
    assert sessions < updated_sessions
    assert len(updated_sessions) == 2


def test_failed_draft_can_retry_without_creating_a_second_session(student_page) -> None:
    page, origin, data_dir = student_page
    failed_once = {"value": False}

    def fail_first_draft(route):
        if not failed_once["value"]:
            failed_once["value"] = True
            route.abort()
        else:
            route.continue_()

    page.route("**/api/sessions/*/draft", fail_first_draft)
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.evaluate("() => { document.getElementById('ask-teacher').click(); document.getElementById('ask-teacher').click(); }")
    page.get_by_text("Could not prepare the question. Please retry.").wait_for()
    page.get_by_role("button", name="Retry").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    assert len(list((data_dir / "sessions").glob("*.json"))) == 1


@pytest.mark.parametrize("student_page", [FailFirstOpening()], indirect=True)
def test_failed_opening_can_retry_in_place_and_unlock_chat(student_page) -> None:
    page, origin, data_dir = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_role("button", name="Retry").wait_for()
    assert page.get_by_label("Your reply").is_enabled()
    assert page.get_by_role("button", name="Send").is_disabled()
    page.get_by_role("button", name="Retry").click()
    page.get_by_text("Hello, John. What did the 3 multiply in your first step?").wait_for(timeout=3000)
    assert page.get_by_label("Your reply").is_enabled()
    assert len(list((data_dir / "sessions").glob("*.json"))) == 1


@pytest.mark.parametrize("student_page", [FailFirstOpening()], indirect=True)
def test_student_can_draft_during_opening_failure_without_sending_early(student_page) -> None:
    page, origin, _ = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_role("button", name="Retry").wait_for()

    reply = page.get_by_label("Your reply")
    assert reply.is_enabled()
    assert page.get_by_role("button", name="Send").is_disabled()
    reply.fill("I think the 3 multiplied x.")
    assert page.get_by_role("button", name="Send", exact=True).is_enabled()
    page.get_by_role("button", name="Retry", exact=True).click()
    page.get_by_text("Hello, John. What did the 3 multiply in your first step?").wait_for()
    assert reply.input_value() == "I think the 3 multiplied x."
    assert page.get_by_role("button", name="Send").is_enabled()


@pytest.mark.parametrize("student_page", [FailFirstOpening()], indirect=True)
def test_send_recovers_opening_before_student_reply_and_does_not_duplicate(student_page):
    page, origin, data_dir = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_role("button", name="Retry").wait_for()
    page.get_by_label("Your reply").fill("I multiplied x by 3.")
    page.evaluate("() => { document.getElementById('tutor-send').click(); document.getElementById('tutor-send').click(); }")
    page.get_by_text("I multiplied x by 3.", exact=True).wait_for()
    from playwright.sync_api import expect
    expect(page.locator("#tutor .tutor-message.assistant")).to_have_count(2)
    stored = json.loads(next((data_dir / "sessions").glob("*.json")).read_text(encoding="utf-8"))
    assert sum(e["type"] == "student_input" for e in stored["events"]) == 1
    assert [e["type"] for e in stored["events"] if e["type"] in {"student_visible_output", "student_input"}] == ["student_visible_output", "student_input", "student_visible_output"]


def test_enter_sends_once_shift_enter_keeps_a_newline(student_page):
    page, origin, data_dir = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    reply = page.get_by_label("Your reply")
    reply.fill("I checked")
    reply.press("Shift+Enter")
    assert reply.input_value() == "I checked\n"
    assert page.locator("#tutor .tutor-message.student").count() == 0
    reply.type("both terms")
    reply.press("Enter")
    page.get_by_text("I checked\nboth terms", exact=True).wait_for()
    page.locator("#tutor .tutor-message.student:not(.queued)").wait_for()
    assert page.locator("#tutor .tutor-message.student").count() == 1
    stored = json.loads(next((data_dir / "sessions").glob("*.json")).read_text(encoding="utf-8"))
    assert sum(e["type"] == "student_input" for e in stored["events"]) == 1


def test_failed_send_displays_unsent_reply_and_system_notice_by_john(student_page):
    page, origin, data_dir = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_text("请检查 <script>alert(1)</script> 这一行。").wait_for()
    page.route("**/api/sessions/*/turns", lambda route: route.abort())
    page.get_by_label("Your reply").fill("My thought is about both terms.")
    page.get_by_role("button", name="Send", exact=True).click()
    page.get_by_text("My thought is about both terms.", exact=True).wait_for()
    page.get_by_text("Connection lost. Your message is still here; please retry.").wait_for()
    assert page.locator("#tutor .tutor-message.student.queued").count() == 1
    assert page.get_by_text("Delivery unconfirmed", exact=True).is_visible()
    assert page.locator("header > .student + #system-notice").count() == 1
    assert page.locator("#system-notice #retry-tutor").count() == 1
    assert page.get_by_role("button", name="Retry").evaluate("el => getComputedStyle(el).backgroundColor") != page.get_by_role("button", name="Send", exact=True).evaluate("el => getComputedStyle(el).backgroundColor")
    page.screenshot(path=str(data_dir / "system-notice.png"), full_page=True)


@pytest.mark.parametrize("size", [(1280, 720), (1366, 768), (1024, 768)])
def test_homepage_help_button_fits_laptop_viewport(student_page, size):
    page, origin, _ = student_page
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.goto(origin)
    button = page.get_by_role("button", name="Ask a teacher")
    bounds = button.bounding_box()
    assert bounds["y"] >= 0
    assert bounds["y"] + bounds["height"] <= size[1]


@pytest.mark.parametrize("student_page", [FailFirstOpening()], indirect=True)
def test_chat_follows_new_messages_and_keeps_composer_visible(student_page):
    from playwright.sync_api import expect
    page, origin, _ = student_page
    page.set_viewport_size({"width": 1280, "height": 720})
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.get_by_role("button", name="Retry").click()
    page.locator("#tutor .tutor-message.assistant").wait_for()
    reply = page.get_by_label("Your reply")
    for index in range(6):
        reply.fill(f"Thought {index}: " + "I need to check both terms. " * 12)
        reply.press("Enter")
        expect(page.locator("#tutor .tutor-message.assistant")).to_have_count(index + 2)
    bounds = reply.bounding_box()
    assert bounds["y"] + bounds["height"] <= 720
    assert page.locator(".tutoring-main").evaluate("el => el.scrollHeight > el.clientHeight")
    assert page.locator("#tutor .tutor-message").last.evaluate("""el => {
      const row = el.getBoundingClientRect();
      const pane = el.closest('.tutoring-main').getBoundingClientRect();
      return row.top >= pane.top && row.bottom <= pane.bottom;
    }""")


def test_sent_reply_clears_immediately_and_retry_preserves_new_draft(student_page):
    from playwright.sync_api import expect
    page, origin, _ = student_page
    page.goto(origin)
    page.get_by_label("Problem", exact=True).fill("Solve 9x - 3 = 15.")
    page.get_by_role("button", name="Ask a teacher").click()
    page.locator("#tutor .tutor-message.assistant").wait_for()
    page.route("**/api/sessions/*/turns", lambda route: route.abort())
    reply = page.get_by_label("Your reply")
    reply.fill("My submitted thought.")
    reply.press("Enter")
    expect(page.locator("#tutor .tutor-message.student.queued")).to_have_count(1)
    expect(reply).to_have_value("")
    page.get_by_text("Delivery unconfirmed", exact=True).wait_for()
    reply.fill("My next draft.")
    page.unroute("**/api/sessions/*/turns")
    page.get_by_role("button", name="Retry", exact=True).click()
    expect(page.locator("#tutor .tutor-message.student:not(.queued)")).to_have_count(1)
    expect(reply).to_have_value("My next draft.")
