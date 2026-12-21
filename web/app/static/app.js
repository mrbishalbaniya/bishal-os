const $ = (s) => document.querySelector(s);
let status = null;

async function api(path, body) {
  const headers = { "Content-Type": "application/json" };
  const token = sessionStorage.getItem("adminToken");
  if (token) headers["X-Admin-Token"] = token;
  const r = await fetch(path, body
    ? { method: "POST", headers, body: JSON.stringify(body) }
    : { headers });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401) {
    const t = prompt("Admin token required:");
    if (t) { sessionStorage.setItem("adminToken", t); return api(path, body); }
  }
  if (!r.ok) throw new Error(data.error || ("HTTP " + r.status));
  return data;
}

const gb = (b) => b == null ? "missing" : (b / 1e9).toFixed(2) + " GB";

function render() {
  if (!status) return;
  const nav = $("#navStatus");
  if (nav) nav.innerHTML = status.running
    ? `<i class="dot ok"></i><span>Running — ${status.mode}</span>`
    : `<i class="dot"></i><span>Stopped</span>`;
  const pills = [
    status.running ? [`Running — ${status.mode}`, "ok"] : ["Stopped", ""],
    status.kvm ? ["KVM acceleration", "ok"] : ["No KVM — slow emulation", "warn"],
    [`${status.cpus} CPU · ${status.ram_mb / 1024} GB RAM · ${status.firmware.toUpperCase()}`, ""],
    [`ISO ${gb(status.iso.bytes)}`, status.iso.bytes ? "ok" : "bad"],
    [`Disk ${status.disk.bytes ? gb(status.disk.bytes) + " used" : "not created"} / ${status.disk.size}`,
     status.disk.bytes ? "ok" : "warn"],
  ];
  $("#pills").innerHTML = pills.map(([t, c]) => `<span class="pill ${c}">${t}</span>`).join("");
  document.querySelectorAll(".mode").forEach((b) => {
    b.disabled = status.running;
    b.classList.toggle("active", status.running && b.dataset.mode === status.mode);
  });
  $("#stop").disabled = !status.running;
  $("#fullscreen").disabled = !status.running;
  $("#reset").disabled = status.running;
  const frame = $("#screen");
  if (status.running && !frame.src) frame.src = status.vnc_path;
  if (!status.running && frame.src) frame.removeAttribute("src");
  $("#screenWrap").classList.toggle("hidden", !status.running);
  $("#placeholder").classList.toggle("hidden", status.running);
}

async function refresh() {
  try { status = await api("/api/status"); render(); }
  catch (e) { $("#msg").textContent = e.message; }
}

document.querySelectorAll(".mode").forEach((b) => b.addEventListener("click", async () => {
  $("#msg").textContent = "Starting " + b.dataset.mode + "…";
  try { status = await api("/api/start", { mode: b.dataset.mode }); $("#msg").textContent = ""; }
  catch (e) { $("#msg").textContent = e.message; }
  render(); refreshLog();
}));

$("#stop").addEventListener("click", async () => {
  $("#msg").textContent = "Shutting down…";
  try { status = await api("/api/stop", {}); $("#msg").textContent = ""; }
  catch (e) { $("#msg").textContent = e.message; }
  render(); refreshLog();
});

$("#reset").addEventListener("click", async () => {
  if (!confirm("Wipe the virtual disk and UEFI settings? Installed system will be gone.")) return;
  try { status = await api("/api/reset-disk", { confirm: "RESET" }); }
  catch (e) { $("#msg").textContent = e.message; }
  render();
});

$("#fullscreen").addEventListener("click", () => $("#screenWrap").requestFullscreen?.());

async function refreshLog() {
  try { $("#log").textContent = (await api("/api/logs")).log || "—"; } catch {}
}
refresh(); refreshLog();
setInterval(refresh, 3000);
setInterval(refreshLog, 10000);
