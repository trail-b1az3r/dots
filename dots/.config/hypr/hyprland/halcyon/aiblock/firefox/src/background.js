/* aiblock background: owns the native port, fetches image bytes, caches verdicts per URL. */
"use strict";
const HOST = "aiblock";
let port = null;
let nextId = 1;
const pending = new Map();        // id -> {resolve, reject, timer}
const cache = new Map();          // key -> Promise<result>
const CACHE_MAX = 3000;
let settings = Object.assign({}, AIBLOCK_DEFAULTS);
let hostState = { connected: false, error: null };

browser.storage.local.get(AIBLOCK_DEFAULTS).then(s => { settings = s; });
browser.storage.onChanged.addListener((ch) => {
  for (const k in ch) settings[k] = ch[k].newValue;
  cache.clear();
});

function connect() {
  if (port) return port;
  port = browser.runtime.connectNative(HOST);
  hostState = { connected: true, error: null };
  port.onMessage.addListener((msg) => {
    const p = pending.get(msg.id);
    if (!p) return;
    pending.delete(msg.id);
    clearTimeout(p.timer);
    msg.ok ? p.resolve(msg) : p.reject(new Error(msg.error || "host error"));
  });
  port.onDisconnect.addListener((p) => {
    const err = (p && p.error && p.error.message) || "native host disconnected";
    hostState = { connected: false, error: err };
    port = null;
    for (const [, q] of pending) { clearTimeout(q.timer); q.reject(new Error(err)); }
    pending.clear();
  });
  return port;
}

function call(msg, timeoutMs) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    // first call may wait for the one-time install + model load
    const timer = setTimeout(() => { pending.delete(id); reject(new Error("timeout")); }, timeoutMs || 120000);
    pending.set(id, { resolve, reject, timer });
    try { connect().postMessage(Object.assign({ id }, msg)); }
    catch (e) { clearTimeout(timer); pending.delete(id); reject(e); }
  });
}

function toBase64(buf) {
  const bytes = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

// one scan at a time keeps the host (and CPU) responsive; the host itself is single-threaded anyway
let chain = Promise.resolve();
function queued(fn) { const p = chain.then(fn, fn); chain = p.catch(() => {}); return p; }

async function scan(req) {
  let b64 = req.data;
  if (!b64) {
    const r = await fetch(req.url, { credentials: "include", cache: "force-cache" });
    if (!r.ok) throw new Error("fetch " + r.status);
    const type = r.headers.get("content-type") || "";
    if (type.includes("svg")) return { ok: true, skipped: "svg" };
    const buf = await r.arrayBuffer();
    if (buf.byteLength > 25 * 1024 * 1024) return { ok: true, skipped: "too large" };
    b64 = toBase64(buf);
  }
  return queued(() => call({
    op: "scan", data: b64,
    want_ai: settings.blockAI, want_nsfw: settings.blockNSFW,
    nsfw_threshold: settings.nsfwThreshold, nsfw_classes: settings.nsfwClasses,
    want_censored: settings.nsfwMode === "boxes", ai_model: settings.aiModel
  }));
}

browser.runtime.onMessage.addListener((msg, sender) => {
  if (msg.type === "scan") {
    const key = msg.url || ("data:" + msg.data.length + ":" + msg.data.slice(0, 64) + msg.data.slice(-64));
    if (!cache.has(key)) {
      if (cache.size > CACHE_MAX) cache.delete(cache.keys().next().value);
      const p = scan(msg).catch(e => { cache.delete(key); return { ok: false, error: String(e.message || e) }; });
      cache.set(key, p);
    }
    return cache.get(key);
  }
  if (msg.type === "status") {
    return call({ op: "ping" }, 5000)
      .then(r => ({ connected: true, loaded: r.loaded, version: r.version }))
      .catch(e => ({ connected: false, error: String(e.message || e) }));
  }
  if (msg.type === "settings") return Promise.resolve(settings);
  return false;
});

// update the toolbar badge with the number of covered images on the active tab
browser.runtime.onMessage.addListener((msg, sender) => {
  if (msg.type === "count" && sender.tab) {
    const action = browser.browserAction || browser.action;
    action.setBadgeText({ tabId: sender.tab.id, text: msg.n ? String(msg.n) : "" });
  }
});
