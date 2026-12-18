const loginCard = document.querySelector("#loginCard");
const dashboard = document.querySelector("#dashboard");
let csrfToken = "";

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (csrfToken && ["POST", "PUT", "PATCH", "DELETE"].includes((options.method || "GET").toUpperCase())) {
    headers.set("X-CSRF-Token", csrfToken);
  }
  const response = await fetch(path, {
    credentials: "same-origin",
    ...options,
    headers,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || "Request failed");
  return body;
}

async function loadEntries() {
  const data = await api("/api/admin/entries");
  document.querySelector("#entryRows").innerHTML = data.entries.map((entry) => `
    <tr>
      <td>${entry.id}</td>
      <td>${escapeHtml(entry.campaign)}</td>
      <td>${escapeHtml(entry.name)}</td>
      <td>${escapeHtml(entry.phone)}</td>
      <td>${escapeHtml(entry.created_at)}</td>
    </tr>
  `).join("");
}

function escapeHtml(value) {
  const element = document.createElement("span");
  element.textContent = String(value);
  return element.innerHTML;
}

async function checkAuth() {
  try {
    await api("/api/admin/me");
    loginCard.classList.add("hidden");
    dashboard.classList.remove("hidden");
    await loadEntries();
  } catch {
    loginCard.classList.remove("hidden");
    dashboard.classList.add("hidden");
  }
}

document.querySelector("#loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  try {
    const login = await api("/api/admin/login", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        username: form.get("username"),
        password: form.get("password"),
      }),
    });
    csrfToken = login.csrf || "";
    await checkAuth();
  } catch (error) {
    alert(error.message);
  }
});

document.querySelector("#logoutButton").addEventListener("click", async () => {
  await api("/api/admin/logout", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"});
  csrfToken = "";
  await checkAuth();
});

document.querySelector("#drawButton").addEventListener("click", async () => {
  try {
    const data = await api("/api/admin/draw", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        campaign: document.querySelector("#campaignName").value,
        count: Number(document.querySelector("#winnerCount").value),
      }),
    });
    alert(data.winners.map((winner) => `${winner.name} (${winner.phone})`).join("\n") || "কোনো অংশগ্রহণ নেই");
  } catch (error) {
    alert(error.message);
  }
});

checkAuth();
