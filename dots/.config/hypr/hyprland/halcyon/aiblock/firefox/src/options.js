const ids = Object.keys(AIBLOCK_DEFAULTS).filter(k => document.getElementById(k));
browser.storage.local.get(AIBLOCK_DEFAULTS).then(s => {
  for (const k of ids) {
    const el = document.getElementById(k);
    if (el.type === "checkbox") el.checked = s[k]; else el.value = s[k];
    el.addEventListener("change", () => {
      const v = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
      browser.storage.local.set({ [k]: v });
    });
  }
});
browser.runtime.sendMessage({ type: "status" }).then(r => {
  document.getElementById("status").textContent = r.connected
    ? `Helper connected (v${r.version})${r.loaded ? ", models loaded" : ""}.`
    : `Helper not reachable: ${r.error}. Run install.sh (it registers the native host), then restart Firefox.`;
});
