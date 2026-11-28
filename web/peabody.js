"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const problem = byId("problem-input");
  const draft = byId("draft-work");
  const answer = byId("my-answer");
  const picker = byId("sample-picker");
  const batchProgress = byId("batch-progress");
  const thread = byId("review-thread");
  const messageList = byId("review-messages");
  const reply = byId("review-reply");
  const reviewStatus = byId("review-status");

  const askTeacher = byId("ask-teacher");
  const list = byId("review-checks");
  const ring = byId("review-ring");
  const cases = [
    ["Solve 2x + 3 = 13. Show each step and check your solution by substituting it into the original equation.", "x = 5"],
    ["A delivery order costs $28 in total. Each notebook costs $4, and there is one delivery fee of $8 for the whole order. Let x be the number of notebooks. Write an equation and find x. Show your steps.", "4x = 28\nx = 7"],
    ["Solve 3(x - 2) = 12. Show your reasoning step by step.", "3x - 2 = 12\n3x = 14\nx = 14/3"],
    ["Solve 5x - 7 = 18. Show your steps.", "5x + 7 = 18\n5x = 11\nx = 11/5"],
    ["Solve 2x + 5 = 17. Show each step.", "2x + 5 = 17\n2x = 12\nx = 6"],
  ];
  const summaries = ["Missing steps and solution check", "Overlooked one-time fee", "Scope of parentheses", "Sign copied incorrectly", "Complete work to check against the instructions"];
  let batch = [];
  let position = 0;
  let submitted = 0;
  let originalDraft = "";
  let checkInteractions = 0;
  let reviewOutcomes = [];
  let reviewTimer;
  let idleTimer;
  let previousDraft = null;
  let showGreeting = true;
  let greetedWithProblem = false;
  let items = [];
  let messages = [];
  let active = null;
  let controller = null;
  let retryTurn = null;
  let ended = false;
  let currentProblem = "";

  const options = summaries.map((summary, index) => {
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = true;
    label.append(box, "Sample " + (index + 1) + " — " + summary);
    byId("sample-options").append(label);
    return box;
  });

  function greet() {
    const text = greetedWithProblem
      ? "Hi! I'm Mrs. Peabody. I'll help you practice reading problems carefully: what are you being asked to find, and which details matter? When you're ready, finish your work and choose Submit Assignment, or choose Ask a teacher for tutoring."
      : "Hi! I'm Mrs. Peabody. Enter your problem or load a sample so we can read it together. Try a first step on your own if you can, even if you're unsure.";
    appendMessage(messageList, {role: "assistant", text}, false, "Mrs. Peabody");
  }

  function scheduleCheckIn() {
    clearTimeout(idleTimer);
    if (ended || controller || retryTurn || !problem.value.trim()) return;
    idleTimer = setTimeout(() => {
      if (document.hidden) return;
      append("assistant", "Are you stuck on any part of the question? You can tell me what feels unclear.");
    }, 60000);
  }

  function controls() {
    const hasProblem = Boolean(problem.value.trim());
    const canReply = hasProblem && !ended;
    askTeacher.disabled = !canReply;
    byId("submit-assignment").disabled = !hasProblem || ended;
    reply.disabled = !canReply;
    byId("review-send").disabled = !canReply || Boolean(controller) || !reply.value.trim();
    setRetry(retryTurn && !controller ? retryTurn : null);
    list.querySelectorAll("button").forEach(button => { button.disabled = !!controller || ended; });
  }

  function progress() {
    const count = items.filter(item => item.checked).length;
    ring.hidden = !items.length;
    byId("review-progress-status").hidden = Boolean(items.length);
    byId("review-progress-status").textContent =
      controller ? "Preparing checklist…" : items.length ? "" : "No checklist yet";
    byId("review-count").textContent = count + " / " + items.length;
    ring.setAttribute("aria-label", count + " of " + items.length + " checklist items reviewed");
    ring.style.setProperty("--review-angle", (items.length ? 360 * count / items.length : 0) + "deg");
  }

  function renderChecks() {
    list.replaceChildren(...items.map((item, index) => {
      const row = document.createElement("li");
      row.classList.toggle("active-check", index === active);
      const check = document.createElement("input");
      check.type = "checkbox";
      check.checked = item.checked;
      row.classList.toggle("reviewed", item.checked);
      check.setAttribute("aria-label", "Reviewed: " + item.label);
      check.addEventListener("change", () => {
        checkInteractions++;
        item.checked = check.checked;
        row.classList.toggle("reviewed", item.checked);
        progress();
        scheduleCheckIn();
      });
      const select = document.createElement("button");
      select.type = "button";
      select.textContent = item.label;
      if (index === active) select.setAttribute("aria-current", "true");
      select.addEventListener("click", () => { void turn("focus", index); });
      row.append(check, select);
      return row;
    }));
    progress();
    controls();
  }

  function append(role, text) {
    messages.push({role, text});
    appendMessage(messageList, {role, text}, false, "Mrs. Peabody");
    thread.scrollTop = thread.scrollHeight;
  }

  function cancelTurn() {
    clearTimeout(reviewTimer);
    clearTimeout(idleTimer);
    status("");
    setRetry(null);
    modelConnection("idle");
    controller?.abort();
    controller = null;
    retryTurn = null;
  }

  function resetReview() {
    cancelTurn();
    reviewOutcomes = [];
    originalDraft = draft.value;
    checkInteractions = 0;
    items = [];
    messages = [];
    active = null;
    ended = false;
    reply.value = "";
    const greeting = messageList.firstElementChild;
    if (showGreeting && greetedWithProblem === Boolean(problem.value.trim()) && greeting) {
      messageList.replaceChildren(greeting);
    } else {
      messageList.replaceChildren();
      if (showGreeting) {
        greetedWithProblem = Boolean(problem.value.trim());
        greet();
      }
    }
    previousDraft = null;
    reviewStatus.textContent = "";
    renderChecks();
  }

  async function turn(action, selected = active) {
    if (!problem.value.trim() || controller || ended) return;
    clearTimeout(reviewTimer);
    clearTimeout(idleTimer);
    const request = new AbortController();
    controller = request;
    retryTurn = null;
    const context = {
      problem: problem.value.trim(),
      draft_work: draft.value,
      previous_draft_work: previousDraft,
      answer: answer.value,
    };
    setRetry(null);
    modelConnection("pending");
    status("Connecting to your teacher…");
    reviewStatus.textContent = {
      opening: "Mrs. Peabody is reading the problem…",
      reply: "Mrs. Peabody is responding to you…",
      revision: "Mrs. Peabody is reviewing your changes…",
      focus: "Mrs. Peabody is considering this checklist item…",
    }[action];
    thread.scrollTop = thread.scrollHeight;
    controls();
    progress();
    try {
      const response = await fetch("/api/peabody/review", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        signal: AbortSignal.any([request.signal, AbortSignal.timeout(100000)]),
        body: JSON.stringify({...context, action, active: selected, items, messages: messages.slice(-24)}),
      });
      if (!response.ok) throw new Error("Review unavailable");
      const result = await response.json();
      if (controller !== request) return;
      modelConnection("connected");
      status("");
      if (draft.value !== context.draft_work || answer.value !== context.answer) {
        reviewStatus.textContent = "Your work changed. Retry to review the latest version.";
        retryTurn = () => turn(action, selected);
        return;
      }
      for (const label of result.new_items) items.push({label, checked: false, status: "unreviewed", basis: ""});
      for (const evidence of result.evidence) {
        items[evidence.index].status = evidence.status;
        items[evidence.index].basis = evidence.basis;
      }
      if (action === "revision" && previousDraft !== context.draft_work) {
        reviewOutcomes.push(result.message);
      }
      previousDraft = context.draft_work;
      active = result.active;
      append("assistant", result.message);
      reviewStatus.textContent = "";
      renderChecks();
    } catch {
      if (controller !== request) return;
      modelConnection("error");
      status("Mrs. Peabody could not respond. Please retry.", "error");
      reviewStatus.textContent = "Mrs. Peabody could not respond. Your work is still here.";
      retryTurn = () => turn(action, selected);
    } finally {
      if (controller === request) {
        controller = null;
        controls();
        progress();
        scheduleCheckIn();
      }
    }
  }

  function clearAnswerFeedback() {
    byId("answer-feedback").hidden = true;
    answer.removeAttribute("aria-invalid");
  }
  answer.addEventListener("input", () => { if (answer.value.trim()) clearAnswerFeedback(); });

  function loadProblem(index = null) {
    dismissPracticeConfirmation();
    byId("home").classList.remove("independent");
    problem.readOnly = false;
    byId("return-tutor").hidden = true;
    [problem.value, draft.value] = index === null ? ["", ""] : cases[index];
    currentProblem = problem.value.trim();
    answer.value = "";
    clearAnswerFeedback();
    if (greetedWithProblem) showGreeting = false;
    resetReview();
    batchProgress.hidden = !batch.length && !submitted;
    batchProgress.textContent = batch.length ? `Assignment ${position + 1} of ${batch.length} · ${submitted} submitted` : `${submitted} submitted`;
    if (index === null) problem.focus();
    else void turn("opening");
  }

  function updatePicker() {
    const count = options.filter(box => box.checked).length;
    byId("start-batch").disabled = count === 0;
    byId("start-batch").textContent = `Start assignments (${count})`;
  }
  byId("import-samples").addEventListener("click", () => {
    options.forEach(box => { box.checked = true; });
    updatePicker();
    picker.showModal();
  });
  picker.addEventListener("change", updatePicker);
  byId("cancel-batch").addEventListener("click", () => picker.close());
  byId("start-batch").addEventListener("click", () => {
    batch = options.flatMap((box, i) => box.checked ? [i] : []);
    position = 0;
    picker.close();
    loadProblem(batch[0]);
  });
  byId("custom-problem").addEventListener("click", () => {
    batch = [];
    loadProblem();
  });

  function scheduleReview() {
    if (ended || !problem.value.trim()) return;
    cancelTurn();
    reviewStatus.textContent = "";
    controls();
    reviewTimer = setTimeout(() => void turn(previousDraft === null ? "opening" : "revision"), 800);
  }
  problem.addEventListener("input", () => {
    const next = problem.value.trim();
    if (next === currentProblem) return;
    currentProblem = next;
    resetReview();
    if (!batch.length) batchProgress.hidden = !submitted;
    scheduleReview();
  });
  draft.addEventListener("input", scheduleReview);
  answer.addEventListener("input", scheduleReview);

  reply.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!byId("review-send").disabled) byId("review-form").requestSubmit();
    }
  });
  reply.addEventListener("input", () => {
    controls();
    scheduleCheckIn();
  });
  byId("review-form").addEventListener("submit", event => {
    event.preventDefault();
    const text = reply.value.trim();
    if (!text || controller || !problem.value.trim() || ended) return;
    reply.value = "";
    append("student", text);
    void turn("reply", active);
  });

  function hasAnswer() {
    if (!answer.value.trim()) {
      byId("answer-feedback").hidden = false;
      answer.setAttribute("aria-invalid", "true");
      answer.focus();
      return false;
    }
    return true;
  }

  function dismissPracticeConfirmation() {
    byId("practice-confirm").hidden = true;
    byId("submit-assignment").hidden = false;
  }

  function submitAssignment() {
    submitted++;
    if (batch.length && ++position < batch.length) {
      loadProblem(batch[position]);
      return;
    }
    const count = batch.length;
    batch = [];
    loadProblem();
    batchProgress.hidden = false;
    batchProgress.textContent = count ? `Batch complete · ${count} of ${count} assignments completed.` : "Assignment complete.";
    batchProgress.textContent += ` · ${submitted} submitted this session`;

  }

  byId("submit-assignment").addEventListener("click", () => {
    if (!hasAnswer()) return;
    byId("practice-confirm").hidden = false;
    byId("submit-assignment").hidden = true;
    byId("edit-answer").focus();
  });
  byId("edit-answer").addEventListener("click", () => {
    dismissPracticeConfirmation();
    answer.focus();
  });
  byId("confirm-submit").addEventListener("click", () => {
    dismissPracticeConfirmation();
    if (hasAnswer()) submitAssignment();
  });
  askTeacher.addEventListener("click", () => {
    if (!problem.value.trim() || ended) return;
    const dialogue = messages.slice(-24);
    const latestStudentMessage = dialogue.findLast(message => message.role === "student");
    const reviewHistory = dialogue.map(({role, text}) =>
      (role === "student" ? "Student: " : "Peabody: ") + text
    );
    const observations = [
      messages.some(m => m.role === "student") ? "Student participated in the review conversation." : "No student chat reply recorded.",
      checkInteractions ? `Student used the checklist; ${items.filter(i => i.checked).length} currently checked.` : "No manual checklist action recorded.",
    ];
    for (const feedback of reviewOutcomes.slice(-4)) observations.push("Feedback on revised work: " + feedback);
    const evidenceLabels = {noticed: "Noticed by student", needs_review: "Still needs attention", unreviewed: "Not yet verified"};
    for (const item of items) {
      observations.push([item.label, evidenceLabels[item.status], item.basis].filter(Boolean).join(" — "));
    }
    if (originalDraft !== draft.value) observations.push("Draft revised. Earlier draft: " + (originalDraft || "(blank)") + "\nCurrent draft: " + (draft.value || "(blank)"));
    else observations.push("No change to the draft since this problem opened.");
    if (previousDraft !== null && previousDraft !== draft.value) observations.push("Latest draft change has not yet been reviewed.");
    const handoff = {
      problem: problem.value.trim(),
      attempts: draft.value.trim() || null,
      original_answer: answer.value.trim() || null,
      concern: latestStudentMessage?.text ?? null,
      other_known_information: observations.join("\n") + "\nPeabody review dialogue:\n" + reviewHistory.join("\n"),
    };
    cancelTurn();
    ended = true;
    controls();
    askTeacher.dispatchEvent(new CustomEvent("peabody-handoff", {detail: handoff}));
  });
  reply.value = "";
  currentProblem = problem.value.trim();
  controls();
  greetedWithProblem = Boolean(currentProblem);
  greet();
  if (currentProblem) void turn("opening");
})();
