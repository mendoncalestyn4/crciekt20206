async (t) => {
  // The tile's copy as it goes into its saved picture, laid out in the page with letters a hair wider (as they come out on another computer): how many lines
  // each run of words takes, there and on the page. Gives the ones that differ (tests/test_web.py).
  const own = XMLSerializer.prototype.serializeToString; let got = "";
  XMLSerializer.prototype.serializeToString = function (x) { got = own.call(this, x); return got; };
  const click = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () {};      // (nothing is downloaded)
  t.querySelector(":scope > .savepic").click();
  for (let i = 0; i < 200 && !got; i++) await new Promise((r) => setTimeout(r, 50));
  XMLSerializer.prototype.serializeToString = own; setTimeout(() => { HTMLAnchorElement.prototype.click = click; }, 1500);
  const host = document.createElement("div"); host.style.cssText = "position:fixed;left:0;top:0;opacity:0;pointer-events:none"; host.innerHTML = got; document.body.appendChild(host);
  for (const x of host.querySelectorAll("*")) if (x instanceof HTMLElement) x.style.letterSpacing = `${(parseFloat(x.style.letterSpacing) || 0) + 0.05}px`;
  const runs = (root) => {
    const out = [], of = new Map(), w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (!/\S/.test(n.data) || n.parentElement.closest("svg, .savepic") || getComputedStyle(n.parentElement).visibility === "hidden") continue;
      let b = n.parentElement; while (getComputedStyle(b).display === "inline") b = b.parentElement;
      if (/flex|grid/.test(getComputedStyle(b).display)) { b = n; while (b.previousSibling && b.previousSibling.nodeType === 3) b = b.previousSibling; }      // (words side by side in a flex box are one piece)
      if (!of.has(b)) { of.set(b, { words: "", tops: [] }); out.push(of.get(b)); }
      const r = document.createRange(); r.selectNodeContents(n); const g = of.get(b); g.words += n.data;
      for (const q of r.getClientRects()) if (q.width > 0 && !g.tops.some(([a, z]) => Math.min(z, q.bottom) - Math.max(a, q.top) > 0.3 * Math.min(z - a, q.height))) g.tops.push([q.top, q.bottom]);
    }
    return out.map((g) => [g.words.replace(/\s+/g, " ").trim(), g.tops.length]);
  };
  const here = runs(t), there = runs(host.firstElementChild); host.remove();
  if (here.length !== there.length) return [`${here.length} runs of words on the page, ${there.length} in the picture`];
  return here.map((x, i) => [x, there[i]]).filter(([a, b]) => a[1] !== b[1]).map(([a, b]) => `"${a[0].slice(0, 70)}": ${a[1]} lines on the page, ${b[1]} in the picture`);
}
