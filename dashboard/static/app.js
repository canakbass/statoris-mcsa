"use strict";
const $ = s => document.querySelector(s), PH = ["#2a78d6", "#eb6834", "#1baa7a"], ORD = ["#7DB8E8", "#3D93D6", "#0369A1", "#0F2544"];
const LV = { ogreniyor: "◌ Öğreniyor", normal: "✓ Normal", izle: "◐ İzle", erken_uyari: "▲ Erken uyarı", kritik: "■ Kritik", olcum_sorunu: "✕ Ölçüm sorunu", deneysel: "◇ Deneysel (VFD)", bekliyor: "… Bekleniyor" };
const BK = { 1: "Şebeke / Pano", 2: "Proses / Yük", 3: "Motor İçi (Rotor / Sargı)", 4: "Mekanik / Aktarma" };
const FG = { "Şebeke / Pano": { voltage_unbalance: "Gerilim dengesizliği", harmonics: "Harmonik bozulma", loose_contact: "Gevşek kontak" }, "Proses / Yük": { cavitation: "Kavitasyon", clogging: "Tıkanma", dry_run: "Kuru çalışma" }, "Motor İçi": { broken_bar: "Kırık rotor çubuğu", interturn: "Sarım arası kısa devre" }, "Mekanik / Aktarma": { bearing_outer: "Rulman dış bilezik", bearing_inner: "Rulman iç bilezik", misalignment: "Eksen kaçıklığı", friction_creep: "Artan sürtünme" } };
const RS = { dogru: "Doğru alarm, bakım yapıldı", yanlis: "Yanlış alarm", dogrulanamadi: "Doğrulanamadı", erken: "Henüz erken" };
let tab = "live", sel = "P-101", built = null, ev = null;

function h(t, a = {}, ...k) {                                          // metin her zaman düğüm olarak eklenir (HTML yorumlanmaz)
  const e = document.createElement(t);
  for (const n in a) n.startsWith("on") ? (e[n] = a[n]) : a[n] === true ? e.setAttribute(n, "") : a[n] !== false && a[n] != null && e.setAttribute(n, a[n]);
  e.append(...k.flat().filter(x => x != null && x !== false)); return e;
}
const put = (e, ...k) => e.replaceChildren(...k.flat().filter(x => x || x === ""));
const fx = (x, n) => x.toLocaleString("tr-TR", { minimumFractionDigits: n, maximumFractionDigits: n });
async function api(u, body) {
  const r = await fetch("/api/" + u, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
  return r.json();
}
const table = (head, rows, num = []) => h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, head.map((x, i) => h("th", { class: num.includes(i) && "n" }, x)))), h("tbody", {}, rows.map(r => h("tr", {}, r.map((x, i) => h("td", { class: num.includes(i) && "n" }, x)))))));
const card = (t, ...k) => h("div", { class: "card" }, t && h("h3", {}, t), ...k);

