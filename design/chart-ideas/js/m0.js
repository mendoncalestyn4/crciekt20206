// Shared bits for charts 17 on.
(function () {
  const { F, alpha, ink, T, R, L, C, P, width, img, SHORT } = window.IDEA;
  const K = window.K = { GOOD: "#1f8159", BAD: "#c0453f", AMB: "#a8691a", NIGHT: "#14244a", NAVY: "#15295e" };
  Object.assign(SHORT, { Zimbabwe: "ZIM", Bangladesh: "BAN", Scotland: "SCO", Netherlands: "NED", Namibia: "NAM", Nepal: "NEP", Oman: "OMA", "United Arab Emirates": "UAE", "United States": "USA", Uganda: "UGA" });
  K.read = (a, b) => [["How to read it:", a], ["What it tells you:", b]];
  K.f1 = (v) => (v == null ? "–" : (+v).toFixed(1)); K.sgn = (v, d = 1) => `${v < 0 ? "−" : "+"}${Math.abs(v).toFixed(d)}`;
  K.pill = (x, y, s, c, o = {}) => { const z = o.z || 13, w = o.wd || width(s, z, o.f) + (o.pad || 22), h = o.h || 24; return R(x - w / 2, y - h / 2, w, h, { c, rx: o.rx ?? h / 2, s: o.s, sw: o.sw }) + T(x, y + z * 0.36, s, { a: "middle", z, w: 700, c: o.ink || "#fff", f: o.f }); };
  K.wide = (s, z, ls = 0.03) => { const c = K.wide.c || (K.wide.c = document.createElement("canvas").getContext("2d")); c.font = `400 ${z}px 'Bebas Neue'`; return c.measureText(s).width + s.length * ls * z; };
  K.big = (x, y, s, z, o = {}) => T(x, y, String(s).toUpperCase(), { f: F.BIG, z, w: 400, ls: ".02em", ...o });
  K.num = (x, y, s, z, o = {}) => T(x, y, s, { f: F.NUM, z, w: 700, ...o });
  K.MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  K.day = (d) => `${+d.slice(8)} ${K.MON[+d.slice(5, 7) - 1]}`;
  K.fmt = (s) => ({ Tests: "Test", ODIs: "ODI", T20Is: "T20I" })[s] || s;
  K.home = () => window.MORE.home["myteam?team=&section="];
  K.badge = (team, x, y, r, o = {}) => C(x, y, r, { c: "#fff", s: o.s || ink.t.edge, sw: o.sw || 1.3 }) + img(team, x, y, r * 1.5, o.op ? { op: o.op } : {});
  K.wrap = (s, z, w, f) => { const out = []; let line = ""; for (const x of s.split(" ")) { if (line && width(`${line} ${x}`, z, f) > w) { out.push(line); line = x; } else line = line ? `${line} ${x}` : x; } if (line) out.push(line); return out; };
  K.lines = (x, y, s, z, w, o = {}) => K.wrap(s, z, w, o.f).slice(0, o.max || 9).map((l, i) => T(x, y + i * z * 1.35, l, { z, ...o })).join("");
  K.runs = (rows) => { const out = []; rows.forEach((r, i) => { const l = out[out.length - 1], o = r.outcome === "T" || r.outcome === "N" ? "D" : r.outcome; if (l && l.o === o) l.rows.push(r); else out.push({ o, rows: [r], i }); }); return out; };
})();
