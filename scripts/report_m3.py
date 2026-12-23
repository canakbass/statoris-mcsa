"""M3 raporu: kaggle/archive/m3 (m3_results.json + features.parquet) → RESULTS.md'nin M3 bölümü.
Tüm sayılar bu betikte hesaplanır; yorum cümleleri yalnız eşik kurallarına bağlıdır (DECISIONS J3)."""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ARCH = ROOT / "kaggle" / "archive" / "m3"


def _au(y, s) -> float:
    from sklearn.metrics import roc_auc_score
    y, s = np.asarray(y), np.asarray(s, float)
    k = np.isfinite(s)
    return float(roc_auc_score(y[k], s[k])) if len(set(y[k])) == 2 else float("nan")


def f3(x) -> str:
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.3f}"


def srp_frame(F):
    s = F[(F.dataset == "srp_pump") & (F["mode"] == "3F") & ((F.dq_flags.astype(int) & 1) == 0)].copy()
    s["I2"] = (s[["I_rms_a", "I_rms_b", "I_rms_c"]] ** 2).mean(axis=1)
    s["T"] = s.aux_CSF_torque_feedback
    return s


def srp_calibrated(s) -> dict:
    """Sınıf dışı kalibrasyon: T = a + b·T_sanal diğer sınıflarda öğrenilir, dışarıda bırakılan sınıfta sınanır."""
    err, raw = [], []
    for c in s.fault.unique():
        tr, te = s[s.fault != c], s[s.fault == c]
        b, a = np.polyfit(tr.Te, tr["T"], 1)
        err += list(np.abs(a + b * te.Te - te["T"])); raw += list(np.abs(te.Te - te["T"]))
    return {"mae": float(np.mean(err)), "p95": float(np.percentile(err, 95)), "mae_ham": float(np.mean(raw))}


def wang_table(F):
    w = F[(F.dataset == "wang_brb") & (F["mode"] == "3F")].copy()
    w["n"] = (w.severity * 4).round().astype(int)
    return w.pivot(index="n", columns="load_label", values="BRB_lsb_db")


def evidence() -> dict:
    """Arayüzün 'Gerçek Açık Veri' ve 'Kısıtlar' sekmeleri için sayılar (elle sayı yok)."""
    warnings.simplefilter("ignore")
    R, F = json.loads((ARCH / "m3_results.json").read_text()), pd.read_parquet(ARCH / "features.parquet")
    s, e = srp_frame(F), R["E1_srp_sanal_tork"]
    pts = []
    for c in s.fault.unique():                       # her sınıf, diğer sınıflarda öğrenilen kalibrasyonla
        b, a = np.polyfit(s[s.fault != c].Te, s[s.fault != c]["T"], 1)
        pts += [[round(float(x), 1), round(float(a + b * y), 1)] for x, y in zip(s[s.fault == c]["T"], s[s.fault == c].Te)]
    W, E2 = wang_table(F), R["E2_anomali"]
    cor = {k: [float(np.mean([x[c] for x in v])) for c in ("AUROC_uyarlamasiz", "AUROC_CORAL")] for k, v in R["E3_coral"].items()}
    return {"srp": {"n": e["n"], "r": e["pearson_r"], "pts": pts[::3], **srp_calibrated(s)}, "mode_p95": e["1F_tork_hatasi"]["p95_mutlak_bagil"],
            "wang": {"loads": list(W.columns), "bars": [int(x) for x in W.index], "db": W.round(1).values.tolist()},
            "paderborn": E2["paderborn"]["AUROC"], "mit": E2["mit_itsc"]["AUROC"], "fpr": [E2[k]["FPR_esikte"] for k in ("mit_itsc", "liman_c", "paderborn")], "coral": cor}


