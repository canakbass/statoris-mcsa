/*
 * Statoris öznitelik motoru — saf C99, dinamik bellek yok.
 * Python referansı: dsp_ml/features.py (FEATURE_SCHEMA_VERSION aynı olmalı).
 *
 * Kullanım: çağıran bir stat_workspace_t (statik ya da .bss) ayırır ve her pencere için
 * stat_features_compute() çağırır. Girdi kanal-öncelikli düzendedir: i[k*n + t].
 */
#ifndef STAT_FEATURES_H
#define STAT_FEATURES_H

#include <stdint.h>
#include "stat_feature_names.h"

#define STAT_NFFT_MAX   16384      /* yavaş yol FFT uzunluğu üst sınırı (1 kHz'de 16,4 s) */
#define STAT_MAX_FRAMES 512        /* hızlı yol çerçeve sayısı üst sınırı (0,2 s × 512 = 102 s) */
#define STAT_MED_MAX    2048       /* yerel taban medyanı ve bant araması için pencere üst sınırı */
#ifndef STAT_FRAME_MAX
#define STAT_FRAME_MAX  8192       /* 0,2 s çerçeve; yalnız 16 kHz çalışan cihazda -DSTAT_FRAME_MAX=3200 */
#endif

/* dq_flags bitleri (features.py ile aynı) */
#define STAT_DQ_FLAT   (1u << 0)
#define STAT_DQ_CLIP   (1u << 1)
#define STAT_DQ_IMBAL  (1u << 2)
#define STAT_DQ_PNEG   (1u << 3)
#define STAT_DQ_FRANGE (1u << 4)
#define STAT_DQ_NAN    (1u << 5)
#define STAT_DQ_SUPPLY (1u << 6)
#define STAT_DQ_SHORT  (1u << 7)

/* Etiket bilgisi. Bilinmeyen değerler için 0 verilir (Python'daki None). */
typedef struct {
    float f_nom;
    int   pole_pairs;
    float P_rated, V_rated, I_rated, eta, rpm_rated, Rs;
    float k_start, pf_locked;
    int   n_balls;
    float ball_d, pitch_d, contact_deg;
    int   dol_supply;
} stat_motor_cfg_t;

/* Tüm çalışma belleği (MCU'da .bss). Boyutu: sizeof(stat_workspace_t). */
typedef struct {
    float xa[STAT_NFFT_MAX];          /* seyreltilmiş akım fazı a (halka → doğrusal) */
    float pr[STAT_NFFT_MAX];          /* seyreltilmiş yük vekili */
    float re[STAT_NFFT_MAX / 2];      /* FFT çalışma alanı (gerçek FFT, yarı boy) */
    float im[STAT_NFFT_MAX / 2];
    float Xa[STAT_NFFT_MAX / 2 + 1];  /* akım spektrumu büyüklüğü */
    float te_fr[STAT_MAX_FRAMES];     /* çerçeve başına tork (dalgalanma için) */
    float med[STAT_MED_MAX];          /* medyan için geçici */
    float frame[STAT_FRAME_MAX];      /* bir çerçevenin tek kanalı */
} stat_workspace_t;

void stat_cfg_default(stat_motor_cfg_t *cfg);

/* i: n_i×n (n_i = 1..3), v: n_v×n (n_v = 0, 1 ya da 3; NULL olabilir).
 * f_track ≤ 0 → hızlı yol, aynı pencerenin yavaş yol f0'ını kullanır (PC/eşdeğerlik).
 * MCU'da bir önceki pencerenin f0'ı verilir.
 * out: STAT_N_FEATURES değer (NaN = hesaplanamadı). Dönüş: 0 başarı, <0 hata. */
int stat_features_compute(stat_workspace_t *ws, const stat_motor_cfg_t *cfg,
                          const float *i, int n_i, const float *v, int n_v, int n,
                          float fs, float f_track, float *out);

#endif
