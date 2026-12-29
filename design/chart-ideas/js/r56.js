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
})();
