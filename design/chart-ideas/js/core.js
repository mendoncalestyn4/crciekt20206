// The toolbox for the chart ideas (mock-ups only, never site code): the site's own tiles, fonts and colours, and small
// helpers for drawing. Every idea registers itself in IDEAS; drawIdea(key) draws one tile on an empty page.
window.IDEAS = {};
window.ideaErrors = [];
(function () {
  const F = { NUM: "'Space Grotesk'", TXT: "Inter", BIG: "'Bebas Neue'" };
  const alpha = (hex, a) => {
    const h = hex.replace("#", ""), n = parseInt(h.length === 3 ? h.split("").map((x) => x + x).join("") : h, 16);
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
  };
  const surname = (n) => String(n).replace(/^\S+ /, "");
  const ordinal = (n) => { const s = ["th", "st", "nd", "rd"], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); };
  const lin = (c, a0, a1, horizontal) => ({ type: "linear", x: 0, y: 0, x2: horizontal ? 1 : 0, y2: horizontal ? 0 : 1,
    colorStops: [{ offset: 0, color: alpha(c, a0) }, { offset: 1, color: alpha(c, a1) }] });
  const logo = (team, size) => `/api/logo/team/${encodeURIComponent(team)}.png?size=${size}&page=light`;
  const ink = {};   // filled when drawing
  // SVG words and shapes as strings
  const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" font-family="${o.f || F.TXT}" font-size="${o.z || 13}" font-weight="${o.w || 600}" fill="${o.c || ink.t.ink}" text-anchor="${o.a || "start"}"${o.ls ? ` letter-spacing="${o.ls}"` : ""}${o.r ? ` transform="rotate(${o.r} ${x} ${y})"` : ""}${o.op ? ` opacity="${o.op}"` : ""}>${s}</text>`;
  const R = (x, y, w, h, o = {}) => `<rect x="${x}" y="${y}" width="${Math.max(0, w)}" height="${Math.max(0, h)}" rx="${o.rx ?? 8}" fill="${o.c || "none"}"${o.op ? ` opacity="${o.op}"` : ""}${o.s ? ` stroke="${o.s}" stroke-width="${o.sw || 1.5}"` : ""}${o.d ? ` stroke-dasharray="${o.d}"` : ""}${o.flt ? ` filter="url(#${o.flt})"` : ""}/>`;
  const L = (x1, y1, x2, y2, o = {}) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${o.c || ink.t.edge}" stroke-width="${o.w || 1.5}"${o.d ? ` stroke-dasharray="${o.d}"` : ""}${o.cap ? ` stroke-linecap="round"` : ""}${o.op ? ` opacity="${o.op}"` : ""}/>`;
  const C = (x, y, r, o = {}) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${o.c || "none"}"${o.s ? ` stroke="${o.s}" stroke-width="${o.sw || 2}"` : ""}${o.op ? ` opacity="${o.op}"` : ""}${o.flt ? ` filter="url(#${o.flt})"` : ""}/>`;
  const P = (d, o = {}) => `<path d="${d}" fill="${o.c || "none"}"${o.s ? ` stroke="${o.s}" stroke-width="${o.sw || 2}"` : ""}${o.cap ? ` stroke-linecap="round" stroke-linejoin="round"` : ""}${o.d ? ` stroke-dasharray="${o.d}"` : ""}${o.op ? ` opacity="${o.op}"` : ""}${o.flt ? ` filter="url(#${o.flt})"` : ""}/>`;
  const svg = (w, h, body) => {
    const t = ink.t;
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="display:block;overflow:visible"><defs>
      <filter id="glow" x="-150%" y="-150%" width="400%" height="400%"><feDropShadow dx="0" dy="0" stdDeviation="7" flood-color="${t.gold}" flood-opacity="0.55"/></filter>
      <filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0f1b2d" flood-opacity="0.18"/></filter>
      <pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="9" height="9" fill="${alpha(t.dim, 0.14)}"/><rect width="4" height="9" fill="${alpha(t.dim, 0.42)}"/></pattern>
      <linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${ink.c1}" stop-opacity="1"/><stop offset="1" stop-color="${ink.c1}" stop-opacity=".78"/></linearGradient>
      <linearGradient id="g2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${ink.c2}" stop-opacity="1"/><stop offset="1" stop-color="${ink.c2}" stop-opacity=".78"/></linearGradient>
      </defs>${body}</svg>`;
  };
  const width = (s, z, f) => { const c = width.c || (width.c = document.createElement("canvas").getContext("2d")); c.font = `600 ${z}px ${f || F.TXT}`; return c.measureText(s).width; };
  const pillHtml = (bg, words, fg = "#fff") => `<span style="display:inline-block;background:${bg};color:${fg};border-radius:14px;padding:5px 12px;font:700 13px ${F.TXT}">${words}</span>`;
  const AX = (t) => ({ axisLabel: { color: t.dim, fontFamily: "Inter", fontSize: 14 }, axisLine: { lineStyle: { color: t.edge } },
    splitLine: { lineStyle: { color: t.edge, opacity: 0.55 } }, axisTick: { show: false } });
  const img = (team, x, y, s, o = {}) => `<image href="${logo(team, Math.round(s * 2))}" x="${x - s / 2}" y="${y - s / 2}" width="${s}" height="${s}"${o.op ? ` opacity="${o.op}"` : ""}/>`;
  const arcPath = (cx, cy, r, a0, a1) => { const p = (a) => [cx + r * Math.cos(a), cy + r * Math.sin(a)], [x0, y0] = p(a0), [x1, y1] = p(a1); return `M ${x0} ${y0} A ${r} ${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1} ${y1}`; };
  const wedge = (cx, cy, r0, r1, a0, a1) => { const p = (r, a) => `${cx + r * Math.cos(a)} ${cy + r * Math.sin(a)}`, big = a1 - a0 > Math.PI ? 1 : 0; return `M ${p(r1, a0)} A ${r1} ${r1} 0 ${big} 1 ${p(r1, a1)} L ${p(r0, a1)} A ${r0} ${r0} 0 ${big} 0 ${p(r0, a0)} Z`; };
  const smooth = (pts) => pts.reduce((d, [x, y], i) => { if (!i) return `M ${x} ${y}`; const [px, py] = pts[i - 1], mx = (px + x) / 2; return `${d} C ${mx} ${py} ${mx} ${y} ${x} ${y}`; }, "");
  const SHORT = { England: "ENG", India: "IND", Pakistan: "PAK", "Sri Lanka": "SL", "West Indies": "WI", Australia: "AUS", "South Africa": "SA", "New Zealand": "NZ", Ireland: "IRE", Afghanistan: "AFG" };
  window.IDEA = { img, arcPath, wedge, smooth, SHORT, F, alpha, surname, ordinal, lin, logo, ink, T, R, L, C, P, svg, width, pillHtml, AX };

  // one idea's tile, drawn on its own page: title, chart, what it shows and the wow
  window.drawIdea = function (key, d, x, t) {
    document.getElementById("ideas")?.remove();
    const team1 = d.win.team1, team2 = d.win.team2, c1 = t.led, c2 = t.blue;
    Object.assign(ink, { t, c1, c2, team1, team2, colourOf: (team) => (team === team1 ? c1 : c2) });
    const idea = window.IDEAS[key];
    const root = document.createElement("div");
    root.id = "ideas";
    root.style.cssText = `position:absolute;left:0;top:0;width:1420px;padding:26px;background:${t.page};z-index:99999;display:grid;grid-template-columns:repeat(12,1fr);gap:22px`;
    const el = document.createElement("div");
    el.className = "t"; el.id = "idea-tile"; el.style.gridColumn = `span ${idea.span || 12}`;
    const INSIGHT = {"1AC": "South Africa were ahead almost all the way: Bruyns put them on top, India were in ruins at 97/6, then Sharma & Gopal's 67 (the biggest swing, 95% to 66%) nearly stole it.", "1A": "South Africa were ahead almost all the way. The biggest swing before the finish was Sharma & Gopal's 67, which cut their chance from 95% to 66%.", "1B": "three moments decided it: the super over, Sharma & Gopal's 67 and Bruyns & Mulder's 50.", "1C": "the match in seven steps: Bruyns put South Africa on top, India were in ruins at 97/6, then Sharma & Gopal nearly stole it.", "1D": "press ▶ and it plays back wicket by wicket. Here it's paused at India 164/7, the closest India came in the chase.", "2A": "the biggest stand of the match (outlined) was India's 67 from 97/6. Bruyns was in for every South African stand that was broken.", "2B": "South Africa won 5 of the 7 partnerships both sides had, but India's 5th, 7th and 8th wickets kept them level.", "2C": "Bruyns was in for 184 of South Africa's 190 runs; Sharma was in for India's last 114.", "2D": "India's 7th wicket was worth 7.4 usual ones, South Africa's opening stand 4.4.", "3A": "India were 98 runs behind at 4 down, and still caught up.", "3B": "India went from 64 below the usual at 4 down to 37 above it at 7 down: a turnaround of 101 runs.", "3C": "India collapsed to 22/4 (4 wickets for 22), then put on 168 while losing only 3 more.", "3D": "India lost three wickets at 21 and 22; every South African wicket fell at 66 or later.", "4A": "Wessels and King were the best value: 2 wickets each at about 6 an over. Sharma took the most, 3, but at 10 an over.", "4B": "Wessels bowled the most dot balls (14 of 24), Mulder the fewest (3).", "4C": "Sharma got the one that mattered most, Bruyns for 95; Alder got India's biggest, Verma for 54.", "4D": "King had the best day against their usual, 3.1 an over cheaper. Alder went for 8.4 an over more (from only 3 games before).", "5A": "nearly all of it came from the finish: 6.5 of the 7.8. A usual T20I is rated 2.7.", "5B": "only 24 of your 1,042 T20Is have been more exciting than this one.", "5C": "almost flat while India sank from 21/3 to 97/6, then the two biggest beats at the very end.", "5D": "it was a finish-line thriller: a perfect 10 for the finish, nothing for the stakes or a comeback.", "6A": "the big wickets reach out furthest: Bruyns for 95 (bowled by Sharma) and Verma for 54 (lbw to Alder).", "6B": "India's bowlers hit the stumps four times; South Africa's had five caught.", "6C": "all six wickets India took were bowled or lbw; five of the seven South Africa took were caught.", "6D": "South Africa were bowled three times as often as sides usually are, and not one of them was caught.", "7A": "the best run was 3 wins in a row v India in July and August; the worst, 5 defeats in a row v Pakistan.", "7B": "it's been downhill: 7 more defeats than wins, and the only time England were ahead was after the first match.", "7C": "the Tests carry the side (58% won); ODIs (33%) and T20Is (27%) drag it down.", "7D": "September was the worst month: 1 won, 5 lost. August and October were the only ones without a defeat.", "8A": "the Tests are hot (75% of the last five won); the white-ball sides are only warm (40%), but both are rising.", "8B": "the Tests took off from July; ODIs only climbed to 40% in November, and T20Is in March.", "8C": "each row is one reading of the form: the Tests went from 80% to 75%, both white-ball sides from 20% to 40%.", "9A": "the furthest ahead was 17% in an ODI v Sri Lanka; the furthest behind, 32% in a Test v Pakistan.", "9B": "most white-ball matches sit close to the line: England were in them, but usually finished just under it.", "9C": "England have won 2 of their last 6 matches, both chasing.", "10A": "England won one of the last five series (the Tests v West Indies), shared one and lost three.", "10B": "West Indies took it 2–1: the first match and the decider, with England's win in between.", "10D": "England's only series win here, the Tests v West Indies, came down to 2 runs and 8 runs: it could easily have gone the other way.", "10C": "England have won 3 of 12 series this season, and all three were in Tests."};
    const PLAIN = { "What it shows:": "How to read it:", "What's new:": "How to read it:", "The wow:": "What it tells you:" };
    const val = (v) => (typeof v === "function" ? v() : v); const notes = (idea.notes(d, x, t) || []).map(([k, v]) => [k, val(v)]).map(([k, v], i) => [PLAIN[k] || k, i && INSIGHT[key] ? INSIGHT[key] : v]).map(([k, v]) => `<div class="note" style="margin-top:6px"><b>${k}</b> ${v}</div>`).join("");
    el.innerHTML = `<div style="font:700 13px Inter;letter-spacing:.14em;color:${c1};text-transform:uppercase;margin:0 0 4px">${key} · idea</div>
      <div class="tt"><span class="tlw"><span class="tl">${typeof idea.title === "function" ? idea.title(d, x, t) : idea.title}</span></span>${idea.right ? `<span class="tr">${typeof idea.right === "function" ? idea.right(d, x, t) : idea.right}</span>` : ""}</div>
      ${idea.pick === null ? "" : `<div style="display:flex;gap:8px;align-items:center;margin:10px 0 2px">${(idea.picks || ["Overall", "Tests", "ODIs", "T20Is"]).map((p) => { const on = (idea.pick || "Overall").split("+").includes(p); return `<span style="border:1.5px solid ${on ? c1 : t.edge};background:${on ? c1 : "#fff"};color:${on ? "#fff" : t.soft};border-radius:999px;padding:5px 15px;font:600 14.5px Inter">${p}</span>`; }).join("")}<span style="font:500 13px Inter;color:${t.dim};margin-left:6px">or tick any together</span></div>`}
      <div class="chart" style="${idea.h ? `height:${idea.h}px;` : ""}margin-top:10px"></div>${notes}`;
    root.appendChild(el);
    document.body.appendChild(root);
    const box = el.querySelector(".chart");
    try { idea.draw(box, d, x, t); } catch (e) { window.ideaErrors.push(`${key}: ${e.message} ${(e.stack || "").split("\n").slice(1, 3).join(" | ")}`); }
    return window.ideaErrors.length;
  };
  window.chartIn = (box, o, w, h) => {
    if (w || h) { const inner = document.createElement("div"); inner.style.cssText = `width:${w || box.clientWidth}px;height:${h || box.clientHeight}px`; box.appendChild(inner); box = inner; }
    const c = echarts.init(box, null, { renderer: "svg" }); c.setOption({ animation: false, ...o }); return c;
  };
})();
