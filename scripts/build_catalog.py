"""catalog.json (Kaggle denetim çıktısı) → data/DATASET_CATALOG.md

Ölçülen tüm sayılar catalog.json'dan gelir; bu betikteki elle yazılmış metin yalnız
yorum ve karar notlarıdır ("Yorum" başlıkları altında). Kullanım:
    .venv/bin/python scripts/build_catalog.py kaggle/m0_inspect/out/catalog.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Elle yazılmış yorumlar: ölçüm değil, karar ve yorum.
NOTES = {
    "paderborn": {
        "role": "Kova 4 (rulman) — 'rulman hasarı stator akımında görünür mü' kanıtı; çalışma koşulları arası CORAL deneyi.",
        "decision": "KULLANILACAK, ama asenkron motor iddialarının kanıtı olarak DEĞİL. Motor PMSM: ölçülen temel frekans "
                    "1500 rpm'de ~100 Hz, 900 rpm'de ~60 Hz → 4 kutup çifti, inverter beslemeli.",
    },
    "kaist": {
        "role": "Kova 4 (iç/dış bilezik, eksen kaçıklığı, dengesizlik) — asenkron motor akımında; 0/2/4 N·m yük kaymasıyla CORAL deneyi.",
        "decision": "KULLANILACAK. Akımdaki f ± ~24,3 Hz yan bantları motor dönme frekansını (~1455 rpm, 4 kutup) gösteriyor; "
                    "README'deki 3010 rpm muhtemelen aktarma sonrası test mili. BPFO dosyalarında iki akım kanalı eksik → "
                    "dış bilezik sınıfı yalnız tek faz akımla kullanılır. Bir fazın genliği sürekli ~%22 düşük → kanal kazanç farkı "
                    "(kalibrasyon katmanının gerekçesi).",
    },
    "mit_itsc": {
        "role": "Kova 3 (sargı kısa devresi), VFD beslemesi 30–60 Hz — temel frekans izlemenin sınanması.",
        "decision": "KANIT OLARAK KULLANILMAZ (M3 bulgusu). Dosya adı alanı B = besleme frekansı (ölçülen f0 ile doğrulandı); C muhtemelen yük. "
                    "M0'da 'A = kısa devre şiddeti 0–6' diye yaptığım kestirim YANLIŞ çıktı: I₂/I₁ A ile tekdüze artmıyor (A=1 ve A=4'te sağlamdan "
                    "düşük); A büyük olasılıkla (kısa devre fazı × seviye) kodu. Ayrıca sağlam kayıtların tümü ayrı ve son oturumda (kayıt sayacı "
                    "2264–2616) → oturum karışıklığı. CH1 akı sensörü gibi, CH2–CH4 polarite düzeltmesiyle dengeli 3 faz akım.",
    },
    "wang_brb": {
        "role": "Kova 3 (0–4 kırık çubuk × 4 yük) — tek 3I+3V set: Tam Mod, VUF ve sanal tork.",
        "decision": "KULLANILACAK, iki düzeltmeyle: (1) fs = 50 kHz / şebeke 60 Hz KESTİRİMİ (60 Hz hipotezi her dosyada ~50 004 Hz "
                    "veriyor); (2) 'Normal' klasöründe gerilim kanal sırası arıza klasörlerinden farklı (güç faktörü ~0) → yükleyicide "
                    "permütasyon düzeltmesi zorunlu, yoksa model kablolama farkını 'arıza' diye öğrenir (sızıntı). M1'de ilk algoritmanın "
                    "r3b/r4b torque10 dosyalarında döngüsel permütasyonlar arasında rastgele seçip cosφ ≈ 0,15 bulduğu görüldü "
                    "(döngüsel permütasyonların açı yayılımı aynıdır); Q > 0 + P > 0 kısıtlı algoritmayla yeniden işlendi. Kalkış geçici rejimi "
                    "kayıtların ilk yarısında; kararlı rejim son %50'den alınır. USP/IEEE DataPort setiyle aynı kaynaktan olabilir (kestirim).",
    },
    "liman_c": {
        "role": "Kova 3 (çubuk, sargı) + Kova 4 (rulman), 6 yük dilimi, 1,5 kW 380 V 50 Hz motor.",
        "decision": "KULLANILACAK, 'motor grubu dışı (OOD)' olarak raporlanır: her durum ayrı fiziksel motordan. Kırık çubuk grubunda "
                    "f(1−2s) yan bandı görünüyor (fiziksel tutarlılık). Akım birimi belgesiz → yalnız oran/dB öznitelikleri.",
    },
    "garcia_perez_drilled_bar": {
        "role": "Kova 3 şiddet kademesi (0→10 mm delinmiş çubuk) — öznitelik monotonluğu testi.",
        "decision": "KULLANILACAK. Tek faz, kalkış rejimi; kararlı kuyruk kısa. README'deki kalite bayrakları (usable_until_sample vb.) "
                    "yükleyicide uygulanır. Sağlam/1 mm/2 mm arasındaki oturum karışıklığı raporda belirtilir.",
    },
    "srp_pump_drive": {
        "role": "Kova 2 (yük rejimleri: yetersiz sıvı, gaz, yabancı madde) — sanal torkun proses ayrımı.",
        "decision": "KULLANILACAK, 'emüle pompa' etiketiyle. Ia, Ib, V12, V23 (3 telli ölçüm) + tork referans/geri beslemesi; 1 kHz. "
                    "Eğitim/doğrulama bölmesi yayıncıda kayıt düzeyinde.",
    },
}

BUCKET_NAMES = {0: "Sağlam", 1: "1 Şebeke/Pano", 2: "2 Proses/Yük", 3: "3 Motor İçi", 4: "4 Mekanik"}


def mb(x):
    return f"{x / 1e6:,.1f} MB".replace(",", " ") if x else "—"


def labels_table(r: dict) -> list[str]:
    lab = r.get("labels") or {}
    if not lab:
        return ["_(etiket tablosu yok — bkz. dosya adı alanları)_", ""]
    out = ["| Etiket | Kova | Sayı / ayrıntı |", "|---|---|---|"]
    for k, v in lab.items():
        b = v.get("bucket")
        detail = {kk: vv for kk, vv in v.items() if kk not in ("bucket", "files")}
        if "files" in v:
            detail["dosya"] = len(v["files"])
        out.append(f"| {k} | {BUCKET_NAMES.get(b, '?')} | {json.dumps(detail, ensure_ascii=False)} |")
    return out + [""]


def channels_block(r: dict) -> list[str]:
    ch = r.get("channels")
    if ch is None:
        return ["_kanal bilgisi okunamadı_", ""]
    return ["```json", json.dumps(ch, ensure_ascii=False, indent=1)[:2500], "```", ""]


def checks_block(r: dict, n: int = 6) -> list[str]:
    cs = (r.get("physics_checks") or [])[:n]
    if not cs:
        return []
    out = ["<details><summary>Fiziksel sağlama ölçümleri (ilk {} örnek)</summary>".format(len(cs)), "", "```json"]
    for c in cs:
        out.append(json.dumps(c, ensure_ascii=False)[:1200])
    return out + ["```", "</details>", ""]


def render(cat: dict) -> str:
    L = ["# Statoris — Veri Seti Kataloğu (Milestone 0)", "",
         f"_Otomatik üretildi: `scripts/build_catalog.py` ← Kaggle denetimi `{cat['generated']}`. "
         "Sayıların tamamı `scripts/inspect_datasets.py` ölçümlerinden gelir; 'Yorum' kısımları elle yazılmıştır._", "",
         "**Veri stratejisi:** Ham veri ve eğitim Kaggle'da (`canakbasss/statoris-m0-dataset-inspect`). "
         "Yerele yalnızca demo ve C eşdeğerlik testi için küçük işlenmiş dilimler iner. Bütçe dışı ya da giriş gerektiren setler: "
         "[MANUAL_DOWNLOADS.md](MANUAL_DOWNLOADS.md).", "",
         "## Özet", "",
         "| Set | Etiket | Motor | Biçim | Dosya | Boyut | Durum |", "|---|---|---|---|---|---|---|"]
    for r in cat["datasets"]:
        status = "❌ " + r["error"][:60] if "error" in r else "✅ denetlendi"
        L.append(f"| [{r.get('name', r['id'])[:60]}](#{r['id']}) | {r.get('label_tag', '')} | {r.get('motor', '')[:60]} | "
                 f"{r.get('format', '')} | {r.get('n_files', '—')} | {mb(r.get('disk_bytes'))} | {status} |")
    L += ["", "## Kova kapsamı", "",
          "| Kova | Gerçek açık veri | Simülasyon |", "|---|---|---|",
          "| 1 Şebeke/Pano | Wang (VUF ölçülebilir, ama arıza sınıfı yok) | ✅ dengesizlik, harmonik, gevşek kontak |",
          "| 2 Proses/Yük | SRP (emüle pompa) | ✅ kavitasyon, tıkanma, kuru çalışma |",
          "| 3 Motor İçi | Wang, LIMAN-C, Garcia-Perez, MIT | ✅ kırık çubuk, sargı kısa devresi |",
          "| 4 Mekanik | KAIST, LIMAN-C, Paderborn (PMSM) | ✅ rulman, eksen kaçıklığı, sürtünme |", "",
          "**Boşluk:** Kova 1 için gerçek arıza verisi yok; yalnız simülasyon. Kavitasyonlu gerçek santrifüj pompa verisi "
          "(4TU, 20,8 GB) onay bekliyor.", ""]
    for r in cat["datasets"]:
        nid = r["id"]
        note = NOTES.get(nid, {})
        L += [f"## {r.get('name', nid)}", f'<a id="{nid}"></a>', "",
              f"- **Etiket:** {r.get('label_tag', '')}",
              f"- **Kaynak:** {r.get('source_url', '')}",
              f"- **Erişim:** {r.get('access', '')}",
              f"- **Lisans:** {r.get('license', '')}",
              f"- **Atıf:** {r.get('citation', '')}",
              f"- **Motor:** {r.get('motor', '')}",
              f"- **Biçim / dosya / boyut:** {r.get('format', '')} / {r.get('n_files', '—')} / {mb(r.get('disk_bytes'))}"
              + (f" (açık: {mb(r.get('uncompressed_bytes'))})" if r.get("uncompressed_bytes") else ""),
              f"- **Denetim süresi:** {r.get('inspect_seconds', '—')} s", ""]
        if "error" in r:
            L += [f"**Denetim hatası:** `{r['error']}`", ""]
        L += ["### Kanallar", ""] + channels_block(r)
        for extra in ("fs_estimate", "filename_fields", "fs_hz_from_header", "files_with_missing_current"):
            if extra in r:
                L += [f"**{extra}:**", "```json", json.dumps(r[extra], ensure_ascii=False, indent=1)[:1500], "```", ""]
        L += ["### Etiketler ve kova eşlemesi", ""] + labels_table(r)
        L += checks_block(r)
        if r.get("warnings"):
            L += ["### Uyarılar (denetimden)", ""] + [f"- {w}" for w in r["warnings"]] + [""]
        if note:
            L += ["### Yorum", "", f"- **Rol:** {note['role']}", f"- **Karar:** {note['decision']}", ""]
    L += ["## Elenen adaylar", "",
          "| Set | Neden |", "|---|---|",
          "| CWRU rulman | Yalnız titreşim, motor akımı yok |",
          "| Wrocław SCIM (Zenodo 8203070) | Yalnız termal görüntü; CC BY-NC-ND |",
          "| BBIM2023 (Mendeley f5ksvkrp73) | Simülasyon, 2 kHz |",
          "| KAIST PMSM stator (Mendeley rgn5brrgrn) | PMSM |",
          "| Zenodo 18907022 | Yalnız makale PDF'i |",
          "| Zenodo 17048028 | 1150 Hz, yalnız kalkış; Garcia-Perez daha iyi |", ""]
    return "\n".join(L)


if __name__ == "__main__":
    # Birden çok denetim çıktısı verilebilir; sonraki dosyadaki HATASIZ kayıt öncekinin yerini alır.
    srcs = [Path(s) for s in sys.argv[1:]] or [ROOT / "kaggle/m0_inspect/out/catalog.json"]
    cat = json.loads(srcs[0].read_text())
    for s in srcs[1:]:
        extra = json.loads(s.read_text())
        for r in extra["datasets"]:
            if "error" in r:
                continue
            ids = [i for i, x in enumerate(cat["datasets"])
                   if x["id"] == r["id"] or x["id"].split("_")[0] == r["id"].split("_")[0]]
            if ids:
                cat["datasets"][ids[0]] = r
            else:
                cat["datasets"].append(r)
        cat["generated"] += " + " + extra["generated"]
    (ROOT / "data" / "catalog.json").write_text(json.dumps(cat, indent=1, ensure_ascii=False))
    out = ROOT / "data" / "DATASET_CATALOG.md"
    out.write_text(render(cat))
    print("yazıldı:", out, len(out.read_text()), "karakter")
