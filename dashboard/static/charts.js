"use strict";
/* Küçük SVG grafik modülü: çizgi ve serpilme, imleçle değer okuma. Dış bağımlılık yok. */
const tr = (x, d = 1) => x == null ? "—" : x.toLocaleString("tr-TR", { maximumFractionDigits: d });
function ticks(a, b, n = 5) {
  const raw = (b - a) / n, p = 10 ** Math.floor(Math.log10(raw)), s = [1, 2, 5, 10].find(k => k * p >= raw) * p, out = [];
  for (let v = Math.ceil(a / s) * s; v <= b + 1e-9; v += s) out.push(+v.toFixed(6));
  return out;
}
/* o: {series:[{name,color,pts:[[x,y]],label}], xl, yl, xd, yd, h, v:[[x,ad]], hl:[[y,ad]], dots, diag, d} */
function chart(el, o) {
  if (el.matches(":hover") && el.firstChild) return;                  // okunurken yeniden çizme
  const W = Math.max(280, el.clientWidth || 600), H = o.h || 230, L = 46, R = o.right || 14, T = 20, B = 38, NS = document.createElementNS.bind(document, "http://www.w3.org/2000/svg");
  const all = o.series.flatMap(s => s.pts).filter(p => p[1] != null), ext = k => { const v = all.map(p => p[k]); return [Math.min(...v), Math.max(...v)]; };
  const pad = ([a, b]) => a === b ? [a - 1, b + 1] : [a, b], [x0, x1] = o.xd || pad(ext(0)), [y0, y1] = o.yd || pad(ext(1));
  const X = x => L + (x - x0) / (x1 - x0) * (W - L - R), Y = y => H - B - (Math.min(y1, Math.max(y0, y)) - y0) / (y1 - y0) * (H - T - B);
  const svg = NS("svg"); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", `${o.yl} / ${o.xl}`);
  const add = (n, a, t) => { const e = NS(n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; svg.append(e); return e; };
  for (const t of ticks(y0, y1, 4)) { add("line", { x1: L, x2: W - R, y1: Y(t), y2: Y(t), stroke: "#E6EBF1" }); add("text", { x: L - 6, y: Y(t) + 4, "text-anchor": "end" }, tr(t, 2)); }
  for (const t of ticks(x0, x1, W < 420 ? 4 : 6)) add("text", { x: X(t), y: H - B + 16, "text-anchor": "middle" }, tr(t, 2));
  add("text", { x: L, y: 11 }, o.yl); add("text", { x: W - R, y: H - 4, "text-anchor": "end" }, o.xl);
  (o.v || []).filter(m => m[0] > x0 && m[0] < x1).forEach(([x, t], k) => { add("line", { x1: X(x), x2: X(x), y1: T + 14 + k % 2 * 14, y2: H - B, stroke: "#9AA8B8", "stroke-dasharray": "3 3" }); add("text", { x: X(x) + (k % 2 ? 4 : -4), y: T + 10 + k % 2 * 14, "text-anchor": k % 2 ? "start" : "end" }, t); });
  (o.hl || []).filter(m => m[0] >= y0 && m[0] <= y1).forEach(([y, t]) => { add("line", { x1: L, x2: W - R, y1: Y(y), y2: Y(y), stroke: "#52606F", "stroke-dasharray": "5 4" }); add("text", { x: W - R, y: Y(y) - 5, "text-anchor": "end" }, t); });
  if (o.diag) { const a = Math.max(x0, y0), b = Math.min(x1, y1); add("line", { x1: X(a), y1: Y(a), x2: X(b), y2: Y(b), stroke: "#52606F", "stroke-dasharray": "5 4" }); }
  for (const s of o.series) {
    const p = s.pts.filter(q => q[1] != null); if (!p.length) continue;
    if (o.dots) p.forEach(q => add("circle", { cx: X(q[0]), cy: Y(q[1]), r: 3, fill: s.color, "fill-opacity": .45 }));
    else add("path", { d: p.map((q, k) => (k ? "L" : "M") + X(q[0]).toFixed(1) + " " + Y(q[1]).toFixed(1)).join(""), fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round" });
    if (s.label) add("text", { x: X(p.at(-1)[0]) + 6, y: Y(p.at(-1)[1]) + 4, class: "dl" }, s.label);
  }
  const cur = add("line", { y1: T, y2: H - B, stroke: "#0F2544", visibility: "hidden" }), tip = document.createElement("div"); tip.className = "tip";
  svg.onpointermove = e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, py = (e.clientY - r.top) * H / r.height; let txt, cx;
    if (o.dots) { const q = all.reduce((a, b) => Math.hypot(X(b[0]) - px, Y(b[1]) - py) < Math.hypot(X(a[0]) - px, Y(a[1]) - py) ? b : a); cx = X(q[0]); txt = `${o.xl}: ${tr(q[0])}\n${o.yl}: ${tr(q[1])}`; }
    else { const near = s => s.pts.reduce((a, b) => Math.abs(X(b[0]) - px) < Math.abs(X(a[0]) - px) ? b : a), s0 = o.series.filter(s => s.pts.length); if (!s0.length) return; cx = X(near(s0[0])[0]); txt = `${o.xl}: ${tr(near(s0[0])[0], 2)}\n` + s0.map(s => `${s.name}: ${tr(near(s)[1], o.d ?? 1)}`).join("\n"); }
    cur.setAttribute("x1", cx); cur.setAttribute("x2", cx); cur.setAttribute("visibility", "visible"); tip.textContent = txt; tip.style.display = "block";
    tip.style.top = "20px"; cx > W / 2 ? (tip.style.left = "", tip.style.right = (W - cx + 10) * r.width / W + "px") : (tip.style.right = "", tip.style.left = (cx + 10) * r.width / W + "px");
  };
  svg.onpointerleave = () => { tip.style.display = "none"; cur.setAttribute("visibility", "hidden"); };
  const parts = [];
  if (o.series.length > 1) { const lg = document.createElement("div"); lg.className = "lg"; for (const s of o.series) { const a = document.createElement("span"), i = document.createElement("i"); i.style.background = s.color; a.append(i, s.name); lg.append(a); } parts.push(lg); }
  el.className = "chart"; el.replaceChildren(...parts, svg, tip);
}
