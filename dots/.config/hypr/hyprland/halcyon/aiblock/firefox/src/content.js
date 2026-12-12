/* aiblock content script: finds images and banners, asks the background for verdicts, replaces hits with solid colour. */
(async function () {
  "use strict";
  if (window.__aiblock) return;
  window.__aiblock = true;

  const S = await browser.runtime.sendMessage({ type: "settings" });
  if (!S.enabled || (!S.blockAI && !S.blockNSFW) || aiblockHostExcluded(location.hostname, S.extraExcluded)) return;

  const MARK = "data-aiblock";
  const seen = new WeakMap();     // element -> url checked
  let covered = 0;
  let ourEdit = () => {};

  const style = document.createElement("style");
  style.textContent = `[${MARK}="pending"]{visibility:hidden!important}`;
  if (S.hidePending) (document.head || document.documentElement).appendChild(style);

  function isTransparent(c) {
    return !c || c === "transparent" || /rgba\(.*,\s*0\)$/.test(c);
  }
  // colour of whatever is visually behind the element
  function surroundColor(el) {
    let n = el.parentElement;
    while (n) {
      const c = getComputedStyle(n).backgroundColor;
      if (!isTransparent(c)) return c;
      n = n.parentElement;
    }
    const root = getComputedStyle(document.documentElement).backgroundColor;
    if (!isTransparent(root)) return root;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "rgb(28,27,34)" : "rgb(255,255,255)";
  }

  function bgUrl(el) {
    const b = getComputedStyle(el).backgroundImage;
    if (!b || b === "none") return null;
    const m = b.match(/url\(["']?([^"')]+)["']?\)/);
    return m ? m[1] : null;
  }

  function bigEnough(el) {
    const r = el.getBoundingClientRect();
    return r.width >= S.minSize && r.height >= S.minSize;
  }

  function solid(el, kind, color) {
    if (el.tagName === "IMG") {
      el.removeAttribute("srcset");
      el.style.setProperty("object-position", "-100000px -100000px", "important");
      el.style.setProperty("background", color, "important");
    } else {
      el.style.setProperty("background-image", "none", "important");
      el.style.setProperty("background-color", color, "important");
    }
    el.setAttribute(MARK, kind);
    ourEdit(el);
    el.title = kind === "ai" ? "Hidden by aiblock: AI-generated image" : "Hidden by aiblock";
  }

  function censored(el, dataUrl) {
    if (el.tagName === "IMG") {
      el.removeAttribute("srcset");
      if (el.parentElement && el.parentElement.tagName === "PICTURE")
        el.parentElement.querySelectorAll("source").forEach(s => s.remove());
      el.src = dataUrl;
      seen.set(el, dataUrl);
    } else {
      el.style.setProperty("background-image", `url("${dataUrl}")`, "important");
    }
    el.setAttribute(MARK, "nsfw");
    ourEdit(el);
  }

  async function urlPayload(url) {
    if (url.startsWith("blob:")) {   // page-owned blobs can't be fetched from the background
      const buf = await (await fetch(url)).arrayBuffer();
      let s = ""; const b = new Uint8Array(buf);
      for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
      return { data: btoa(s) };
    }
    if (url.startsWith("data:")) return { data: url.slice(url.indexOf(",") + 1), inline: true };
    return { url: new URL(url, location.href).href };
  }

  async function check(el, url) {
    if (!url || seen.get(el) === url) return;
    if (url.startsWith("data:") && url.length < 2000) return;   // tiny inline placeholders/icons
    if (/\.svg(\?|#|$)/i.test(url) || url.startsWith("data:image/svg")) return;
    seen.set(el, url);
    if (S.hidePending) el.setAttribute(MARK, "pending");
    let r;
    try {
      r = await browser.runtime.sendMessage(Object.assign({ type: "scan" }, await urlPayload(url)));
    } catch (e) { r = { ok: false, error: String(e) }; }
    if (seen.get(el) !== url) return;   // src changed meanwhile
    if (el.getAttribute(MARK) === "pending") el.removeAttribute(MARK);
    if (!r || !r.ok || r.skipped) return;

    const color = S.colorSource === "edge" && r.edge ? r.edge : surroundColor(el);
    if (S.blockAI && r.ai != null && r.ai >= S.aiThreshold) { solid(el, "ai", color); bump(); return; }
    if (S.blockNSFW && r.nsfw && r.nsfw.length) {
      if (S.nsfwMode === "boxes" && r.censored) censored(el, r.censored);
      else solid(el, "nsfw", color);
      bump();
    }
  }

  function bump() { covered++; browser.runtime.sendMessage({ type: "count", n: covered }).catch(() => {}); }

  function consider(el) {
    if (!(el instanceof Element) || el.hasAttribute(MARK) && el.getAttribute(MARK) !== "pending") return;
    if (el.tagName === "IMG") {
      if (!el.complete) { el.addEventListener("load", () => consider(el), { once: true }); return; }
      if (bigEnough(el)) check(el, el.currentSrc || el.src);
      return;
    }
    if (!bigEnough(el)) return;
    const u = bgUrl(el);
    if (u) check(el, u);
  }

  // only look at things near the viewport
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { io.unobserve(e.target); consider(e.target); }
  }, { rootMargin: "800px" });

  const BG_CANDIDATES = "div,section,header,figure,a,span,li,article,aside,main,footer,td";
  function sweep(root) {
    if (root.tagName === "IMG") io.observe(root);
    root.querySelectorAll && root.querySelectorAll("img").forEach(i => io.observe(i));
    const els = root.querySelectorAll ? root.querySelectorAll(BG_CANDIDATES) : [];
    for (const el of els) {
      // cheap pre-filter before getComputedStyle: inline style or a class (banner/hero/cover/thumb/bg)
      if (el.style.backgroundImage || /banner|hero|cover|thumb|bg|background|header|image|img|poster|avatar/i.test(el.className && el.className.baseVal === undefined ? el.className : ""))
        io.observe(el);
    }
  }

  function restore(el) {
    el.removeAttribute(MARK);
    ["object-position", "background", "background-image", "background-color"].forEach(p => el.style.removeProperty(p));
  }
  function handle(muts) {
    for (const m of muts) {
      if (m.type === "attributes") {
        const el = m.target;
        const url = el.tagName === "IMG" ? (el.currentSrc || el.src) : null;
        if (url && seen.get(el) === url) continue;           // nothing new
        if (el.hasAttribute(MARK) && el.getAttribute(MARK) !== "pending") restore(el);   // page swapped the image
        seen.delete(el);
        io.observe(el);
      } else for (const n of m.addedNodes) if (n.nodeType === 1) sweep(n);
    }
  }
  // our own edits (srcset removal, censored src) must not look like page changes
  ourEdit = (el) => handle(mo.takeRecords().filter(r => r.target !== el));
  const mo = new MutationObserver(handle);
  sweep(document);
  mo.observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["src", "srcset"] });
})();
