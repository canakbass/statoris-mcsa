"""Açık veri setleri için MotorConfig (etiket bilgisi). Kaynak: DATASET_CATALOG.md.
Bilinmeyen değerler None; tahmin edilenler ASSUMED listesinde açıkça yazılı."""
from __future__ import annotations

from dsp_ml.features import MotorConfig

CONFIGS: dict[str, MotorConfig] = {
    # LIMAN-C nominal_motor_configuration.yaml: АИР 80B4, 1,5 kW, 380 V/50 Hz, 6,39 A, η %78, 1390 rpm, 6204
    "liman_c": MotorConfig(f_nom=50.0, pole_pairs=2, P_rated=1500.0, V_rated=380.0, eta=0.78,   # I_rated YOK: akımın birimi belgesiz (C4)
                           rpm_rated=1390.0, n_balls=8, ball_d=7.94, pitch_d=34.5),
    # Garcia-Perez README: WEG 00136APE48T, 1 hp, 220 V, 60 Hz, 2 kutup (p = 1), 28 çubuk
    "garcia_perez": MotorConfig(f_nom=60.0, pole_pairs=1, P_rated=746.0, V_rated=220.0),
    # KAIST: akımdaki f ± ~24,3 Hz yan bantları → 4 kutup (p = 2); besleme VFD ~48,5 Hz; NSK 6205 (README)
    "kaist": MotorConfig(f_nom=48.5, pole_pairs=2, n_balls=9, ball_d=7.90, pitch_d=38.5, dol_supply=False),
    # Wang: 60 Hz, ~120 V faz (220 V hat) ölçüldü; kutup sayısı belgesiz
    "wang_brb": MotorConfig(f_nom=60.0, pole_pairs=2, V_rated=220.0),
    # MIT: besleme frekansı dosyaya göre değişir (30–60 Hz, VFD) → f_nom pencere başına atanır
    "mit_itsc": MotorConfig(f_nom=60.0, pole_pairs=2, dol_supply=False),
    # SRP: şebekeye bağlı asenkron makine, 3 çift kutup, 50 Hz, ~400 V hat (ölçüldü)
    "srp_pump": MotorConfig(f_nom=50.0, pole_pairs=3, V_rated=400.0),
    # Paderborn: PMSM, 4 çift kutup, inverter (1500 rpm → 100 Hz, 900 rpm → 60 Hz); kayma kavramı yok
    "paderborn": MotorConfig(f_nom=100.0, pole_pairs=4, dol_supply=False),
}

# Tahmin edilen alanlar (rapor ve katalog için belge niteliğinde)
ASSUMED = {
    "wang_brb": ["pole_pairs = 2 (belgesiz)"],
    "mit_itsc": ["pole_pairs = 2 (belgesiz)", "f_nom = dosya adındaki B alanı"],
    "kaist": ["pole_pairs = 2 (akımdan çıkarım)", "f_nom = ölçülen ~48,5 Hz"],
    "paderborn": ["PMSM: kayma/BRB öznitelikleri anlamsız; yalnız rulman yan bantları ve genel öznitelikler"],
}


def config_for(dataset: str, f_line_nominal: float | None = None, load_label: str = "") -> MotorConfig:
    from dataclasses import replace
    cfg = CONFIGS[dataset]
    if dataset == "mit_itsc" and f_line_nominal:
        cfg = replace(cfg, f_nom=float(f_line_nominal))
    if dataset == "paderborn" and load_label.startswith("N09"):
        cfg = replace(cfg, f_nom=60.0)
    return cfg
