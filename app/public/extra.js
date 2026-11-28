/* Small additions loaded after the main script. */

/* Fact chips show the number, not the fact id.
   Every chip still opens the same popup (value, definition, as-of, source, id) on click.
   When the number is written right before its chip ("3,600 [chip]" or "**85.9%** [chip]"),
   the number moves into the chip so it isn't shown twice. */
(function () {
  const TOKEN = String.raw`(?:₹\s?)?-?\d[\d,]*(?:\.\d+)?\s?(?:%|k|L|lakh| pts| points)?`;
  const NUM_END = new RegExp(TOKEN + String.raw`\s*$`, "i");
  const NUM_ONLY = new RegExp(String.raw`^\s*` + TOKEN + String.raw`\s*$`, "i");

  // does the written number match the fact (allowing rounding, %, lakh and k)?
  function matches(token, f) {
    if (!f || typeof f.value !== "number") return false;
    const raw = token.replace(/[₹,\s]/g, "").toLowerCase();
    let n = parseFloat(raw);
    if (isNaN(n)) return false;
    const scaled = /(lakh|l)$/.test(raw) ? 1e5 : /k$/.test(raw) ? 1e3 : 1;
    n *= scaled;
    const v = f.value, cands = [v, Math.abs(v)];
    if (f.unit === "pct") cands.push(v * 100, Math.abs(v * 100));
    const dec = ((raw.match(/\.(\d+)/) || [])[1] || "").length;
    const tol = (0.5 * Math.pow(10, -dec) + 1e-9) * scaled;
    return cands.some(c => Math.abs(c - n) <= tol);
  }

  function isChip(n) { return n && n.nodeType === 1 && n.classList.contains("chip"); }
  function isBold(n) { return n && n.nodeType === 1 && /^(B|STRONG)$/.test(n.tagName); }

  function label(btn) {
    btn.dataset.lab = "1";
    const id = btn.dataset.fact, f = S.facts[id];
    btn.title = `${id}${f && f.evidence ? " · " + f.evidence : ""}: click for the definition and source`;
    let shown = null, prev = btn.previousSibling;
    if (prev && prev.nodeType === 3 && !prev.textContent.trim()) prev = prev.previousSibling;   // skip a lone space
    if (prev && prev.nodeType === 3) {                     // "... 3,600 [chip]"
      const t = prev.textContent.replace(/\[\s*$/, ""), m = t.match(NUM_END);
      if (m && matches(m[0], f)) { shown = m[0].trim(); prev.textContent = t.slice(0, m.index); }
    } else if (isBold(prev) && NUM_ONLY.test(prev.textContent) && matches(prev.textContent, f)) {   // "**85.9%** [chip]"
      shown = prev.textContent.trim(); prev.replaceWith(document.createTextNode(""));
      btn.classList.add("bold");
    }
    if (shown) { btn.textContent = shown; btn.classList.add("val"); }        // the number itself is the link
    else if (f && f.metric) btn.textContent = fmt(f);                         // a small tag showing the value
  }

  // remove the "[", "]" and ", " the reply wrote around ids
  function tidy(btn) {
    const p = btn.previousSibling, n = btn.nextSibling;
    if (p && p.nodeType === 3) p.textContent = p.textContent.replace(/\[\s*$/, "");
    if (n && n.nodeType === 3) {
      if (/^\s*,\s*$/.test(n.textContent) && isChip(n.nextSibling)) n.textContent = " ";
      else n.textContent = n.textContent.replace(/^\s*\]/, "");
    }
  }

  function scan(root) {
    if (!root.querySelectorAll || typeof S === "undefined") return;
    const fresh = [...root.querySelectorAll("button.chip[data-fact]:not([data-lab])")];
    fresh.forEach(label);
    fresh.forEach(tidy);
  }

  const css = document.createElement("style");
  css.textContent = ".chip.val{font:inherit;font-size:.95em;padding:0 5px;line-height:1.45;text-decoration:underline dotted;text-underline-offset:3px}.chip.val.bold{font-weight:700}";
  document.head.appendChild(css);

  let queued = false;
  new MutationObserver(() => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; scan(document); });
  }).observe(document.body, {childList: true, subtree: true});
  scan(document);
})();
