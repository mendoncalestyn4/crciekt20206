(() => {
const COL = { Ireland: "#8a6d32", India: "#2f6fc4", "Sri Lanka": "#1f8a8a", England: "#7a55b8", "South Africa": "#3f8f4f", Zimbabwe: "#c0603a" };
const nm = (t) => t;
const INK = "#0f1b2d", DIM = "#54627a", EDGE = "#c9d3e6", GOOD = "#1f8159", BAD = "#c0453f", GOLD = "#8a6d32", ME = "Ireland";
const tint = (h, a) => { const n = parseInt(h.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" font-family="${o.f || "Inter"}" font-size="${o.z || 15}" font-weight="${o.w || 600}" fill="${o.c || INK}" text-anchor="${o.a || "start"}"${o.ls ? ` letter-spacing="${o.ls}"` : ""}${o.halo ? ` stroke="${o.halo}" stroke-width="${o.hw || 5}" paint-order="stroke" stroke-linejoin="round"` : ""}>${s}</text>`;
const B = (x, y, s, o = {}) => T(x, y, s, { f: "'Bebas Neue'", w: 400, ls: ".03em", z: 24, ...o }), N = (x, y, s, o = {}) => T(x, y, s, { f: "'Space Grotesk'", w: 700, z: 20, ...o });
const RR = (x, y, w, h, c, o = {}) => `<rect x="${x}" y="${y}" width="${Math.max(0, w)}" height="${h}" rx="${o.rx ?? 8}" fill="${c}"${o.s ? ` stroke="${o.s}" stroke-width="${o.sw || 2}"` : ""}${o.op ? ` opacity="${o.op}"` : ""}/>`;
const IMG = (t, x, y, s, op = 1) => `<image href="/api/logo/team/${encodeURIComponent(t)}.png?size=${s * 3}&page=light" x="${x - s / 2}" y="${y - s / 2}" width="${s}" height="${s}" opacity="${op}"/>`;
const svg = (w, h, b) => `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" style="display:block">${b}</svg>`;
const D = (iso) => `${+iso.slice(8)} Aug`;
const ART = {};
window.drawRace = (key, g, ms) => {
  document.getElementById("idea-root")?.remove();
  const n = g.race.race.lines.find((l) => l.team === ME).points.length, days = g.race.race.lines.find((l) => l.team === ME).points.map((p) => p.date), L = Object.fromEntries(g.race.race.lines.map((l) => [l.team, Array.from({ length: n }, (_, i) => l.points[i]?.chance ?? 0)]));
  const KO = g.knockouts.rounds.map((r) => ({ round: r.round, ...r.cards[0] }));
  const order = ["Ireland", "Sri Lanka", "India", "England", "South Africa", "Zimbabwe"];
  const M = ms.filter((m) => m.event === "Asia Trophy 20" || (m.name || "").startsWith("Asia Trophy 20")).sort((a, b) => (a.date < b.date ? -1 : 1));
  const root = document.createElement("div"); root.id = "idea-root"; root.style.cssText = "position:absolute;left:0;top:0;width:1400px;padding:20px;z-index:9999";
  const a = ART[key]; root.innerHTML = `<div class="t" id="idea" style="width:1340px"><div class="tt"><span class="tlw"><span class="tl">${a.title}</span></span><span class="tr">${a.right}</span></div><div id="art" style="margin-top:14px"></div>${a.notes.map(([k, v]) => `<div class="note" style="margin-top:8px;font-size:17px;line-height:1.5"><b>${k}</b> ${v}</div>`).join("")}</div>`;
  document.body.appendChild(root); const box = root.querySelector("#art");
  try { a.draw(box, { L, days, KO, order, M, W: box.clientWidth }); return ""; } catch (e) { return e.message + (e.stack || "").split("\n").slice(1, 3).join("|"); }
};


// A: the whole title, shared out
ART.A = { title: "Who owned the title", right: "Asia Trophy 2028 · day by day", notes: [["What it is:", "the title cut into slices. The wider a side's band, the better its chance that day; together they are always the whole title. A band that closes is a side out of the race."], ["What it tells you:", "India and Sri Lanka took turns with the biggest slice. Ireland were down to a tenth of it on 9 August, had half two days later, and then all of it."]],
  draw(box, { L, days, W }) {
    const H = 520, n = 9, x1 = W - 250, top = 46, bot = H - 46, X = (i) => (i / (n - 1)) * (x1 - 40), ord = ["Ireland", "Sri Lanka", "India", "England", "South Africa", "Zimbabwe"]; let b = "", cum = Array(n + 1).fill(0);
    const tot = days.map((_, i) => Object.values(L).reduce((s, v) => s + v[i], 0)), xs = [...Array(n).keys()].map(X).concat([x1 + 40]), y = (v) => top + v * (bot - top), labels = [];
    const line = (pts, rev) => { const q = rev ? [...pts].reverse() : pts; return q.map(([x, v], i) => { if (!i) return `${rev ? "L" : "M"} ${x} ${y(v)}`; const [px, pv] = q[i - 1], mx = (px + x) / 2; return `C ${mx} ${y(pv)} ${mx} ${y(v)} ${x} ${y(v)}`; }).join(" "); };
    ord.forEach((t) => { const lo = [...cum], hi = cum.map((c, i) => c + L[t][i] / tot[i]); cum = hi; b += `<path d="${line(xs.map((x, i) => [x, lo[i]]))} ${line(xs.map((x, i) => [x, hi[i]]), true)} Z" fill="${t === ME ? "#b8923f" : tint(COL[t], 0.5)}" stroke="#fff" stroke-width="2.5"/>`;
      let k = 1, best = 0; for (let i = t === "South Africa" || t === "Zimbabwe" ? 0 : 1; i < n - 1; i++) { const w = Math.min(hi[i] - lo[i], (hi[i + 1] - lo[i + 1] + hi[i] - lo[i]) / 2); if (w > best) { best = w; k = i; } }
      labels.push([t, X(k) + (k ? 0 : 74), y((lo[k] + hi[k]) / 2), best * (bot - top)]); });
    [0, 2, 4, 6, 8].forEach((i) => { b += T(X(i), H - 16, D(days[i]), { z: 15, c: DIM, a: i ? "middle" : "start" }) + `<line x1="${X(i)}" x2="${X(i)}" y1="${top}" y2="${bot}" stroke="#fff" stroke-opacity=".6" stroke-width="1.5" stroke-dasharray="3 6"/>`; });
    labels.forEach(([t, x, yy, h]) => { const z = t === "South Africa" ? 23 : Math.min(30, Math.max(19, h * 0.4)), s = t === "South Africa" ? 32 : Math.min(40, Math.max(24, h * 0.62)); if (t === "England") { x += 118; yy -= 6; } b += IMG(t, x - 40, yy, s) + B(x - 40 + s / 2 + 9, yy + z * 0.36, t, { z, c: t === ME ? "#241a05" : INK }); });
    for (let i = 0; i < n; i++) b += N(X(i) + (i ? 0 : 6), top - 10, `${Math.round(L[ME][i])}%`, { z: 18, c: GOLD, a: i ? "middle" : "start" }); b += T(X(8) + 34, top - 11, "Ireland's share", { z: 14, c: GOLD, w: 700 });
    const cx = (x1 + 40 + W) / 2; b += RR(x1 + 40, top, W - x1 - 40, bot - top, "#b8923f", { rx: 14 }) + IMG(ME, cx, top + 130, 120) + B(cx, top + 244, "Champions", { a: "middle", z: 44, c: "#241a05" }) + T(cx, top + 272, "won the final by 22 runs", { a: "middle", z: 15, c: "#3a2b08" }) + T(cx, H - 16, "14 Aug · final", { a: "middle", z: 15, c: DIM });
    box.innerHTML = svg(W, H, b);
  } };

// B: the scoreboard of chances
ART.B = { title: "The race, day by day", right: "Asia Trophy 2028 · each side's chance of the title, %", notes: [["What it is:", "a row for each side, a square for each match day: its chance of the title after that day, the darker the higher. A crown marks the favourite of the day, OUT the day a side's race ended."], ["What it tells you:", "India were favourites on five of the nine days and never reached the final. Ireland were favourites once: on the last day before it."]],
  draw(box, { L, days, order, W }) {
    const n = 9, x0 = 262, kx = W - 122, cw = (kx - 18 - x0) / n, rh = 62, top = 84, H = top + order.length * (rh + 6) + 4, fav = [...Array(n).keys()].map((i) => Math.max(...Object.values(L).map((v) => v[i]))); let b = "";
    [["Groups", 0, 3], ["Super Four", 3, 9]].forEach(([w, a, z]) => { b += RR(x0 + a * cw + 2, 0, (z - a) * cw - 4, 32, "#dfe6f4", { rx: 8 }) + B(x0 + ((a + z) / 2) * cw, 24, w, { a: "middle", z: 22, c: DIM }); }); b += RR(kx, 0, 122, 32, "#dfe6f4", { rx: 8 }) + B(kx + 61, 24, "Final", { a: "middle", z: 22, c: DIM }) + T(kx + 61, 66, "14 Aug", { a: "middle", z: 15, c: DIM });
    for (let i = 0; i < n; i++) b += T(x0 + cw * (i + 0.5), 66, D(days[i]), { a: "middle", z: 15, c: DIM });
    order.forEach((t, r) => { const y = top + r * (rh + 6), me = t === ME; if (me) b += RR(1.5, y - 3, W - 3, rh + 6, "none", { s: "#b8923f", sw: 3, rx: 12 });
      b += IMG(t, 40, y + rh / 2, 42) + B(74, y + rh / 2 + 10, t, { z: 28, c: me ? GOLD : INK });
      let out = null; for (let i = n - 1; i >= 0; i--) if (L[t][i] < 0.5) out = i; else break;
      for (let i = 0; i < n; i++) { const v = L[t][i], x = x0 + i * cw, k = Math.min(1, v / 55); if (out != null && i > out) { b += `<line x1="${x + 14}" x2="${x + cw - 14}" y1="${y + rh / 2}" y2="${y + rh / 2}" stroke="${EDGE}" stroke-width="2.5"/>`; continue; }
        if (i === out) { b += RR(x + 3, y, cw - 6, rh, "#fff", { rx: 9, s: BAD, sw: 2 }) + B(x + cw / 2, y + rh / 2 + 9, "Out", { a: "middle", z: 26, c: BAD }); continue; }
        b += RR(x + 3, y, cw - 6, rh, tint(me ? "#8a6d32" : "#2458a8", 0.07 + 0.9 * k), { rx: 9 }) + N(x + cw / 2, y + rh / 2 + (v === fav[i] ? 15 : 8), String(Math.round(v)), { a: "middle", z: 24, c: k > 0.48 ? "#fff" : INK });
        if (v === fav[i]) b += `<path d="M ${x + cw / 2 - 12} ${y + 24} l -2 -14 l 7 6 l 7 -10 l 7 10 l 7 -6 l -2 14 z" fill="${k > 0.48 ? "#ffdf85" : "#b8923f"}"/>`; }
      if (r < 2) b += RR(kx + 3, y + 2, 116, rh - 4, me ? "#1f8159" : "#fff", { rx: 10, s: me ? "#1f8159" : BAD }) + B(kx + 61, y + rh / 2 + 10, me ? "🏆 Won" : "Lost", { a: "middle", z: 27, c: me ? "#fff" : BAD }); else b += `<line x1="${kx + 20}" x2="${kx + 102}" y1="${y + rh / 2}" y2="${y + rh / 2}" stroke="${EDGE}" stroke-width="2.5"/>`; });
    box.innerHTML = svg(W, H, b);
  } };

// C: the days that turned it
ART.C = { title: "The days that turned it", right: "Asia Trophy 2028 · Ireland's chance of the title", notes: [["What it is:", "a step for each match day, green up and red down: how much that day's results moved the chance of the side you pick, other sides' games included. The three biggest say which game did it."], ["What it tells you:", "losing to Sri Lanka by 5 runs on 9 August looked like the end of it; beating India by 5 runs two days later is what won them the trophy."]],
  draw(box, { L, days, M, W }) {
    const v = L[ME].slice(0, 9).map(Math.round), n = 9, H = 600, top = 170, bot = H - 78, x0 = 62, x1 = W - 206, cw = (x1 - x0) / n, Y = (p) => bot - (p / 60) * (bot - top); let b = "";
    [0, 20, 40, 60].forEach((p) => { b += `<line x1="${x0}" x2="${x1}" y1="${Y(p)}" y2="${Y(p)}" stroke="${EDGE}" stroke-width="1.2"/>` + T(x0 - 12, Y(p) + 5, p + "%", { a: "end", z: 14.5, c: DIM }); });
    const mv = v.map((q, i) => (i ? q - v[i - 1] : 0)), big = mv.map((q, i) => [Math.abs(q), i]).sort((a, z) => z[0] - a[0]).slice(0, 3).map((q) => q[1]).sort((a, z) => a - z);
    const at = [W - 206 - 3 * 292 + 4, W - 206 - 2 * 292 + 4, W - 206 - 292 + 4]; big.forEach((i, k) => { const X = x0 + (i + 0.5) * cw, c = mv[i] > 0 ? GOOD : BAD; b += `<path d="M ${at[k] + 142} 92 C ${at[k] + 142} 150 ${X} 110 ${X} ${Y(Math.max(v[i], v[i - 1])) - (mv[i] > 0 ? 36 : 8)}" fill="none" stroke="${c}" stroke-width="2.5" stroke-dasharray="2 6" stroke-linecap="round"/>`; });
    v.forEach((q, i) => { const x = x0 + i * cw + 12, w = cw - 24, p = i ? v[i - 1] : 0, d = q - p, c = !i || !d ? "#8794ab" : d > 0 ? GOOD : BAD, y = Y(Math.max(p, q)), h = Math.max(6, Math.abs(Y(p) - Y(q)));
      b += RR(x, y, w, h, c, { rx: 6 }); if (i < n - 1) b += `<line x1="${x + w + 3}" x2="${x + cw - 3}" y1="${Y(q)}" y2="${Y(q)}" stroke="${DIM}" stroke-width="2" stroke-dasharray="3 4"/>`;
      b += N(x + w / 2, d >= 0 ? y - 10 : y + h + 25, !i ? `${q}%` : d > 0 ? `+${d}` : d < 0 ? `−${-d}` : "0", { a: "middle", z: 24, c: i ? c : DIM, halo: "#f9fbff" }) + T(x + w / 2, bot + 28, D(days[i]), { a: "middle", z: 15, c: DIM });
      const own = M.find((m) => m.date === days[i] && (m.home === ME || m.away === ME)); if (own) { const win = own.result.startsWith(ME); b += RR(x + w / 2 - 38, bot + 40, 76, 30, win ? GOOD : BAD, { rx: 8 }) + B(x + w / 2, bot + 63, win ? "Won" : "Lost", { a: "middle", z: 22, c: "#fff" }); } });
    big.forEach((i, k) => { const own = M.find((m) => m.date === days[i] && (m.home === ME || m.away === ME)) || M.find((m) => m.date === days[i]), [win, how] = own.result.split(" won by "), lose = own.home === win ? own.away : own.home, c = mv[i] > 0 ? GOOD : BAD, x = at[k]; b += RR(x + 1, 1, 284, 91, "#fff", { rx: 14, s: c, sw: 2.5 }) + IMG(win, x + 38, 47, 44) + B(x + 72, 34, `${D(days[i])}: ${mv[i] > 0 ? "up" : "down"} ${Math.abs(mv[i])}`, { z: 27, c }) + T(x + 72, 58, `${win} beat ${lose}`, { z: 15 }) + T(x + 72, 78, `by ${how}`, { z: 14, c: DIM, w: 500 }); });
    const cx = W - 92; b += RR(W - 184, top - 60, 184, bot - top + 60, "#b8923f", { rx: 14 }) + IMG(ME, cx, top + 70, 92) + B(cx, top + 168, "Champions", { a: "middle", z: 38, c: "#241a05" }) + T(cx, top + 194, "won the final", { a: "middle", z: 14.5, c: "#3a2b08" }) + T(cx, bot + 28, "14 Aug", { a: "middle", z: 15, c: DIM });
    box.innerHTML = svg(W, H, b);
  } };

// D: the run to the trophy
ART.D = { title: "The run to the trophy", right: "Asia Trophy 2028 · after 11 August", notes: [["What it is:", "a lane for each side, with the trophy at the end. The flag or badge stands at its chance of the title on the day you pick; the pale trail is where it has been, the arrow how far it moved in the last three match days. Slide the day, or press play and watch the race."], ["What it tells you:", "who's running, who's falling back and who's already out, at one look."]],
  draw(box, { L, days, W }) {
    const now = 8, was = 5, x0 = 296, x1 = W - 150, X = (p) => x0 + (p / 100) * (x1 - x0), rk = Object.keys(L).sort((a, z) => L[z][now] - L[a][now] || Math.max(...L[z].slice(6, 8)) - Math.max(...L[a].slice(6, 8))), rh = 74, top = 30, H = top + rk.length * (rh + 8) + 92; let b = "";
    [25, 50, 75].forEach((p) => { b += T(X(p), 18, `${p}%`, { a: "middle", z: 14, c: DIM }); });
    rk.forEach((t, r) => { const y = top + r * (rh + 8), cy = y + rh / 2, me = t === ME, v = L[t][now], p = L[t][was], out = v < 0.5, h = L[t].slice(0, now + 1), hi = Math.max(...h), lo = Math.min(...h), c = COL[t]; b += RR(1.5, y, W - 112, rh, me ? tint("#b8923f", 0.2) : "#e6ecf7", { rx: 14, s: me ? "#b8923f" : null, sw: 3 }) + B(30, cy + 12, String(r + 1), { z: 34, c: DIM, a: "middle" }) + B(58, cy + 10, t, { z: 29, c: me ? GOLD : out ? "#6d7a91" : INK });
      [25, 50, 75].forEach((q) => { b += `<line x1="${X(q)}" x2="${X(q)}" y1="${y}" y2="${y + rh}" stroke="#fff" stroke-width="2"/>`; });
      b += RR(X(lo), cy - 5, X(hi) - X(lo), 10, tint(c, out ? 0.16 : 0.26), { rx: 5 }); h.slice(0, now).forEach((q) => { if (q >= 0.5) b += `<circle cx="${X(q)}" cy="${cy}" r="5.5" fill="${tint(c, out ? 0.3 : 0.5)}"/>`; });
      if (out) { b += IMG(t, X(0) + 4, cy, 42, 0.45) + B(X(hi) + 18, cy + 9, "Out", { z: 27, c: BAD }) + T(X(hi) + 62, cy + 6, `best chance ${Math.round(hi)}%`, { z: 14, c: DIM }); return; }
      const s = v > p ? 1 : -1, ac = s > 0 ? GOOD : BAD, xe = X(v) - s * 32; if (Math.abs(v - p) >= 4) b += `<path d="M ${X(p)} ${cy} L ${xe - s * 12} ${cy}" stroke="${ac}" stroke-width="7" stroke-linecap="round"/><path d="M ${xe} ${cy} l ${-s * 17} -12 l 0 24 z" fill="${ac}"/>`;
      b += `<circle cx="${X(v)}" cy="${cy}" r="30" fill="#fff" stroke="${me ? "#b8923f" : c}" stroke-width="4"/>` + IMG(t, X(v), cy, 40); const nx = Math.max(X(v) + 42, X(hi) + 16); b += N(nx, cy + 5, `${Math.round(v)}%`, { z: 27, c: me ? GOLD : INK }) + T(nx + 1, cy + 25, `was ${Math.round(p)}%`, { z: 14, c: DIM }); });
    const th = rk.length * (rh + 8) - 8, cx = W - 48; b += RR(W - 96, top, 96, th, tint("#b8923f", 0.3), { rx: 16 }) + `<text x="${cx}" y="${top + th / 2 + 6}" font-size="64" text-anchor="middle">🏆</text>` + B(cx, top + th / 2 + 46, "The title", { a: "middle", z: 25, c: GOLD });
    const sy = H - 42, a = 120, z = W - 60, sx = (i) => a + (i / 9) * (z - a); b += `<circle cx="34" cy="${sy}" r="25" fill="#15295e"/><path d="M 27 ${sy - 12} l 19 12 l -19 12 z" fill="#fff"/><line x1="${a}" x2="${z}" y1="${sy}" y2="${sy}" stroke="${EDGE}" stroke-width="8" stroke-linecap="round"/><line x1="${a}" x2="${sx(now)}" y1="${sy}" y2="${sy}" stroke="#15295e" stroke-width="8" stroke-linecap="round"/>`;
    for (let i = 0; i < 10; i++) b += `<circle cx="${sx(i)}" cy="${sy}" r="${i === now ? 15 : 7}" fill="${i === now ? "#b8923f" : i < now ? "#15295e" : "#9aa8c2"}" ${i === now ? 'stroke="#fff" stroke-width="4"' : ""}/>` + T(sx(i), sy + 37, i === 9 ? "Final" : D(days[i]), { a: "middle", z: 14.5, w: i === now ? 700 : 500, c: i === now ? INK : DIM });
    box.innerHTML = svg(W, H, b);
  } };

// ---- the second round (30 December, "Those weren't good ... redo them better"): E to H
const AB = { Ireland: "Ireland", "Sri Lanka": "Sri Lanka", India: "India", England: "England", "South Africa": "South Africa", Zimbabwe: "Zimbabwe" };
const smooth = (p) => p.map(([x, y], i) => { if (!i) return `M ${x} ${y}`; const [a, b] = p[i - 1], m = (a + x) / 2; return `C ${m} ${b} ${m} ${y} ${x} ${y}`; }).join(" ");
const PILL = (x, y, s, c, w = 74, h = 28) => RR(x - w / 2, y - h / 2, w, h, c, { rx: h / 2 }) + B(x, y + 8, s, { a: "middle", z: 21, c: "#fff" });
const CUP = (x, y, h) => `<image href="${window.CUPPIC}" x="${x - h / 2}" y="${y}" width="${h}" height="${h}"/>`;
const mine = (M) => M.filter((m) => m.home === ME || m.away === ME).map((m) => ({ ...m, opp: m.home === ME ? m.away : m.home, won: m.result.startsWith(ME), by: m.result.replace(/^.* won by /, "") }));
const DISC = (t, x, y, r, ring, op = 1) => `<g opacity="${op}"><circle cx="${x}" cy="${y}" r="${r}" fill="#fff" stroke="${ring}" stroke-width="3.5"/>${IMG(t, x, y, Math.round(r * 1.36))}</g>`;

// E: today's chart, made clear: a colour and a badge for each side, the stages, the games that moved it
ART.E = { title: "The climb to the title", right: "Asia Trophy 2028 · each side's chance", notes: [["What it is:", "each side's chance of the title after every match day. Yours is the thick gold line; a side's line stops the day it's out."], ["What it tells you:", "one win changed it all: beating India by 5 runs took Ireland from 23% to 52%, and the final did the rest."]],
  draw(box, { L, days, M, W }) {
    const H = 676, x0 = 104, top = 96, bot = 500, n = 9, xf = W - 170, X = (i) => (i < n ? x0 + (i * (xf - 150 - x0)) / (n - 1) : xf), Y = (v) => bot - (v / 100) * (bot - top); let b = "";
    [["Groups", -44, X(2) + 36], ["Super Four", X(2) + 44, X(8) + 40], ["Final", X(8) + 48, W]].forEach(([w, a, z], i) => { const l = i ? a : x0 - 40; b += RR(l, 0, z - l, bot + 6, i % 2 ? "#eef2fa" : "#f5f7fc", { rx: 14 }) + B((l + z) / 2, 34, w, { a: "middle", z: 26, c: DIM }); });
    [0, 25, 50, 75, 100].forEach((v) => { b += `<line x1="${x0 - 28}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="#d5ddec" stroke-width="${v ? 1.4 : 2.4}"/>` + N(x0 - 48, Y(v) + 6, `${v}%`, { a: "end", z: 17, c: DIM }); });
    const at = (t) => { const p = []; for (let i = 0; i < 10; i++) { p.push([X(i), Y(L[t][i])]); if (!L[t][i]) break; } return p; };
    const ord = ["Zimbabwe", "South Africa", "England", "India", "Sri Lanka", "Ireland"];
    const me = at(ME); b += `<defs><linearGradient id="un" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e6b23c" stop-opacity=".5"/><stop offset="1" stop-color="#e6b23c" stop-opacity=".03"/></linearGradient></defs><path d="${smooth(me)} L ${me[me.length - 1][0]} ${bot} L ${me[0][0]} ${bot} Z" fill="url(#un)"/>`;
    ord.forEach((t) => { const p = at(t), m = t === ME; b += `<path d="${smooth(p)}" fill="none" stroke="#fff" stroke-width="${m ? 15 : 8}" stroke-linecap="round"/><path d="${smooth(p)}" fill="none" stroke="${m ? "#d49a1c" : COL[t]}" stroke-width="${m ? 9 : 4.5}" stroke-linecap="round"/>`; });
    ord.forEach((t) => { const p = at(t), [x, y] = p[p.length - 1]; if (y >= bot - 1 && t !== "Sri Lanka") b += ""; });
    const outs = {}; ord.forEach((t) => { const p = at(t); if (t !== ME) (outs[p.length - 1] ||= []).push(t); });
    Object.entries(outs).forEach(([i, ts]) => ts.forEach((t, k) => { const x = X(+i) + (k - (ts.length - 1) / 2) * 54; b += DISC(t, x, bot, 23, BAD) + `<path d="M ${x + 11} ${bot - 23} l 12 12 m 0 -12 l -12 12" stroke="${BAD}" stroke-width="4.5" stroke-linecap="round"/>`; }));
    // where they started
    const st = ord.map((t) => [t, Y(L[t][0])]).sort((a, c) => a[1] - c[1]); for (let k = 1; k < st.length; k++) st[k][1] = Math.max(st[k][1], st[k - 1][1] + 37); const over = Math.max(0, st[st.length - 1][1] - (bot - 14)); st.forEach((q) => { q[1] -= over; });
    st.forEach(([t, y]) => { b += DISC(t, x0 - 8, y, 17, t === ME ? "#d49a1c" : COL[t]); });
    [[3, "India"], [6, "Sri Lanka"]].forEach(([i, t]) => { b += DISC(t, X(i), Y(L[t][i]) - 4, 21, COL[t]) + N(X(i), Y(L[t][i]) - 36, `${Math.round(L[t][i])}%`, { a: "middle", z: 21, c: COL[t], halo: "#fff" }); });
    me.slice(1, 9).forEach(([x, y], i) => { b += `<circle cx="${x}" cy="${y}" r="7" fill="#fff" stroke="#d49a1c" stroke-width="4"/>`; });
    const [ax, ay] = me[8]; b += RR(ax - 330, ay - 168, 252, 72, "#fff", { rx: 12, s: "#d49a1c", sw: 2.5 }) + IMG("India", ax - 298, ay - 132, 40) + B(ax - 268, ay - 136, "Beat India by 5 runs", { z: 25 }) + T(ax - 268, ay - 110, "11 Aug: 23% to 52%", { z: 16, c: GOOD, w: 700 }) + `<path d="M ${ax - 78} ${ay - 112} L ${ax - 11} ${ay - 14}" stroke="#d49a1c" stroke-width="2.5"/>`;
    b += N(ax + 14, ay + 34, "52%", { z: 24, c: GOLD, halo: "#fff" });
    b += CUP(xf + 62, Y(100) - 4, 176) + DISC(ME, xf, Y(100), 31, "#d49a1c") + B(xf + 60, Y(100) + 210, "Champions", { a: "middle", z: 40, c: GOLD }) + T(xf + 60, Y(100) + 236, "won the final by 22 runs", { a: "middle", z: 15, c: DIM });
    [...days.slice(0, 9).map(D), "14 Aug"].forEach((d, i) => { b += T(X(i), bot + 50, d, { a: "middle", z: 16, c: DIM }); });
    b += B(x0 - 40, bot + 96, "Ireland's games", { z: 24, c: GOLD }) + `<line x1="${x0 + 112}" x2="${W}" y1="${bot + 88}" y2="${bot + 88}" stroke="#e4cf9c" stroke-width="2"/>`;
    mine(M).forEach((m) => { const i = m.date === "2028-08-14" ? 9 : days.indexOf(m.date), was = i ? L[ME][i - 1] : null, d = was == null ? null : Math.round(L[ME][i]) - Math.round(was); b += DISC(m.opp, X(i) - 24, bot + 136, 20, m.won ? GOOD : BAD) + B(X(i) + 4, bot + 134, m.won ? "Won" : "Lost", { z: 25, c: m.won ? GOOD : BAD }) + (d == null ? "" : N(X(i) + 4, bot + 158, `${d > 0 ? "+" : "−"}${Math.abs(d)}`, { z: 18, c: m.won ? GOOD : BAD })); });
    box.innerHTML = svg(W, H, b);
  } };

// F: the win predictor, as on TV
ART.F = { title: "Who wins the title?", right: "Asia Trophy 2028 · after 11 August", notes: [["What it is:", "the title race on the day you pick, as TV shows it: the bar is the whole title, shared out by chance; under it every side, how it got there and what moved it last."], ["What it tells you:", "two sides left and almost nothing between them. India, favourites on five of the days, went out on the last one before the final."]],
  draw(box, { L, days, M, W }) {
    const i = 8, H = 706; let b = "", x = 0; const live = Object.keys(L).filter((t) => L[t][i] > 0).sort((a, c) => L[c][i] - L[a][i]), tot = live.reduce((s, t) => s + L[t][i], 0), C = { Ireland: "#b8841a", "Sri Lanka": "#1c6fa5" };
    live.forEach((t, k) => { const w = (L[t][i] / tot) * W, r = k === live.length - 1; b += `<path d="${k ? `M ${x} 0 H ${x + w - 16} q 16 0 16 16 V 118 q 0 16 -16 16 H ${x} Z` : `M ${x + 16} 0 H ${x + w - 4} V 134 H ${x + 16} q -16 0 -16 -16 V 16 q 0 -16 16 -16 Z`}" fill="${C[t]}"/>`;
      const cx = r ? x + w - 74 : x + 74; b += DISC(t, cx, 67, 46, "#fff") + B(r ? cx - 66 : cx + 66, 58, t, { a: r ? "end" : "start", z: 40, c: "#fff" }) + T(r ? cx - 66 : cx + 66, 92, t === ME ? "beat India by 5 runs" : "waiting in the final", { a: r ? "end" : "start", z: 17, c: "#ffffffdd" }) + N(r ? x + 34 : x + w - 38, 96, `${Math.round(L[t][i])}%`, { a: r ? "start" : "end", z: 80, c: "#fff" }); x += w; });
    const cols = [[0, "", "start"], [330, "The race so far", "start"], [640, "Best day", "start"], [812, "Since the day before", "start"], [1060, "What moved it", "start"]]; cols.forEach(([q, w, a]) => { b += T(q, 176, w, { a, z: 15, c: DIM }); });
    const order = ["Ireland", "Sri Lanka", "India", "England", "South Africa", "Zimbabwe"], why = { Ireland: ["beat India", "by 5 runs"], "Sri Lanka": ["Ireland beat India", "to join them"], India: ["lost to Ireland", "by 5 runs"], England: ["lost to Ireland", "by 9 wickets"], "South Africa": ["lost to Sri Lanka", "by 9 wickets"], Zimbabwe: ["lost to England", "by 2 wickets"] };
    order.forEach((t, r) => { const y = 192 + r * 86, me = t === ME, last = L[t].findIndex((v, k) => k <= i && v === 0), out = last >= 0 && last <= i, h = 76, a = out ? .62 : 1; b += RR(1, y, W - 2, h, me ? "#fbf3df" : "#f3f6fc", { rx: 13, s: me ? "#d49a1c" : "", sw: 2.5 });
      b += `<g opacity="${a}">` + B(22, y + 49, String(r + 1), { z: 32, c: DIM }) + IMG(t, 78, y + 38, 48) + B(114, y + 49, t, { z: 32, c: me ? GOLD : INK }) + `</g>`;
      const end = out ? last : i, sx = (k) => 332 + k * 30, sy = (v) => y + 62 - (v / 55) * 46, p = L[t].slice(0, end + 1).map((v, k) => [sx(k), sy(v)]), col = me ? "#d49a1c" : COL[t]; b += `<line x1="${sx(0)}" x2="${sx(8)}" y1="${y + 63}" y2="${y + 63}" stroke="#ccd5e6" stroke-width="1.6"/><path d="${smooth(p)} L ${p[p.length - 1][0]} ${y + 62} L ${p[0][0]} ${y + 62} Z" fill="${col}" opacity=".16"/><path d="${smooth(p)}" fill="none" stroke="${col}" stroke-width="4" stroke-linecap="round"/><circle cx="${p[p.length - 1][0]}" cy="${p[p.length - 1][1]}" r="6" fill="${col}"/>`;
      const best = Math.max(...L[t].slice(0, i + 1)), bd = L[t].indexOf(best); b += N(640, y + 38, `${Math.round(best)}%`, { z: 26 }) + T(640, y + 60, D(days[bd]), { z: 15, c: DIM });
      if (out) b += PILL(860, y + 38, `Out ${D(days[last])}`, BAD, 118, 34); else { const d = Math.round(L[t][i]) - Math.round(L[t][i - 1]), c = d > 1 ? GOOD : d < -1 ? BAD : DIM; b += (Math.abs(d) > 1 ? `<path d="M 812 ${y + 48} l 13 -22 l 13 22 z" fill="${c}" ${d < 0 ? `transform="rotate(180 825 ${y + 38})"` : ""}/>` : `<rect x="812" y="${y + 34}" width="26" height="8" rx="4" fill="${c}"/>`) + N(850, y + 48, `${d > 0 ? "+" : d < 0 ? "−" : ""}${Math.abs(d)}`, { z: 30, c }); }
      b += T(1060, y + 34, why[t][0], { z: 17, w: 700 }) + T(1060, y + 57, why[t][1], { z: 16, c: DIM }); });
    box.innerHTML = svg(W, H, b);
  } };

// G: the road of the side you pick, each stop as high as its chance
ART.G = { title: "Ireland's road to the trophy", right: "Asia Trophy 2028", notes: [["What it is:", "the side you pick, game by game. A stop is one match: the number is the chance of the title after it, and the road climbs and falls with it. Between two stops: how much it moved, other sides' games included."], ["What it tells you:", "two defeats and still champions: the last three games, all won, took Ireland from 10% to the trophy."]],
  draw(box, { L, days, M, W }) {
    const H = 640, G = mine(M), n = G.length, X = (i) => 116 + i * ((W - 326) / (n - 1)), v = G.map((m) => (m.date === "2028-08-14" ? 100 : L[ME][days.indexOf(m.date)])), Y = (q) => 508 - (Math.sqrt(q / 100) * 370), p = v.map((q, i) => [X(i), Y(q)]); let b = "";
    const road = smooth([[-30, Y(3)], ...p]); b += `<defs><linearGradient id="hill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fc77a"/><stop offset="1" stop-color="#cfe6c0"/></linearGradient><clipPath id="hc"><rect width="${W}" height="${H}" rx="18"/></clipPath><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe2fb"/><stop offset="1" stop-color="#f4f9ff"/></linearGradient></defs><g clip-path="url(#hc)"><rect width="${W}" height="${H}" fill="url(#sky)"/>`;
    b += `<path d="M -10 440 C 160 380 300 430 460 390 S 820 330 ${W + 10} 250 V ${H} H -10 Z" fill="#dcecd6"/><path d="${road} L ${W + 40} ${Y(100) + 26} V ${H} H -30 Z" fill="url(#hill)"/>`;
    b += `<path d="${road} L ${W + 40} ${Y(100)}" fill="none" stroke="#7a5a2e" stroke-width="44" stroke-linecap="round" opacity=".28" transform="translate(0 7)"/><path d="${road} L ${W + 40} ${Y(100)}" fill="none" stroke="#e3cb98" stroke-width="40"/><path d="${road} L ${W + 40} ${Y(100)}" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="18 16"/>`;
    G.forEach((m, i) => { const [x, y] = p[i], c = m.won ? GOOD : BAD, last = i === n - 1, k = v[i] / 100, r = 43, per = 2 * Math.PI * (r - 5);
      b += `<circle cx="${x}" cy="${y}" r="${r + 5}" fill="#fff"/><circle cx="${x}" cy="${y}" r="${r - 5}" fill="none" stroke="#dbe2f0" stroke-width="10"/><circle cx="${x}" cy="${y}" r="${r - 5}" fill="none" stroke="#d49a1c" stroke-width="10" stroke-dasharray="${per * k} ${per}" transform="rotate(-90 ${x} ${y})"/>` + N(x, y + 9, `${Math.round(v[i])}%`, { a: "middle", z: last ? 24 : 27 });
      const cy = y + 62, w = 190; b += RR(x - w / 2, cy, w, 122, "#ffffff", { rx: 14, s: c, sw: 2.5 }) + IMG(m.opp, x - 66, cy + 38, 42) + B(x - 38, cy + 34, `v ${m.opp}`, { z: 24 }) + T(x - 38, cy + 56, last ? "the final" : D(m.date), { z: 15, c: DIM }) + PILL(x - 54, cy + 90, m.won ? "Won" : "Lost", c, 64, 30) + T(x - 14, cy + 96, `by ${m.by.replace("wickets", "wkts")}`, { z: 16, w: 600 });
      if (i && !last) { const d = Math.round(v[i]) - Math.round(v[i - 1]); b += PILL((p[i - 1][0] + x) / 2, (p[i - 1][1] + y) / 2 - 52, `${d > 0 ? "+" : "−"}${Math.abs(d)}`, d > 0 ? GOOD : BAD, 58, 30); } });
    const [lx, ly] = p[n - 1]; b += CUP(lx + 118, ly - 132, 170) + `</g>` + RR(24, 22, 418, 92, "#ffffffee", { rx: 16 }) + IMG(ME, 72, 68, 62) + B(118, 62, "Champions", { z: 38, c: GOLD }) + T(118, 90, "4 won, 2 lost · from 6% to the title", { z: 17, c: DIM });
    box.innerHTML = svg(W, H, b);
  } };

// H: a cup for each side, filled as far as its chance
ART.H = { title: "Whose cup is filling?", right: "Asia Trophy 2028 · after 8 August", notes: [["What it is:", "a cup for each side, filled as far as its chance of the title on the day you pick. An empty cup is a side already out."], ["What it tells you:", "India's was the fullest after 8 August, but losing to England that day took 12 out of it, and it never filled again."]],
  draw(box, { L, days, W }) {
    const i = 5, H = 466, ord = Object.keys(L).sort((a, c) => L[c][i] - L[a][i] || L[c][i - 3] - L[a][i - 3]), cw = W / 6; let b = "";
    const BOWL = "M26 10 H94 Q97 70 67 80 H53 Q23 70 26 10 Z", top = 14, foot = 79;
    b += `<path d="M 0 269 H ${W} V 287 H 0 Z" fill="#8a5a2c"/><path d="M 0 269 H ${W}" stroke="#c58f4f" stroke-width="5"/>`;
    ord.forEach((t, k) => { const v = L[t][i], cx = cw * (k + .5), me = t === ME, out = v === 0, s = 1.72, ox = cx - 60 * s, oy = 78, lv = foot - (v / 100) * (foot - top), col = me ? "#e0a526" : COL[t], ink = "#1b2743", id = `cl${k}`;
      if (me) b += RR(cx - cw / 2 + 6, 2, cw - 12, H - 4, "#fbf3df", { rx: 18, s: "#d49a1c", sw: 3 }) + `<path d="M ${cx - cw / 2 + 8} 269 H ${cx + cw / 2 - 8} V 287 H ${cx - cw / 2 + 8} Z" fill="#8a5a2c"/>`;
      b += `<g transform="translate(${ox} ${oy}) scale(${s})" opacity="${out ? .45 : 1}"><defs><clipPath id="${id}"><path d="${BOWL}"/></clipPath></defs><path d="M27 22 Q2 18 6 42 Q11 64 40 68 L39 59 Q19 54 16 41 Q14 30 29 32 Z M93 22 Q118 18 114 42 Q109 64 80 68 L81 59 Q101 54 104 41 Q106 30 91 32 Z" fill="#e7ecf5" stroke="${ink}" stroke-width="1.9" stroke-linejoin="round"/>
        <path d="${BOWL}" fill="#f8fafe"/><g clip-path="url(#${id})">${out ? "" : `<path d="M0 ${lv} q 15 -4 30 0 t 30 0 t 30 0 t 30 0 V 90 H 0 Z" fill="${col}"/><path d="M0 ${lv} q 15 -4 30 0 t 30 0 t 30 0 t 30 0" fill="none" stroke="#fff" stroke-width="1.6" opacity=".8"/>`}${[25, 50, 75].map((q) => `<path d="M 60 ${foot - (q / 100) * (foot - top)} m -7 0 h 14" stroke="${ink}" stroke-width="1" opacity=".35"/>`).join("")}<path d="M33 12 Q32 46 46 66" fill="none" stroke="#fff" stroke-width="4" opacity=".55"/></g>
        <path d="${BOWL}" fill="none" stroke="${ink}" stroke-width="2.2" stroke-linejoin="round"/><path d="M54 80 H66 V89 H74 L79 98 H41 L46 89 H54 Z" fill="#e7ecf5" stroke="${ink}" stroke-width="1.9" stroke-linejoin="round"/><rect x="34" y="98" width="52" height="13" rx="2.5" fill="${out ? "#b9c3d6" : "#5a3219"}" stroke="${ink}" stroke-width="1.9"/></g>`;
      b += out ? PILL(cx, 40, `Out ${D(days[L[t].indexOf(0)])}`, BAD, 116, 34) : N(cx, 54, `${Math.round(v)}%`, { a: "middle", z: 46, c: me ? GOLD : INK });
      b += IMG(t, cx, 324, 54, out ? .5 : 1) + B(cx, 382, t, { a: "middle", z: 32, c: out ? DIM : me ? GOLD : INK });
      if (!out) { const d = Math.round(v) - Math.round(L[t][i - 1]), c = d > 0 ? GOOD : d < 0 ? BAD : DIM; b += N(cx, 416, d ? `${d > 0 ? "▲ +" : "▼ −"}${Math.abs(d)}` : "no change", { a: "middle", z: 22, c }) + T(cx, 442, "since 7 Aug", { a: "middle", z: 15, c: DIM }); } else b += T(cx, 416, "best chance " + Math.round(Math.max(...L[t])) + "%", { a: "middle", z: 16, c: DIM }); });
    box.innerHTML = svg(W, H, b);
  } };
})();
