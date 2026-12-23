// The second round of ideas ("better ideas"): shared pieces. Dark boards with flip digits, cards, shelves, duel rows.
(function () {
  const { F, alpha, ordinal, ink, T, R, L, C, P, width, img, SHORT } = window.IDEA, K = window.K, { GOOD, BAD, AMB, pill, big, num, badge, wide } = K;
  const B = window.B = { GOLD: "#ffd76a", NIGHT: "#12203c", EDGE: "#3a4d78", SOFT: "#aebbd6", GR: "#4fae84", RD: "#e57373" };
  B.X7 = () => window.MORE.ex7; B.X8 = () => window.MORE.ex8; B.EX = () => window.MORE.ex; B.X2 = () => window.MORE.ex2;
  B.th = (n) => Math.round(n).toLocaleString("en-GB");
  // a line of big letters, as big as fits
  B.fit = (x, y, s, z, w, o = {}) => big(x, y, s, Math.min(z, (z * w) / Math.max(1, wide(String(s).toUpperCase(), z))), o);
  B.board = (x, y, w, h, o = {}) => R(x, y, w, h, { c: o.c || B.NIGHT, rx: o.rx ?? 18 }) + R(x + 7, y + 7, w - 14, h - 14, { s: o.line || B.EDGE, sw: 1.8, rx: (o.rx ?? 18) - 6 });
  B.legs = (x, y, w, h) => R(x + w * 0.2, y, 12, h, { c: "#6b7688", rx: 0 }) + R(x + w * 0.8 - 12, y, 12, h, { c: "#6b7688", rx: 0 });
  // flip digits: every figure on its own tile; x is the left, the middle or the right end (o.a)
  B.flipW = (s, h) => [...String(s)].reduce((q, c) => q + (/\d/.test(c) ? h * 0.66 + 3 : h * 0.2), 0) - 3;
  B.flip = (x, y, s, h, o = {}) => { let X = o.a === "end" ? x - B.flipW(s, h) : o.a === "middle" ? x - B.flipW(s, h) / 2 : x, q = ""; [...String(s)].forEach((c) => { if (!/\d/.test(c)) { q += num(X + h * 0.085, y + h * 0.88, c, h * 0.62, { a: "middle", c: o.c || B.GOLD }); X += h * 0.2; return; } const w = h * 0.66;
    q += R(X, y, w, h, { c: "#070f20", rx: h * 0.12 }) + R(X, y, w, h / 2, { c: "#1c2c50", rx: h * 0.12 }) + R(X, y + h / 2 - h * 0.12, w, h * 0.12, { c: "#1c2c50", rx: 0 }) + num(X + w / 2, y + h * 0.795, c, h * 0.8, { a: "middle", c: o.c || B.GOLD }) + L(X, y + h / 2, X + w, y + h / 2, { c: "#070f20", w: Math.max(1, h / 50), op: 0.45 }); X += w + 3; });
    return q; };
  B.cnt = (n, w, ws) => (n === 1 ? `1 ${w}` : `${n || "no"} ${ws || `${w}s`}`);
  B.chip = (x, y, w, h, s, bg, fg, o = {}) => R(x, y, w, h, { c: bg, rx: o.rx ?? 7, s: o.s, sw: o.sw }) + num(x + w / 2, y + h / 2 + (o.z || 16) * 0.36, s, o.z || 16, { a: "middle", c: fg });
  B.delta = (x, y, v, o = {}) => { const up = v > 0.05, dn = v < -0.05, w = o.word || ["better", "worse"]; return pill(x, y, up ? `▲ ${o.f ? o.f(v) : Math.abs(v).toFixed(0)} ${w[0]}` : dn ? `▼ ${o.f ? o.f(v) : Math.abs(v).toFixed(0)} ${w[1]}` : "as usual", up !== !!o.low && (up || dn) ? GOOD : up || dn ? BAD : "#66758f", { z: o.z || 16, h: o.h || 32 }); };
  B.surname = (p) => p.replace(/^\S+ /, ""); B.first = (p) => p.split(" ")[0];
  B.day = (d) => `${+d.slice(8)} ${K.MON[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`; B.my = (d) => `${K.MON[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  B.grad = (id, a, z, o = {}) => `<linearGradient id="${id}" x1="0" y1="0" x2="${o.h ? 1 : 0}" y2="${o.h ? 0 : 1}"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${z}"/></linearGradient>`;
})();
