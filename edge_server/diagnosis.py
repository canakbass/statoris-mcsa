"""Karar katmanı (ARCHITECTURE §3–5): kalite kapısı → yük → anomali → 4 kova / ayırt edilemedi.

Saf fonksiyonlar; sunucu, test ve değerlendirme aynı kodu kullanır. Eşikler [FİZİKSEL SİMÜLASYON]
üzerinde seçildi: boru hattı gösterimidir, saha başarımı iddiası değildir (DECISIONS J4).
"""
from __future__ import annotations

import numpy as np

from dsp_ml.features import MotorConfig, dq_describe

FS, WIN_S = 16000.0, 8.4                                  # 1 kHz'de 8192 noktalı FFT
CFG = MotorConfig(f_nom=50, pole_pairs=2, P_rated=7500, V_rated=400, I_rated=14.2, eta=0.88, rpm_rated=1455,
                  Rs=0.9, n_balls=8, ball_d=15.08, pitch_d=65.0)
BINS = [(0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.2)]
COMMON = ["I2_I1", "THD_I", "THD_V", "BRB_lsb_db", "BRB_usb_db", "ECC_db", "BRG_o_db", "BRG_i_db", "LF_ripple", "env_hf"]
FEATS = {"3F": COMMON + ["VUF", "I2_res"], "1F": COMMON}
BLOCK = 1 | 2 | 4 | 8 | 16 | 32 | 64                      # bu bayraklardan biri varsa skorlanmaz (C9)

BUCKETS = {1: "Şebeke / Pano", 2: "Proses / Yük", 3: "Motor İçi (Rotor / Sargı)", 4: "Mekanik / Aktarma"}
ACTIONS = {
    1: "Motoru sökme; panodaki gevşek klemens, kontaktör veya şebeke beslemesini kontrol et.",
    2: "Pompa emiş hattında tıkanma, kavitasyon, kuru çalışma veya vana kontrolü yap.",
    3: "Yedek motoru hazırla ve ilk planlı duruşta değişim planla.",
    4: "Mekanik bakım ekibini yönlendir; yağlama, kayış gerginliği, kaplin ayarı ve rulman kontrolü yap.",
}


def bin_of(lam: float) -> int | None:
    return next((k for k, (a, b) in enumerate(BINS) if a <= lam < b), None)


def fit_bin(X: np.ndarray) -> dict:
    """Yalnız sağlam pencereler; eşik ayrılmış son %20'den (G5)."""
    from sklearn.covariance import LedoitWolf
    n = int(0.8 * len(X)); tr, ho = X[:n], X[n:]
    mu, sd = tr.mean(0), np.maximum(tr.std(0), 1e-6)
    P = LedoitWolf().fit((tr - mu) / sd).precision_
    z = (ho - mu) / sd
    return {"mu": mu.tolist(), "sd": sd.tolist(), "P": P.tolist(), "thr": float(1.5 * np.max(np.einsum("ij,jk,ik->i", z, P, z)))}


