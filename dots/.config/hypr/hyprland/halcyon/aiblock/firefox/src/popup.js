const cb = document.getElementById("enabled");
browser.storage.local.get(AIBLOCK_DEFAULTS).then(s => { cb.checked = s.enabled; });
cb.addEventListener("change", () => browser.storage.local.set({ enabled: cb.checked }));
document.getElementById("opts").onclick = () => browser.runtime.openOptionsPage();
browser.runtime.sendMessage({ type: "status" }).then(r => {
  document.getElementById("st").textContent = r.connected ? "helper connected" : "helper not reachable";
});