/* ---------- canlı simülatör */
function fleet(ms) {
  $("#fleet").replaceChildren(...ms.map(m => h("button", { class: "motor", "data-id": m.id, "aria-pressed": String(m.id === sel), onclick: () => { sel = m.id; built = null; tick(); } },
    h("b", {}, m.id), " " + m.name, h("small", {}, h("span", { class: "lv " + m.level }, LV[m.level]), m.day != null ? ` · gün ${m.day}` : ""))));
}
function build(d) {
  const send = b => api(`motor/${sel}/control`, b), fs = h("select", { id: "cf", onchange: e => send({ fault: e.target.value, severity: +$("#cs").value }) }, h("option", { value: "healthy" }, "Sağlam"),
    Object.entries(FG).map(([g, o]) => h("optgroup", { label: g }, Object.entries(o).map(([k, t]) => h("option", { value: k }, t)))));
  fs.value = d.fault;
  const ro = (id, min, max, v, f) => h("input", { id, type: "range", min, max, step: .05, value: v, onchange: f });
  $("#detail").replaceChildren(h("div", { class: "card", id: "dx", "aria-live": "polite" }),
    card("Arıza enjeksiyonu", h("div", { class: "ctl" }, h("label", {}, "Arıza", fs),
      h("label", {}, "Şiddet", ro("cs", .05, 1, d.severity || .6, e => send({ fault: fs.value, severity: +e.target.value }))),
      h("label", {}, "Yük", ro("cl", .2, 1.1, d.load, e => send({ load: +e.target.value }))),
      h("label", {}, "Ölçüm modu", (() => { const s = h("select", { onchange: e => send({ mode: e.target.value }) }, h("option", { value: "3F" }, "3F Tam Mod"), h("option", { value: "1F" }, "1F Hızlı Pilot (sınırlı)")); s.value = d.mode; return s; })()),
      h("button", { class: "b", title: "Seçili arızayı 17. günde başlatıp 30 güne yayar", onclick: () => fs.value === "healthy" ? alert("Önce bir arıza seç.") : send({ timeline: fs.value }) }, "30 günü oynat")),
      d.vfd && h("p", { class: "mute" }, "VFD'li motor: Deneysel / Faz-2 Ar-Ge Hedefi. Karar üretilmez.")),
    h("div", { class: "grid2" }, card("Faz akımları", h("div", { id: "c1" })), card("Akım spektrumu", h("div", { id: "c2" })), card("Anomali skoru", h("div", { id: "c3" })), card("Ölçülenler", h("div", { id: "fx" }))),
    h("p", {}, h("button", { class: "b", onclick: async () => { const n = prompt("Uyarı gelmeden arıza ya da duruş oldu. Ne oldu?"); if (n) await api(`motor/${sel}/missed`, { note: n }); } }, "Uyarısız arıza bildir")));
  built = sel;
}
function detail(d) {
  if (d.bekliyor) { if (built !== null || !$("#detail").firstChild) $("#detail").replaceChildren(card(null, "İlk ölçüm penceresi hesaplanıyor…")); built = null; return; }
  if (built !== d.id) build(d);
  const x = d.d, two = x.kovalar.length > 1;
  put($("#dx"), h("h3", {}, `${d.id} ${d.name}: `, h("span", { class: "lv " + d.level }, LV[d.level])),
    x.kovalar.length ? h("p", {}, h("b", {}, (two ? "Ayırt edilemedi: " : "Kova " + x.kovalar[0] + ": ") + x.kovalar.map(b => BK[b]).join(" veya "))) : h("p", {}, x.durum === "normal" ? "Öğrenilmiş sağlam aralıkta." : ""),
    x.kanit.length && h("ul", {}, x.kanit.map(t => h("li", {}, t))), x.eylem.map(t => h("p", {}, "→ " + t)), x.not && h("p", { class: "mute" }, x.not));
  chart($("#c1"), { series: ["a", "b", "c"].slice(0, 3).map((n, k) => ({ name: "Faz " + n, color: PH[k], pts: d.wave.map(w => [w[0], w[k + 1]]) })), xl: "ms", yl: "A" });
  chart($("#c2"), { series: [{ name: "Genlik", color: PH[0], pts: d.spec }], v: d.marks, xl: "Hz", yl: "dB (temele göre)", yd: [-100, 0] });
  const s = d.hist.map(p => [p.t, p.skor]);
  chart($("#c3"), { series: [{ name: "Skor", color: PH[0], pts: s.map(p => [p[0], p[1] == null ? null : Math.log10(Math.max(p[1], .01))]) }], hl: [[0, "eşik"]], yd: [-2, 4], xl: d.day != null ? "gün" : "pencere", yl: "log₁₀(skor / eşik)" });
  const f = d.f, r = (a, b) => [a, b];
  $("#fx").replaceChildren(table(["Büyüklük", "Değer"], [r("Yük oranı λ", tr(f.lam, 2)), r("Öğrenilmiş normal yük aralığı", `${fx(d.duty[0], 2)}–${fx(d.duty[1], 2)}`), r("Sanal tork / modelin gerçek torku", `${tr(f.Te)} / ${tr(d.torque_true)} N·m`), r("Güç faktörü", tr(f.PF, 2)), r("Gerilim dengesizliği", f.VUF == null ? "1F modunda ölçülemez" : "%" + tr(100 * f.VUF, 2)), r("Açıklanamayan negatif sıra akımı", f.I2_res == null ? "1F modunda ölçülemez" : "%" + tr(100 * f.I2_res, 2)), r("Kırık çubuk yan bandı", tr(f.BRB_lsb_db) + " dB")], [1]));
}
function events(es) {
  const box = $("#events"); if (box.contains(document.activeElement) && document.activeElement.matches("select,input")) return;
  box.replaceChildren(...(es.length ? es.map(e => {
    const open = e.status !== "kapali", rs = h("select", { "aria-label": "Sonuç" }, Object.entries(RS).map(([k, t]) => h("option", { value: k }, t))), nt = h("input", { placeholder: "Ne yapıldı? (ör. rulman değiştirildi)", "aria-label": "Bakım notu", maxlength: 300 });
    return h("div", { class: `card ev ${e.level} ${open ? "" : "kapali"}` }, h("h3", {}, `${e.motor}: ${e.buckets.map(b => BK[b]).join(" veya ")}`), h("p", { class: "mute" }, new Date(e.opened * 1000).toLocaleString("tr-TR") + " · " + (open ? (e.status === "acik" ? "açık" : "onaylandı") : "kapalı: " + RS[e.result] + (e.note ? ` (${e.note})` : ""))),
      open && h("p", {}, e.evidence.join("; ")), open && h("div", { class: "ctl" }, e.status === "acik" && h("button", { class: "b", onclick: async () => { await api(`events/${e.id}/ack`, {}); tick(); } }, "Gördüm"), rs, nt,
        h("button", { class: "b p", onclick: async () => { await api(`events/${e.id}/close`, { result: rs.value, note: nt.value }); document.activeElement.blur(); built = null; tick(); } }, "Bakımı onayla ve kapat")));
  }) : [h("p", { class: "mute" }, "Kayıtlı olay yok. Bir motora arıza enjekte et; iki ardışık pencerede doğrulanınca burada görünür.")]));
}

