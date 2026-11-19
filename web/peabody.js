"use strict";

(() => {
  const byId = (id) => document.getElementById(id);
  const problem = byId("problem-input");
  const draft = byId("draft-work");
  const answer = byId("my-answer");
  const examples = byId("examples");
  const thread = byId("review-thread");
  const reply = byId("review-reply");
  const status = byId("review-status");
  const retry = byId("review-retry");
  const list = byId("review-checks");
  const ring = byId("review-ring");
  const cases = [
    ["Solve 2x + 3 = 13. Show each step and check your solution by substituting it into the original equation.", "x = 5"],
    ["A delivery order costs $28 in total. Each notebook costs $4, and there is one delivery fee of $8 for the whole order. Let x be the number of notebooks. Write an equation and find x. Show your steps.", "4x = 28\nx = 7"],
    ["Solve 3(x - 2) = 12. Show your reasoning step by step.", "3x - 2 = 12\n3x = 14\nx = 14/3"],
    ["Solve 5x - 7 = 18. Show your steps.", "5x + 7 = 18\n5x = 11\nx = 11/5"],
    ["Solve 2x + 5 = 17. Show each step.", "2x + 5 = 17\n2x = 12\nx = 6"],
  ];
  const seen = new Set();
  let items = [];
  let messages = [];
  let active = null;
  let controller = null;
  let retryTurn = null;
  let ended = false;
  let currentProblem = "";

  cases.forEach((_, index) => examples.add(new Option("Example " + (index + 1), String(index))));

  function controls() {
    const hasProblem = Boolean(problem.value.trim());
    const canReply = hasProblem && messages.length > 0 && !ended;
    byId("start-review").disabled = !hasProblem || !!controller || messages.length > 0 || ended;
    byId("submit-assignment").disabled = !hasProblem || ended;
    reply.disabled = !canReply;
    byId("review-send").disabled = !canReply || !!controller || !reply.value.trim();
    retry.hidden = !retryTurn || !!controller;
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
      check.setAttribute("aria-label", "Reviewed: " + item.label);
      check.addEventListener("change", () => { item.checked = check.checked; progress(); });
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
    const row = document.createElement("div");
    row.className = role === "student" ? "message john" : "message";
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = text;
    row.append(bubble);
    thread.append(row);
    thread.scrollTop = thread.scrollHeight;
  }

  function cancelTurn() {
    controller?.abort();
    controller = null;
    retryTurn = null;
  }

  function resetReview() {
    cancelTurn();
    items = [];
    messages = [];
    active = null;
    ended = false;
    reply.value = "";
    thread.replaceChildren();
    status.textContent = "";
    renderChecks();
  }

  async function turn(action, selected = active, text = "") {
    if (!problem.value.trim() || controller || ended) return;
    const request = new AbortController();
    controller = request;
    retryTurn = null;
    const context = {problem: problem.value.trim(), draft_work: draft.value, answer: answer.value};
    const history = text ? [...messages, {role: "student", text}] : messages;
    status.textContent = "Mrs. Peabody is reviewing your work…";
    controls();
    progress();
    try {
      const response = await fetch("/api/peabody/review", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        signal: AbortSignal.any([request.signal, AbortSignal.timeout(100000)]),
        body: JSON.stringify({...context, action, active: selected, items, messages: history.slice(-24)}),
      });
      if (!response.ok) throw new Error("Review unavailable");
      const result = await response.json();
      if (controller !== request) return;
      if (draft.value !== context.draft_work || answer.value !== context.answer) {
        status.textContent = "Your work changed. Retry to review the latest version.";
        retryTurn = () => turn(action, selected, text);
        return;
      }
      for (const label of result.new_items) items.push({label, checked: false, status: "unreviewed", basis: ""});
      for (const evidence of result.evidence) {
        items[evidence.index].status = evidence.status;
        items[evidence.index].basis = evidence.basis;
      }
      active = result.active;
      if (text) {
        append("student", text);
        if (reply.value.trim() === text) reply.value = "";
      }
      append("assistant", result.message);
      status.textContent = "";
      renderChecks();
    } catch {
      if (controller !== request) return;
      status.textContent = "Mrs. Peabody could not respond. Your work is still here.";
      retryTurn = () => turn(action, selected, text);
    } finally {
      if (controller === request) {
        controller = null;
        controls();
        progress();
      }
    }
  }

  function loadProblem(index = null) {
    examples.value = index === null ? "" : String(index);
    if (index !== null) seen.add(index);
    [problem.value, draft.value] = index === null ? ["", ""] : cases[index];
    currentProblem = problem.value.trim();
    answer.value = "";
    resetReview();
    if (index !== null) void turn("opening");
    else problem.focus();
  }

  examples.addEventListener("change", () => loadProblem(examples.value === "" ? null : Number(examples.value)));
  byId("custom-problem").addEventListener("click", () => loadProblem());
  problem.addEventListener("input", () => {
    const next = problem.value.trim();
    if (next === currentProblem) return;
    currentProblem = next;
    resetReview();
  });
  problem.addEventListener("change", () => {
    if (!messages.length) void turn("opening");
  });
  byId("start-review").addEventListener("click", () => { void turn("opening"); });
  reply.addEventListener("input", controls);
  byId("review-form").addEventListener("submit", event => {
    event.preventDefault();
    const text = reply.value.trim();
    if (text) void turn("reply", active, text);
  });
  retry.addEventListener("click", () => { if (retryTurn) void retryTurn(); });
  byId("submit-assignment").addEventListener("click", () => {
    const index = cases.findIndex((_, candidate) => !seen.has(candidate));
    loadProblem(index === -1 ? null : index);
  });
  byId("ask-teacher").addEventListener("click", () => {
    cancelTurn();
    ended = true;
    controls();
  }, {capture: true});
  controls();
})();
