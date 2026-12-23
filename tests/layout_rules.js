// Nothing half empty, nothing too big or too small (the owner, 23 December: "too much space too big and fix it"; "if logos seem too small make
// them big, if they are too big make them small every page"). Measured in the page's own pixels, whatever the site's size:
//   foot  - a tile with more than 190px of nothing under what's in it (the 160 a line may stretch it, web/src/bricks.ts, and its own edge), a quarter of
//           the tile or more: a short box stretched beside a long one
//   side  - a table row more than 60px taller than anything in it
//   small - a logo under 28px: too small to tell which side it is
//   big   - a logo over 44px in a table's row, or over 124px anywhere but the board at the top of a page
//   split - a big number broken over two lines ("11 / 44"): the whole row of boxes twice as tall for it
//   head  - the search box anywhere but at the right end of the page's first line
//   room  - the room kept for a side with no logo that isn't a logo's size: the names beside it start further along than the others
//   none  - a side named in a table where the others have their logos, drawn without its own though there is one (a mark before the name hid it)
//   touch - two tiles one under the other with no room between them
//   lap   - two of the page's tiles lying over each other (the tiles are placed by web/src/bricks.ts)
() => {
  const out = [], zoom = parseFloat(getComputedStyle(document.documentElement).zoom || "1") || 1;
  const shown = (el) => { const r = el.getBoundingClientRect(), c = getComputedStyle(el); return r.width > 0 && r.height > 0 && c.visibility !== "hidden" && +c.opacity > 0.05; };
  const title = (el) => ((el.closest(".t")?.querySelector(".tl")?.textContent || el.closest(".t")?.textContent || "the page").trim().replace(/\s+/g, " ")).slice(0, 50);
  const foot = (root) => {       // how far down anything is drawn in a box: its text, pictures, charts and coloured shapes
    let b = -Infinity; const take = (r) => { if (r.width > 0 && r.height > 0) b = Math.max(b, r.bottom); }, box = root.getBoundingClientRect();
    const walk = (n) => { for (const c of n.childNodes) {
      if (c.nodeType === 3) { if (c.textContent.trim()) { const g = document.createRange(); g.selectNodeContents(c); for (const r of g.getClientRects()) take(r); } continue; }
      if (c.nodeType !== 1 || c.matches(".savepic")) continue;
      const r = c.getBoundingClientRect(), st = getComputedStyle(c);
      if (st.display === "contents") { walk(c); continue; }        // (a wrapper with no box of its own)
      if (!shown(c)) continue;
      if (c.matches("img, svg, canvas, input, select, button")) { take(r); continue; }
      if ((st.backgroundColor !== "rgba(0, 0, 0, 0)" || parseFloat(st.borderBottomWidth) > 0) && r.height < box.height * 0.9) take(r);
      walk(c); } };
    walk(root); return b;
  };
  for (const el of document.querySelectorAll(".t")) {
    if (!shown(el)) continue; const r = el.getBoundingClientRect(), b = foot(el); if (b === -Infinity) continue;
    const left = (r.bottom - b) / zoom, high = r.height / zoom;
    if (left > 190 && left > high / 4) out.push(`foot: ${title(el)}: ${Math.round(left)}px of nothing at the foot of ${Math.round(high)}px`);
  }
  for (const el of document.querySelectorAll("tbody tr")) {
    if (!shown(el)) continue; let most = 0;
    for (const c of el.cells) { let t = Infinity, b = -Infinity; const g = document.createRange(); g.selectNodeContents(c); for (const r of g.getClientRects()) if (r.height > 0) { t = Math.min(t, r.top); b = Math.max(b, r.bottom); } if (b > t) most = Math.max(most, b - t); }
    const h = el.getBoundingClientRect().height; if (most && (h - most) / zoom > 60) out.push(`row: ${title(el)}: a row of ${Math.round(h / zoom)}px for ${Math.round(most / zoom)}px (${el.textContent.trim().slice(0, 30)})`);
  }
  for (const el of document.querySelectorAll("img.lg, .lgx")) {
    if (!shown(el)) continue; const s = Math.round(el.getBoundingClientRect().height / zoom), who = el.getAttribute("title") || el.textContent, at = `${title(el)}: ${who}'s logo at ${s}px`;
    if (s < 28) out.push(`small: ${at}`);
    else if (el.closest("tbody") && s > 44) out.push(`big: ${at} in a table`);
    else if (s > 124 && !el.closest(".hero")) out.push(`big: ${at}`);
  }
  for (const el of document.querySelectorAll(".nm")) {
    if (!shown(el)) continue; const g = document.createRange(); g.selectNodeContents(el); const at = [...g.getClientRects()].filter((r) => r.width > 0).map((r) => r.top);
    if (at.length > 1 && Math.max(...at) - Math.min(...at) > 12) out.push(`split: ${title(el)}: ${el.textContent.trim().slice(0, 30)}`);
  }
  const head = document.querySelector(".head"), search = head?.querySelector(":scope > .pill"), h1 = head?.querySelector("h1");
  if (search && h1 && shown(search)) { const s = search.getBoundingClientRect(), h = head.getBoundingClientRect(); if (Math.abs(s.right - h.right) > 4 || s.top > h1.getBoundingClientRect().bottom) out.push("head: the search box isn't at the right end of the first line"); }
  for (const el of document.querySelectorAll(".lgslot")) {
    if (!shown(el)) continue; const w = el.getBoundingClientRect().width / zoom, asked = parseFloat(el.getAttribute("width"));
    if (!(Math.abs(w - asked) < 1.5)) out.push(`room: ${title(el)}: ${Math.round(w)}px kept for a logo of ${asked}px`);
  }
  const have = new Set(); try { const x = new XMLHttpRequest(); x.open("GET", "/api/logos", false); x.send(); for (const n of JSON.parse(x.responseText).teams) have.add(n); } catch { /* (a page without the site) */ }
  for (const el of document.querySelectorAll(".badged:not(.who) > span")) {
    if (!shown(el) || el.querySelector("img.lg")) continue;
    const said = (el.querySelector(".evn") ?? el).textContent.replace(/^[^\p{L}]+/u, "").replace(/(\s|[^\p{L}\p{N}).])+$/u, "");
    if (have.has(said)) out.push(`none: ${title(el)}: ${said} has a logo, not drawn`);
  }
  for (const grid of document.querySelectorAll(".grid")) {
    const inside = (el) => [...el.children].flatMap((c) => (getComputedStyle(c).display === "contents" ? inside(c) : [c]));
    const k = inside(grid).filter(shown).map((el) => [el, el.getBoundingClientRect()]);
    for (let i = 0; i < k.length; i++) for (let j = i + 1; j < k.length; j++) {
      const [a, p] = k[i], [b, q] = k[j]; if (getComputedStyle(a).position === "absolute" || getComputedStyle(b).position === "absolute") continue;
      const side = Math.min(p.right, q.right) - Math.max(p.left, q.left) > 2, room = (Math.max(p.top, q.top) - Math.min(p.bottom, q.bottom)) / zoom;
      if (side && room >= -2 / zoom && room < 8 && a.matches(".t") && b.matches(".t")) out.push(`touch: ${title(a)} and ${title(b)}: ${Math.round(room)}px between them`);
      if (side && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 2) out.push(`lap: ${title(a)} lies over ${title(b)}`);
    }
  }
  return out;
}