/* ---------- gerçek açık veri */
function data() {
  const s = ev.srp, w = ev.wang, c1 = h("div"), c2 = h("div"), ld = w.loads.map(l => l.replace("torque", "yük "));
  $("#data").replaceChildren(h("p", { class: "tag" }, "[GERÇEK AÇIK VERİ SETİ]"), h("div", { class: "grid2" },
    card("Elektriksel güçten tork kestirimi (SRP)", h("p", {}, `${s.n} pencerede referansla korelasyon r = ${tr(s.r, 3)}. Kalibrasyondan sonra ortalama hata ${tr(s.mae)} N·m; her sınıf, diğer sınıflarda öğrenilen kalibrasyonla sınandı.`), c1,
      h("ul", { class: "mute" }, ["Referans mil sensörü değil, yük sürücüsünün tork kestirimi.", "Rs bilinmediği için hesap giriş gücüne dayanır; akı modelinin katkısı sınanmadı.", `Kalibrasyonsuz fark ${tr(s.mae_ham)} N·m; kayıplar ayrıştırılamadı.`, "Akım yönü seçilirken ölçülen tork kullanıldı."].map(t => h("li", {}, t)))),
    card("Kırık rotor çubuğu izi (Wang)", h("p", {}, "Yan bant, dört yükün dördünde de kırık çubuk sayısıyla düzenli artıyor."), c2, table(["Kırık çubuk", ...ld], w.bars.map((b, i) => [b, ...w.db[i].map(x => fx(x, 1))]), [1, 2, 3, 4]),
      h("ul", { class: "mute" }, ["n = 20: her hücre tek kayıt.", "Örnekleme hızı belgesiz; 50 kHz olarak kestirildi.", "Sağlam kayıtlar ayrı oturumdan; tek kırık çubuk sağlamdan yalnız birkaç dB ayrılıyor."].map(t => h("li", {}, t)))),
    card("3F ve 1F modu", table(["", "3F Tam Mod", "1F Hızlı Pilot"], [["Gerilim dengesizliği", "ölçülür", "ölçülemez"], ["Şebeke ile sargıyı ayırma", "kısmen", "yapılamaz"], ["Sanal tork", "var", `var; 3F'ye göre fark en çok %${tr(100 * ev.mode_p95)} (pencerelerin %95'i, dengeli şebeke)`]]), h("p", { class: "mute" }, "3F'nin arıza tespitinde daha iyi olduğu bu verilerle gösterilemedi; farkı, hesaplanabilen büyüklüklerdir."))));
  chart(c1, { series: [{ name: "Pencere", color: PH[0], pts: s.pts }], dots: true, diag: true, xl: "Referans tork (N·m)", yl: "Kestirim (N·m)", h: 290 });
  chart(c2, { series: ld.map((l, j) => ({ name: l, color: ORD[j], label: l, pts: w.bars.map((b, i) => [b, w.db[i][j]]) })), xl: "Kırık çubuk sayısı", yl: "Yan bant (dB)", h: 260, right: 58 });
}