def diagnose(f: dict, base: dict, mode: str = "3F", duty: tuple = (0.2, 1.2), vfd: bool = False, rise: str | None = None) -> dict:
    """f: extract() çıktısı, duty: motorun öğrenilmiş yük aralığı (λ), rise: yük artışı "yavas" | "ani" | None.
    Yük yönü kuralı santrifüj pompa ve radyal fan içindir; hacimsel ya da eksenel makinede tıkanma gücü artırır."""
    out = {"durum": "normal", "kovalar": [], "kanit": [], "eylem": [], "skor": None, "not": "", "lam": f["lam"]}
    if vfd:
        return out | {"durum": "deneysel", "not": "VFD: Deneysel / Faz-2 Ar-Ge Hedefi. Karar üretilmez."}
    dq = int(f["dq_flags"])
    if dq & BLOCK:
        extra = " Ağır şebeke dengesizliği de olabilir; 1F modunda ayrılamaz." if mode == "1F" and dq & 4 else ""
        return out | {"durum": "olcum_sorunu", "not": "Ölçüm sorunu: " + ", ".join(dq_describe(dq & BLOCK)) + ". Kurulum ekibine yönlendir." + extra}
    lam = f["lam"]
    k = bin_of(lam)
    ev: dict[int, list[str]] = {}

    def add(b, txt):
        ev.setdefault(b, []).append(txt)

    if k is not None:
        B, names = base[mode][k], FEATS[mode]
        x = np.array([f[n] for n in names], float); mu, sd = np.array(B["mu"]), np.array(B["sd"])
        z = np.where(np.isfinite(x), (x - mu) / sd, 0.0)
        out["skor"] = float(z @ np.array(B["P"]) @ z / B["thr"])          # 1,0 = eşik
        zz = dict(zip(names, z))
        hit = lambda n, lim, zmin=5.0: n in zz and zz[n] > zmin and f[n] > lim   # noqa: E731  istatistiksel VE pratik anlamlı
        # Gerçek arıza TEK çizgiyi yükseltir; kavitasyon ve gevşek kontak bütün çizgi pencerelerini birden yükseltir.
        # (Dış bilezik çizgisi bu rulmanda f − dönme frekansına katlanır; ikisi tek "mekanik" çizgi sayılır.)
        # Eksantriklik ve rulman çizgileri aynı (mekanik) gruptur: iç bilezik arızası ikisini de yükseltir.
        mek = max((v for v in (f["ECC_db"], f["BRG_o_db"], f["BRG_i_db"]) if np.isfinite(v)), default=-200.0)
        brb = f["BRB_lsb_db"] if np.isfinite(f["BRB_lsb_db"]) else -200.0
        raised = hit("BRB_lsb_db", -55) or hit("ECC_db", -58) or hit("BRG_o_db", -58) or hit("BRG_i_db", -58)
        single = raised and abs(brb - mek) > 20
        contact = f["contact_events"] >= 2
        if contact:
            add(1, f"tek fazda {int(f['contact_events'])} ani akım sıçraması")
        if hit("VUF", 0.01):
            add(1, f"gerilim dengesizliği %{100 * f['VUF']:.1f}")
        if hit("THD_V", 0.03):
            add(1, f"gerilim THD %{100 * f['THD_V']:.1f}")
        if single and brb > mek:
            add(3, f"kırık çubuk yan bandı {brb:.0f} dB")
            if brb < -42:                                     # zayıf iz: önce ucuz kontrol
                add(1, "çok hafif gevşek kontak da benzer iz bırakır; önce klemensleri kontrol et")
        elif single:
            inner = f["BRG_i_db"] == mek
            add(4, f"mekanik yan bant {mek:.0f} dB (" + ("rulman iç bilezik" if inner else "eksantriklik ya da rulman dış bilezik") + ")")
        elif not contact and hit("LF_ripple", 0.03):
            add(2, f"geniş bantlı güç dalgalanması {f['LF_ripple']:.3f}")
        elif not contact and raised:
            add(1, "geniş bantlı düzensizlik: gevşek kontak olabilir"); add(2, "düzensiz proses yükü de aynı izi bırakır")
        if not contact and mode == "3F" and hit("I2_res", 0.02) and not hit("VUF", 0.01):
            add(3, f"gerilimle açıklanamayan negatif sıra akımı %{100 * f['I2_res']:.1f}")
            add(1, "motor tarafı gevşek bağlantı da aynı izi bırakır")
        if not contact and mode == "1F" and hit("I2_I1", 0.03):
            add(1, f"negatif sıra akımı %{100 * f['I2_I1']:.1f}"); add(3, "1F modunda şebeke ile sargı ayrılamaz")
    rng = f"λ = {lam:.2f}; öğrenilmiş normal {duty[0]:.2f}–{duty[1]:.2f}"
    if not ev and lam < duty[0]:
        add(2, f"yük normalin altına düştü ({rng}): tıkanma, kapalı vana ya da kuru çalışma")
    elif not ev and lam > duty[1]:
        if rise == "yavas":
            add(4, f"yük yavaş yavaş arttı ({rng}): mekanik sürtünme")
        else:
            add(2, f"yük aniden arttı ({rng}): debi artmış olabilir"); add(4, "ani mekanik sıkışma da olabilir")
    if ev:
        out["kovalar"] = sorted(ev); out["kanit"] = [t for b in sorted(ev) for t in ev[b]]
        out["eylem"] = [ACTIONS[b] for b in sorted(ev)]; out["durum"] = "uyari"
    elif out["skor"] is not None and out["skor"] > 1:
        out |= {"durum": "izle", "not": "Anomali skoru eşiğin üstünde, ama bir kovaya bağlanacak kanıt yok."}
    if mode == "1F":
        out["not"] = (out["not"] + " Kova 1: Sınırlı Teşhis (1F Modu).").strip()
    return out
