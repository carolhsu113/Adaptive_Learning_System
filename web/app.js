"use strict";

// Existing Socratic tutoring flow. Peabody task review runs separately.
const $ = (id) => document.getElementById(id);
let handoff = null;
let practicing = false;
let tutorGeneration = 0;
let createRequestId = null;
let pendingTurn = null;
let view = null;
let busy = false;
let submitting = false;
let retryAction = null;
let pollTimer = null;
let queuedReply = null;
let renderedConversation = null;

async function api(method, path, body) {
  try {
    const response = await fetch(path, {
      method, cache: "no-store", signal: AbortSignal.timeout(path.endsWith('/turns') ? 100000 : 10000),
      headers: body === undefined ? undefined : {"Content-Type": "application/json"},
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    return {ok: response.ok, data: await response.json()};
  } catch (_) { return {ok: false, data: null}; }
}
function updateSystemNotice() { $("system-notice").hidden = !$("tutor-status").textContent && !retryAction; }
function modelConnection(state) {
  for (const label of document.querySelectorAll("[data-session-status]")) {
    label.textContent = {idle:"Learning session active", pending:"Connecting to your teacher…", connected:"Learning session active", error:"Teacher connection unavailable"}[state];
    label.parentElement.dataset.connection = state;
  }
}
function status(message, kind = "info") {
  if (message === "Connecting to your teacher…") message = "";
  $("tutor-status").textContent = message;
  $("tutor-status").title = message;
  $("system-notice").dataset.kind = kind;
  updateSystemNotice();
}
function showTutor() { $("home").hidden = true; $("tutor").hidden = false; window.scrollTo(0, 0); }
function setRetry(action, label = "Retry") {
  retryAction = action;
  $("retry-tutor").textContent = label;
  $("retry-tutor").hidden = !action;
  updateSystemNotice();
}
function hasTeacherQuestion() { return (view?.conversation || []).some((message) => message.role === "assistant"); }
function updateSend() {
  const canRetryOpening = view?.error?.retryable && !hasTeacherQuestion();
  const waitingForOpening = !hasTeacherQuestion();
  const openingRequest = pendingTurn;
  const canReply = ["tutoring", "ready_for_submission"].includes(view?.state) || (view?.state === "help_input" && openingRequest?.text === null);
  $("tutor-send").disabled = !canReply || (busy && !waitingForOpening) || submitting || !!queuedReply ||
    (view.operation_status === "pending" && !waitingForOpening) || !$("tutor-reply").value.trim() ||
    (!!view.error && !canRetryOpening);
}
function renderBrief(input) {
  const history = input?.other_known_information?.split("\nPeabody review dialogue:")[0] || "";
  $("brief-review").textContent = history;
  $("brief-review-card").hidden = !history;
  const problem = input?.problem?.trim() || "";
  const attempts = input?.attempts?.trim() || "";
  const answer = input?.original_answer?.trim() || "";
  const work = answer && !attempts.includes(answer) ? [attempts, answer].filter(Boolean).join("\n") : attempts || answer;
  const concern = input?.concern?.trim() || "";
  const uncertainty = concern.match(/I[’']m not sure[^.]*\./i)?.[0] || concern;
  for (const [name, value] of [["task", problem], ["attempt", work], ["concern", uncertainty]]) {
    $("brief-" + name).textContent = value;
    $("brief-" + name + "-card").hidden = !value;
  }
}
function appendMessage(list, message, queued = false, teacher = "Socratic") {
  const row = document.createElement("article");
  row.className = `tutor-message ${message.role}${queued ? " queued" : ""}`;
  const identity = document.createElement("div");
  identity.className = "tutor-identity";
  const avatar = document.createElement("img");
  avatar.src = message.role === "student" ? "/assets/john-avatar.png" : teacher === "Socratic" ? "/assets/socratic-avatar.jpg" : "/assets/peabody-head.png";
  avatar.alt = "";
  const name = document.createElement("small");
  name.textContent = message.role === "student" ? "John" : teacher;
  if (message.role !== "student" && teacher === "Socratic") {
    const head = document.createElement("span");
    head.className = "socratic-head";
    identity.append(head, name);
  } else identity.append(avatar, name);
  const bubble = document.createElement("div");
  bubble.className = "tutor-bubble";
  const body = document.createElement("p");
  body.textContent = message.text;
  bubble.append(body);
  if (queued) {
    const delivery = document.createElement("small");
    delivery.className = "delivery-note";
    delivery.textContent = queuedReply.state === "waiting" ? "Waiting for teacher" :
      queuedReply.state === "unconfirmed" ? "Delivery unconfirmed" : "Sending…";
    list.append(row);
    row.append(identity, bubble);
    list.append(delivery);
    return;
  }
  row.append(identity, bubble);
  list.append(row);
}
function renderConversation(next) {
  const messages = next.conversation || [];
  const savedStudentCount = messages.filter((message) => message.role === "student").length;
  if (queuedReply && savedStudentCount > queuedReply.previousStudentCount) queuedReply = null;
  const content = JSON.stringify([messages, queuedReply]);
  if (content === renderedConversation) return;
  renderedConversation = content;
  const list = $("tutor-messages");
  list.replaceChildren();
  for (const message of messages) appendMessage(list, message);
  if (queuedReply) appendMessage(list, {role: "student", text: queuedReply.text}, true);
  requestAnimationFrame(() => {
    const pane = list.parentElement;
    pane.scrollTop = pane.scrollHeight;
  });
}
function showView(next) {
  if (!next?.session_id) return;
  view = next;
  if (!practicing) showTutor();
  renderBrief(next.task_input);
  renderConversation(next);
  $("tutor-form").hidden = !["tutoring", "ready_for_submission"].includes(next.state);
  $("tutor-reply").disabled = !["tutoring", "ready_for_submission"].includes(next.state);
  updateSend();
  if (next.error?.code === "runtime_lock_changed") {
    $("tutor-form").hidden = true;
    status("This conversation used different tutoring settings. Start a new conversation with the current settings.", "error");
    setRetry(startNewConversation, "Start new conversation");
  } else if (next.state === "ready_for_submission" && !next.error && next.operation_status !== "pending") { status(""); setRetry(null); }
  else if (next.operation_status === "pending") { status("Waiting for your teacher's response…"); schedulePoll(); }
  else if (next.error) {
    const errors = {
      provider_authentication: "The teacher connection rejected the API Key. Update the local Key, then retry. Your text is preserved.",
      provider_balance: "The teacher connection has insufficient credit. Add credit, then retry. Your text is preserved.",
      provider_configuration: "The teacher connection settings were rejected. Check the configured model and address, then retry.",
      provider_connection: "Unable to connect to your teacher. Your text is preserved; please retry.",
      provider_rate_limit: "Your teacher is temporarily busy. Your text is preserved; please retry shortly."
    };
    errors.runtime_timeout = "Socratic did not respond in time. Your text is preserved; please retry.";
    status(errors[next.error.code] || (next.error.retryable ? "This response did not finish. Your text is preserved; please retry." : "This session cannot continue."), "error");
    setRetry(next.error.retryable ? retryLastTurn : null);
  } else { status(""); setRetry(null); }
}
function schedulePoll() {
  if (pollTimer) return;
  pollTimer = setTimeout(async () => {
    pollTimer = null;
    if (!view?.session_id) return;
    const result = await api("GET", `/api/sessions/${view.session_id}`);
    if (result.data?.session_id) showView(result.data);
    else { status("Unable to read the response. Please retry."); setRetry(refresh); }
  }, 1000);
}
async function refresh() {
  if (!view?.session_id) return;
  const result = await api("GET", `/api/sessions/${view.session_id}`);
  if (result.data?.session_id) showView(result.data);
  else { status("Unable to reopen this session. Your work has not been cleared."); setRetry(refresh); }
}
async function sendTurn(text, id) {
  if (!view || busy) return;
  const generation = tutorGeneration;
  busy = true;
  if (text !== null && queuedReply) { queuedReply.state = "sending"; renderConversation(view); }
  modelConnection("pending"); status("Connecting to your teacher…"); setRetry(null);
  if (text === null) { $("tutor-form").hidden = false; $("tutor-reply").disabled = false; }
  $("tutor-send").disabled = true;
  pendingTurn = {id, text};
  updateSend();
  const result = await api("POST", `/api/sessions/${view.session_id}/turns`, {request_id: id, expected_revision: view.revision, text});
  if (generation !== tutorGeneration) return;
  busy = false;
  modelConnection(result.ok ? "connected" : "error");
  if (result.data?.session_id) {
    showView(result.data);
    if (result.ok && result.data.operation_status !== "pending") {
      pendingTurn = null;
      updateSend();
    }
  } else {
    if (text !== null && queuedReply) { queuedReply.state = "unconfirmed"; renderConversation(view); }
    status("Connection lost. Your message is still here; please retry.", "error");
    setRetry(retryLastTurn);
  }
  updateSend();
  if (text === null && hasTeacherQuestion() && !view.error && view.operation_status !== "pending" && queuedReply) {
    await sendTurn(queuedReply.text, crypto.randomUUID());
  }
}
async function retryLastTurn() {
  const saved = pendingTurn;
  await refresh();
  if (view?.error?.code === "runtime_lock_changed") return;
  if (!saved && view?.error?.retryable && view.state === "tutoring" && !view.conversation?.length) {
    await sendTurn(null, view.session_id);
    return;
  }
  if (!saved) return;
  if (view?.error?.retryable || view?.operation_status !== "succeeded" ||
      (saved.text === null && !hasTeacherQuestion()) || (saved.text !== null && queuedReply)) {
    await sendTurn(saved.text, saved.id);
  }
}
async function prepare(current) {
  if (current.state !== "help_input" || busy) return;
  const generation = tutorGeneration;
  busy = true; status("Preparing your question…");
  if (!current.task_input?.problem) {
    const saved = await api("PUT", `/api/sessions/${current.session_id}/draft`, {
      request_id: crypto.randomUUID(), expected_revision: current.revision, task_input: handoff
    });
    if (generation !== tutorGeneration) return;
    if (!saved.ok || !saved.data?.session_id) {
      busy = false; status("Could not prepare the question. Please retry.");
      setRetry(async () => { await refresh(); await prepare(view); }); return;
    }
    showView(saved.data);
  }
  busy = false;
  await sendTurn(null, current.session_id);
}
async function startNewConversation() {
  if (busy) return;
  const saved = pendingTurn;
  const draft = $("tutor-reply").value || queuedReply?.text || saved?.text || "";
  if (pollTimer) clearTimeout(pollTimer);
  pollTimer = null;
  view = null;
  updateSend();
  queuedReply = null;
  renderConversation({conversation: []});
  createRequestId = null;
  pendingTurn = null;
  $("tutor-reply").value = draft;
  await begin();
}
async function begin() {
  if (busy || !handoff?.problem) return;
  const generation = tutorGeneration;
  busy = true; showTutor(); status("Starting your conversation…"); setRetry(null);
  createRequestId ??= crypto.randomUUID();
  const created = await api("POST", "/api/sessions", {request_id: createRequestId});
  if (generation !== tutorGeneration) return;
  busy = false;
  if (!created.ok || !created.data?.session_id) { status("Could not start the conversation. Please retry."); setRetry(begin); return; }
  createRequestId = null;
  showView(created.data);
  await prepare(created.data);
}
$("tutor-reply").value = "";
window.addEventListener("pageshow", event => {
  if (event.persisted) window.location.reload();
});
$("ask-teacher").addEventListener("peabody-handoff", event => {
  tutorGeneration++;
  practicing = false;
  view = pendingTurn = queuedReply = createRequestId = null;
  busy = submitting = false;
  clearTimeout(pollTimer);
  pollTimer = null;
  handoff = event.detail;
  void begin();
});
$("retry-tutor").addEventListener("click", () => { if (retryAction) void retryAction(); });
$("practice-next").addEventListener("click", () => {
  if ($("practice-next").disabled) return;
  practicing = true;
  $("tutor").hidden = true;
  $("home").hidden = false;
  $("home").classList.add("independent");
  $("problem-input").readOnly = true;
  $("return-tutor").hidden = false;
  $("submit-assignment").disabled = false;
  $("my-answer").focus();
});
$("tutor-reply").addEventListener("input", updateSend);
$("tutor-reply").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!$("tutor-send").disabled) $("tutor-form").requestSubmit();
  }
});
$("tutor-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = $("tutor-reply").value.trim();
  if (!text || submitting || $("tutor-send").disabled) return;
  if (busy && !hasTeacherQuestion()) {
    queuedReply = {text, previousStudentCount: 0, state: "waiting"};
    $("tutor-reply").value = "";
    renderConversation(view);
    updateSend();
    return;
  }
  submitting = true;
  queuedReply = {text, previousStudentCount: (view.conversation || []).filter((message) => message.role === "student").length, state: hasTeacherQuestion() ? "sending" : "waiting"};
  $("tutor-reply").value = "";
  renderConversation(view);
  updateSend();
  try {
    if (!hasTeacherQuestion()) {
      await retryLastTurn();
      if (!hasTeacherQuestion() || view.error) {
        if (queuedReply) { queuedReply.state = "waiting"; renderConversation(view); }
        return;
      }
    }
    if (queuedReply) await sendTurn(text, crypto.randomUUID());
  } finally {
    submitting = false;
    updateSend();
  }
});

$("return-tutor").addEventListener("click", () => { practicing = false; showTutor(); showView(view); $("tutor-reply").focus(); });