/* ---------- uç cihaz */
function edge() {
  const out = h("div"), go = h("button", { class: "b p", onclick: async () => {
    go.disabled = true;
    try {
      const p = await api("parity/" + sel), bad = p.rows.filter(r => !r.ok).length, kb = b => tr(b / 1024) + " KB";
      out.replaceChildren(h("p", {}, h("b", {}, bad ? `✕ ${bad} öznitelik tolerans dışında` : `✓ ${p.rows.length} özniteliğin hepsi tolerans içinde eşit`), ` (${sel}, son pencere, ${p.mode})`),
        h("div", { class: "grid2" }, card("Süre (bu bilgisayarda)", table(["Motor", "Süre"], [["Saf C", tr(p.c_ms) + " ms"], ["Python", tr(p.py_ms) + " ms"]], [1]), h("p", { class: "mute" }, "Mikrodenetleyicide henüz ölçülmedi.")),
          card("Bellek", table(["Bileşen", "Boyut"], [["TinyML modeli (kod + ağırlık + çalışma alanı)", p.ae ? kb(p.ae.bytes) : "yalnız 3F modunda"], ["DSP + FFT çalışma tamponu", kb(p.workspace)], ["DSP kodu", kb(p.code)]], [1]), p.ae && h("p", {}, `TinyML skoru: Python ${tr(p.ae.py, 4)}, C ${tr(p.ae.c, 4)}. ${p.ae.ok ? "✓ Bit düzeyinde aynı" : "✕ Farklı"}. Eşik ${tr(p.ae.thr, 2)}.`), h("p", { class: "mute" }, "TinyML modeli simülatör verisiyle eğitildi."))),
        table(["Öznitelik", "Python", "C", "Durum"], p.rows.map(r => [r.ad, r.py ?? "—", r.c ?? "—", r.ok ? "✓ eşit" : "✕ farklı"]), [1, 2]));
    } catch (e) { out.replaceChildren(h("p", {}, e.message === "henüz pencere yok" ? "Henüz ölçüm penceresi yok. Canlı simülatörü açıp birkaç saniye bekle." : "Çalıştırılamadı: " + e.message)); }
    go.disabled = false;
  } }, "Python ve C'yi şimdi karşılaştır");
  $("#edge").replaceChildren(h("p", { class: "tag sim" }, "[FİZİKSEL SİMÜLASYON] Canlı motorun son penceresi iki motorla yeniden hesaplanır."), h("p", {}, go), out);
}

/* ---------- kısıtlar */
function limits() {
  const c = ev.coral, f = x => fx(x, 2);
  $("#limits").replaceChildren(h("div", { class: "grid2" },
    card("Bugün söyleyebildiklerimiz", h("ul", {}, [`Elektriksel güçten hesaplanan tork, yük sürücüsünün kestirimini r = ${tr(ev.srp.r, 3)} ile izliyor.`, "Kırık çubuk yan bandı, çubuk sayısıyla düzenli artıyor (n = 20).", "Aynı öznitelik kodu Python'da ve saf C'de eşdeğer sonuç veriyor."].map(t => h("li", {}, t)))),
    card("Henüz söyleyemediklerimiz", h("ul", {}, ["Rulman hasarını akımdan tespit ettiğimizi.", "CORAL'ın yeni motorda işe yaradığını.", "Sahadaki yanlış alarm oranını ve erken uyarı süresini."].map(t => h("li", {}, t))))),
    h("h2", {}, "Faz-2 kontrollü test düzeneği ve bobinaj verisi neden gerekli"),
    table(["Bulgu", "Ölçülen", "Neden kanıt değil", "Faz-2'de ne gerekiyor"], [
      ["Rulman (Paderborn)", `AUROC ${f(ev.paderborn)}; rastgele 0,50`, "Yöntem başarısız oldu; motor da asenkron değil", "Asenkron motorda sökülüp takılabilen rulman hasarı"],
      ["Sargı kısa devresi (MIT)", `AUROC ${f(ev.mit)}`, "Sağlam kayıtların hepsi ayrı oturumda; model oturumu öğrenmiş olabilir", "Aynı oturumda sağlam ve arızalı kayıt; bobinaj atölyesinden motorlar"],
      ["CORAL soğuk başlangıç", `AUROC, önce → sonra: Paderborn ${f(c.paderborn_kosullar[0])} → ${f(c.paderborn_kosullar[1])}; KAIST ${f(c.kaist_yukler[0])} → ${f(c.kaist_yukler[1])}; MIT ${f(c.mit_frekanslar[0])} → ${f(c.mit_frekanslar[1])}`, "Sonuç setten sete değişiyor, temiz set yok", "Aynı motorda kontrollü yük değişimi"],
      ["Alarm eşiği", `Yeni sağlam kayıtlarda %${tr(100 * Math.min(...ev.fpr), 0)}–${tr(100 * Math.max(...ev.fpr), 0)} yanlış alarm`, "Eşik sahaya hazır değil", "Haftalar süren sağlam kayıt"]]));
}

async function tick() {
  if (tab !== "live" || document.hidden) return;
  try { const id = sel, [s, d] = await Promise.all([api("state"), api("motor/" + id)]); $("#net").textContent = "● Yerel sunucu bağlı"; fleet(s.motors); events(s.events); if (id === sel) detail(d); }
  catch { $("#net").textContent = "✕ Sunucuya ulaşılamıyor"; }
}
async function show(t) {
  tab = t; location.hash = t;
  document.querySelectorAll("[role=tab]").forEach(b => b.setAttribute("aria-selected", String(b.dataset.tab === t))); document.querySelectorAll("section").forEach(s => s.classList.toggle("on", s.id === t));
  if (t === "live") return tick(); if (t === "edge") return edge();
  ev ||= await api("evidence"); t === "data" ? data() : limits();
}
document.querySelectorAll("[role=tab]").forEach(b => b.onclick = () => show(b.dataset.tab));
setInterval(tick, 2000); show(["live", "data", "edge", "limits"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "live");
