// Nostos — minimal vanilla-JS client. No build step; just fetch + DOM.
const state = { token: localStorage.getItem("nostos_token"), sessionId: null };

const $ = (id) => document.getElementById(id);
const headers = () => ({
  "Content-Type": "application/json",
  ...(state.token ? { "X-Auth-Token": state.token } : {}),
});

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: headers(), ...opts });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.status);
  return res.json();
}

// --- view switching ---
document.querySelectorAll(".rail button").forEach((btn) => {
  btn.onclick = () => {
    document.querySelectorAll(".rail button").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    ["chat", "agent", "memory"].forEach((v) => $(v).classList.add("hidden"));
    $(btn.dataset.view).classList.remove("hidden");
  };
});

// --- auth ---
$("loginBtn").onclick = async () => {
  try {
    const data = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username: $("user").value, password: $("pass").value }),
    });
    state.token = data.token;
    localStorage.setItem("nostos_token", data.token);
    $("who").textContent = data.username;
    enterApp();
  } catch (e) {
    $("loginMsg").textContent = "Login failed: " + e.message;
  }
};

async function enterApp() {
  $("login").classList.add("hidden");
  $("chat").classList.remove("hidden");
  await loadProviders();
}

// --- chat ---
async function loadProviders() {
  const { available } = await api("/api/chat/providers");
  $("provider").innerHTML = available.map((p) => `<option>${p}</option>`).join("");
  if (available.length) await loadModels(available[0]);
}
$("provider").onchange = (e) => loadModels(e.target.value);

async function loadModels(provider) {
  try {
    const { models } = await api(`/api/chat/providers/${provider}/models`);
    $("model").innerHTML = models.map((m) => `<option>${m}</option>`).join("");
  } catch {
    $("model").innerHTML = "<option>(none)</option>";
  }
}

$("newSession").onclick = async () => {
  const s = await api("/api/chat/sessions", {
    method: "POST",
    body: JSON.stringify({ title: "New voyage", model: $("model").value }),
  });
  state.sessionId = s.id;
  $("messages").innerHTML = "";
};

$("sendBtn").onclick = async () => {
  if (!state.sessionId) await $("newSession").onclick();
  const content = $("chatInput").value.trim();
  if (!content) return;
  $("chatInput").value = "";
  addMsg("user", content);
  const reply = addMsg("assistant", "");
  const res = await fetch(`/api/chat/sessions/${state.sessionId}/send`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({
      provider: $("provider").value,
      model: $("model").value,
      content,
      stream: true,
    }),
  });
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    reply.textContent += dec.decode(value);
    $("messages").scrollTop = $("messages").scrollHeight;
  }
};

function addMsg(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;
  $("messages").appendChild(div);
  return div;
}

// --- agent ---
$("runBtn").onclick = async () => {
  $("agentOut").innerHTML = "<p class='muted'>Running…</p>";
  try {
    const r = await api("/api/agent/run", {
      method: "POST",
      body: JSON.stringify({
        provider: $("provider").value,
        model: $("model").value,
        task: $("task").value,
      }),
    });
    $("agentOut").innerHTML = r.steps
      .map((s) => `<div class="step ${s.kind}">${s.kind}${s.tool ? " · " + s.tool : ""}: ${escapeHtml(s.detail)}</div>`)
      .join("");
  } catch (e) {
    $("agentOut").innerHTML = `<p class="muted">Error: ${e.message}</p>`;
  }
};

// --- memory ---
$("rememberBtn").onclick = async () => {
  await api("/api/memory", { method: "POST", body: JSON.stringify({ text: $("memText").value }) });
  $("memText").value = "";
  loadMemory();
};
$("recallBtn").onclick = async () => {
  const items = await api(`/api/memory/recall?q=${encodeURIComponent($("recallQ").value)}`);
  renderMem(items);
};
async function loadMemory() {
  renderMem(await api("/api/memory"));
}
function renderMem(items) {
  $("memList").innerHTML = items
    .map((m) => `<li><span>${escapeHtml(m.text)}</span><button onclick="forgetMem('${m.id}')">forget</button></li>`)
    .join("");
}
window.forgetMem = async (id) => {
  await api(`/api/memory/${id}`, { method: "DELETE" });
  loadMemory();
};

function escapeHtml(s) {
  return String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
}

// auto-enter if we already have a token
if (state.token) {
  api("/api/auth/me")
    .then((me) => {
      $("who").textContent = me.username;
      enterApp();
    })
    .catch(() => localStorage.removeItem("nostos_token"));
}