def section() -> list[str]:
    warnings.simplefilter("ignore")
    R = json.loads((ARCH / "m3_results.json").read_text())
    F = pd.read_parquet(ARCH / "features.parquet")
    L = ["## M3 — Gerçek açık veride değerlendirme", "",
         f"- Kaynak: Kaggle `statoris-m3-eval` ({R['olusturma']}); {len(F)} öznitelik satırı, {R['hata_sayisi']} hata.",
         "- Bölme: koşul (yük/çalışma noktası) başına, **birim** (rulman / kayıt / dosya) bazında; aynı birim eğitim ve testte bulunmaz (kodda assert).",
         "- Anomali modeli: yük/koşul başına Mahalanobis (Ledoit–Wolf), yalnız sağlam eğitim; eşik = modele girmeyen ayrılmış sağlam birimlerin skorlarının %99'u (DECISIONS G5).",
         "- Etiketler: tümü `[GERÇEK AÇIK VERİ SETİ]`.", ""]

    # ---------------- E1
    e = R["E1_srp_sanal_tork"]
    k = e["kayip_ayristirma"]
    s = srp_frame(F); cal = srp_calibrated(s)
    L += ["### E1 — Sanal tork, ölçülmüş torka karşı (SRP, 3F)", "",
          "| Ölçü | Değer |", "|---|---|",
          f"| Pencere | {e['n']} (2 duran makine penceresi veri kalitesi kapısında elendi) |",
          f"| Pearson r | **{e['pearson_r']:.4f}** |",
          f"| Eğim (T_sanal = a·T_ölçülen + b) | {e['egim']:.3f} |",
          f"| Kesişim | {e['kesisim_Nm']:.2f} N·m |",
          f"| Fark (T_sanal − T_ölçülen), medyan ± std | {e['fark_medyan_Nm']:.2f} ± {e['fark_std_Nm']:.2f} N·m |",
          f"| Sınıf dışı kalibrasyondan sonra ortalama mutlak hata (ham: {cal['mae_ham']:.1f} N·m) | **{cal['mae']:.2f} N·m** (%95: {cal['p95']:.2f}) |",
          f"| 1F ile 3F sanal tork farkı (ölçülen torka göre DEĞİL; dengeli şebeke), medyan / %95 mutlak | {100 * e['1F_tork_hatasi']['medyan_bagil']:.2f}% / {100 * e['1F_tork_hatasi']['p95_mutlak_bagil']:.2f}% |",
          "", "| Sınıf | n | T_sanal | T_ölçülen | Fark |", "|---|---|---|---|---|"]
    for c in e["sinif"]:
        L.append(f"| {c['fault']} | {int(c['n'])} | {c['Te']:.1f} | {c['T_fb']:.1f} | {c['fark']:.1f} |")
    L += ["",
          "**Sınırlar (sonucu okurken şart):**",
          "- Rs bilinmediği için 0 alındı. Bu durumda sanal tork = **giriş gücü / senkron hız**; akı modelinin ek katkısı bu sette sınanmadı.",
          f"- ~{e['fark_medyan_Nm']:.0f} N·m fark toplam kayba karşılık gelir. Akım yalnız {np.sqrt(s.I2.min()):.0f}–{np.sqrt(s.I2.max()):.0f} A arasında değiştiği ve "
          f"torkla birlikte arttığı (r = {np.corrcoef(s.I2, s['T'])[0, 1]:.2f}) için bakır, demir ve sürtünme kaybı **ayrıştırılamaz**.",
          f"- Eğim {e['egim']:.2f}: kutup çifti ya da √3 gibi büyük ölçek hatası yok; %10 mertebesinde bir ölçek farkı dışlanamaz.",
          "- Referans bir mil tork sensörü değil, yükleme sürücüsünün kestirimi.",
          "- Akım yönü (tüm düzenek için tek sabit, 898/898 pencere) seçilirken ölçülen tork kullanıldı; seçim tamamen bağımsız değil.", ""]

    # ---------------- E2
    E2 = R["E2_anomali"]
    verdict = {
        "srp_pump": None,
        "garcia_perez": "Sınırlı: sağlam/1 mm/2 mm oturum karışıklığı (README); kırık çubuk özniteliği pencerelerin ~%50'sinde hesaplanamıyor (kısa kuyruk)",
        "mit_itsc": "**Kanıt değil**: sağlam kayıtların tümü ayrı ve son oturumda (kayıt sayacı); 'A' etiketi şiddet değil (aşağıda)",
        "liman_c": "**Kanıt değil**: sağlam ve arızalı farklı fiziksel motorlar (OOD); yüksek AUROC motor farkını yansıtır",
        "paderborn": "**Başarısız** (şans altı); motor PMSM",
        "kaist": "Gösterge: yük başına tek sağlam kayıt, zamansal bölme, sağlam test penceresi çok az",
    }
    L += ["### E2 — Anomali tespiti (yalnız sağlam veriyle öğrenme)", "",
          "| Set | Protokol | Sağlam / arıza | AUROC [%95 GA] | Eşikte FPR / TPR | Kanıt değeri |", "|---|---|---|---|---|---|"]
    for ds in ("garcia_perez", "mit_itsc", "liman_c", "paderborn", "kaist"):
        r = E2[ds]
        if "AUROC" not in r:
            continue
        ci = r.get("AUROC_CI95")
        ci_s = f" [{ci[0]:.3f}, {ci[1]:.3f}]" if ci else ""
        n_s = f"{r.get('n_saglam', r.get('n_saglam_test'))} / {r['n_ariza']}"
        thr = f"{r['FPR_esikte']:.2f} / {r['TPR_esikte']:.2f}" if "FPR_esikte" in r else "—"
        L.append(f"| {ds} | {r['protokol']} | {n_s} | {r['AUROC']:.3f}{ci_s} | {thr} | {verdict[ds]} |")
    s3 = R["E4_modlar"]["srp_3F"]
    L.append(f"| srp_pump (3F) | {s3['protokol']} | {s3['n_saglam']} / {s3['n_ariza']} | {s3['AUROC']:.3f} "
             f"[{s3['AUROC_CI95'][0]:.3f}, {s3['AUROC_CI95'][1]:.3f}] | {s3['FPR_esikte']:.2f} / {s3['TPR_esikte']:.2f} | "
             "**Kanıt değil**: her sınıf ayrı kayıt bloğunda (oturum karışıklığı), yük düzeyi de farklı; pompa emüle |")
    L += [""]
    # Paderborn teşhisi
    p = F[F.dataset == "paderborn"].copy(); p["y"] = (p.bucket != 0).astype(int)
    pi2 = [_au(g.y, g.I2_I1) for _, g in p.groupby("load_label")]
    L += [f"**Paderborn teşhisi:** Tek başına I₂/I₁ koşul başına AUROC {min(pi2):.2f}–{max(pi2):.2f} veriyor, ama 9 öznitelikli Mahalanobis "
          f"{E2['paderborn']['AUROC']:.2f}'ye düşüyor; olası neden PMSM'de anlamsız kalan öznitelikler (sınanmadı)."
          " Test sonucuna bakarak öznitelik seçmek sızıntı olacağından **düzeltilmedi**; ürün için ders: öznitelik "
          "maskesi motor türüne göre ÖNCEDEN tanımlanmalı (DECISIONS B5/ekipman maskesi).", ""]
    # MIT teşhisi
    m = F[F.dataset == "mit_itsc"].copy(); m["A"] = (m.severity * 6).round().astype(int)
    m["cond"] = m.split_group.str.extract(r"(B\d+_C\d+)")[0]
    m["cnt"] = m.recording_id.str.extract(r"^\d+_c(\d+)")[0].astype(int)
    rows = []
    for A in range(1, 7):
        vals = [_au((g.A == A).astype(int), g.I2_I1) for _, g in m[m.A.isin([0, A])].groupby("cond") if g.A.nunique() == 2]
        rng = m[m.A == A].cnt
        rows.append(f"| A={A} | {np.nanmean(vals):.2f} | {rng.min()}–{rng.max()} |")
    r0 = m[m.A == 0].cnt
    L += ["**MIT teşhisi** (I₂/I₁, sağlama (A=0) karşı, koşul içi AUROC ortalaması; kayıt sayacı aralığı):", "",
          "| Düzey | AUROC(I₂/I₁) | Kayıt sayacı |", "|---|---|---|", f"| A=0 (sağlam) | — | {r0.min()}–{r0.max()} |"] + rows + [
          "", "'A' şiddet sırası olsaydı AUROC A ile tekdüze artardı; A=1 ve A=4'te sağlamdan DÜŞÜK, A=3/5/6'da yüksek. En olası yorum: "
          "A = (kısa devre fazı × seviye) kodu; kısa devrenin fazına göre motorun doğal dengesizliği büyüyor ya da sönüyor (fiziksel olarak "
          "tutarlı, I₂ artığının açısı bunu ayırır). Ayrıca sağlam kayıtların tümü ayrı ve en son oturumda. **Sonuç: M0'daki etiket kestirimi "
          "yanlıştı; MIT sonuçları kanıt olarak kullanılmaz.**", ""]
    # Garcia teşhisi
    from scipy.stats import spearmanr
    g = F[(F.dataset == "garcia_perez") & (F.load_frac > 0)].copy(); g["depth"] = (g.severity * 10).round().astype(int)
    nanr = g.BRB_lsb_db.isna().mean()
    f = g[np.isfinite(g.BRB_lsb_db)]
    s = f[f.depth.between(3, 10)]; rho = spearmanr(s.depth, s.BRB_lsb_db)
    a310 = _au((f[(f.depth == 0) | f.depth.between(3, 10)].depth > 0).astype(int), f[(f.depth == 0) | f.depth.between(3, 10)].BRB_lsb_db)
    L += [f"**Garcia-Perez teşhisi:** Yüklü kayıtlarda BRB yan bandı pencerelerin %{100 * nanr:.0f}'inde hesaplanamıyor (kalkış sonrası kuyruk kısa). "
          f"Hesaplanabilenlerde 3–10 mm ile sağlam arası AUROC {a310:.2f} (oturum karışıklığı riski var). Karışıklıktan bağımsız doz–yanıt "
          f"(3–10 mm içinde derinlik ↔ BRB dB): Spearman ρ = {rho.statistic:.2f}, p = {rho.pvalue:.1e}, n = {len(s)}. **Zayıf ama anlamlı.**", ""]

    W = wang_table(F); fp = [E2[k]["FPR_esikte"] for k in ("mit_itsc", "liman_c", "paderborn")]
    mono = int(sum((np.diff(W[c].to_numpy()) > 0).all() for c in W.columns))
    L += ["**Wang doz–yanıt** (kırık çubuk yan bandı, dB; satır = kırık çubuk sayısı, sütun = yük):", "",
          "| Kırık çubuk | " + " | ".join(W.columns) + " |", "|---|" + "---|" * len(W.columns)]
    L += [f"| {n} | " + " | ".join(f"{x:.1f}" for x in r) + " |" for n, r in zip(W.index, W.to_numpy())]
    L += ["", f"Yan bant **{len(W.columns)} yükün {mono}'ünde tekdüze artıyor**. Her hücre tek kayıt (n = 20); sağlam kayıtların gerilim kablolaması farklı "
          "(ayrı oturum), o yüzden en temiz kanıt 1→4 çubuk artışıdır. Tek kırık çubuk sağlamdan yalnız birkaç dB ayrılıyor.", "",
          f"**Eşik uyarısı:** MIT, LIMAN-C ve Paderborn'da eşik yeni sağlam kayıtlarda %{100 * min(fp):.0f}–{100 * max(fp):.0f} yanlış alarm verdi; AUROC yüksek olsa bile eşik sahaya hazır değil.", ""]

    # ---------------- E3
    E3 = R["E3_coral"]
    L += ["### E3 — CORAL ile soğuk başlangıç (yeni yük/koşul/frekans)", "",
          "| Set (hedef sayısı) | AUROC uyarlamasız | yalnız ortalama kaydırma | CORAL | hedefte sıfırdan | Kanıt değeri |", "|---|---|---|---|---|---|"]
    notes = {"kaist_yukler": "Gösterge değil: hedef başına 4–15 sağlam test penceresi",
             "paderborn_kosullar": "Taban model başarısız (E2) → CORAL anlamsız; zarar veriyor",
             "mit_frekanslar": "Kanıt değil: MIT oturum karışıklığı (E2)"}
    for key, lst in E3.items():
        if not lst:
            continue
        mean = lambda c: float(np.nanmean([x[c] if x[c] is not None else np.nan for x in lst]))  # noqa: E731
        L.append(f"| {key} ({len(lst)}) | {mean('AUROC_uyarlamasiz'):.3f} | {mean('AUROC_ortalama_kaydirma'):.3f} | "
                 f"{mean('AUROC_CORAL'):.3f} | {f3(mean('AUROC_hedefte_sifirdan'))} | {notes[key]} |")
    L += ["", "**Sonuç:** Bu açık verilerle CORAL'ın soğuk başlangıca katkısı **gösterilemedi**. MIT'te ortalama artış var, ama o set "
          "karışıklık nedeniyle kanıt değil; KAIST'te örnek çok az; Paderborn'da taban model çalışmıyor. 'Deep CORAL' iddiası "
          "için temiz kanıt, aynı motorda kontrollü yük değişimi olan bir veriyle (ESP32 + gerçek motor adımı) üretilmeli.", ""]

    # ---------------- E4
    E4 = R["E4_modlar"]
    sl = F.groupby("dataset").slip_src.apply(lambda x: (x == 0).mean())
    l = F[F.dataset == "liman_c"]; sel = l.fault.isin(["healthy", "broken_bar"])
    liman_brb = _au((l[sel].fault == "broken_bar").astype(int), l[sel].BRB_lsb_db)
    L += ["### E4 — Tam mod (3F) / 1F / yalnız akım", "",
          "| Ölçü | 3F | 1F | Yalnız akım |", "|---|---|---|---|",
          f"| Wang: kırık çubuk yan bandı AUROC (n=20) | {E4['wang_3F']['AUROC_BRB_lsb_db']:.3f} | {E4['wang_1F']['AUROC_BRB_lsb_db']:.3f} | {E4['wang_I_only']['AUROC_BRB_lsb_db']:.3f} |",
          f"| SRP: proses anomali AUROC | {E4['srp_3F']['AUROC']:.4f} | {E4['srp_1F']['AUROC']:.4f} | {E4['srp_I_only']['AUROC']:.4f} |",
          f"| Sanal tork / güç kullanılabilir mi | evet | evet (tork hatası %95 ≤ {100 * e['1F_tork_hatasi']['p95_mutlak_bagil']:.1f}%) | hayır |",
          "", "| Set | Bağımsız kayma (akımdaki f±fᵣ) bulunan pencere oranı |", "|---|---|"]
    for ds, v in sl.items():
        L.append(f"| {ds} | %{100 * v:.0f} |")
    md = l.groupby("fault").BRB_lsb_db.median()
    L += ["",
          f"**LIMAN-C (yalnız akım):** Kırık çubuk yan bandı AUROC {liman_brb:.2f} (kırık çubuk {md['broken_bar']:.0f} dB, sağlam {md['healthy']:.0f} dB). Motorlar farklı olduğu için "
          "tespit kanıtı sayılmaz. Bu setteki ilk sonuç (0,44) bir yapılandırma hatasıydı: birimi belgesiz akım 6,39 A'ya bölünmüş, kayma yanlış çıkmış, yan bant yanlış yerde aranmıştı.", "",
          "**Mod farkı:** Bu verilerde 3F'nin *tespit* üstünlüğü ölçülemedi (Wang'da üç mod aynı). 3F'nin farkı tanım gereği: sanal tork, VUF ve I₂ artığı yalnız gerilimle hesaplanır.", "",
          "### M3 özeti — söylenebilecek ve söylenemeyecek olanlar", "",
          "| Söylenebilir | Söylenemez / henüz kanıt yok |", "|---|---|",
          f"| Elektriksel güçten hesaplanan tork, yük sürücüsünün tork kestirimini r = {e['pearson_r']:.3f} ile izliyor; kalibrasyonla hata {cal['mae']:.1f} N·m (SRP, 898 pencere) | Akı modelinin ya da Rs telafisinin doğruluğu; mil torku doğruluğu |",
          f"| Kırık çubuk yan bandı {len(W.columns)} yükün {mono}'ünde çubuk sayısıyla tekdüze artıyor (Wang, n = 20) | Rulman hasarının akımdan tespiti (Paderborn {E2['paderborn']['AUROC']:.2f}) |",
          f"| 1F ve 3F sanal tork, dengeli şebekede %95 ≤ %{100 * e['1F_tork_hatasi']['p95_mutlak_bagil']:.1f} farklı | 3F'nin tespit üstünlüğü; sargı kısa devresi (MIT), proses ayrımı (SRP), LIMAN-C: karışıklık var |",
          "| — | CORAL katkısı; yanlış alarm oranı; erken uyarı süresi |", ""]
    return L


if __name__ == "__main__":
    import sys
    if "--json" in sys.argv:
        Path(sys.argv[-1]).write_text(json.dumps(evidence(), ensure_ascii=False)); raise SystemExit
    print("\n".join(section()))
