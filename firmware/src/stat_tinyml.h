/* Statoris TinyML otomatik kodlayıcı çıkarımı — INT8, saf C99, dinamik bellek yok.
 * Python karşılığı: dsp_ml/tinyml.py:int8_score (bit-eşdeğer). */
#ifndef STAT_TINYML_H
#define STAT_TINYML_H

#include <stdint.h>

#define STAT_AE_MAX_WIDTH 32   /* en geniş katman (öznitelik sayısı ≤ 32) */

typedef struct {
    const int8_t  *W;          /* (n_out × n_in), satır öncelikli */
    const int32_t *b;
    int n_in, n_out;
    int32_t M0;                /* yeniden ölçekleme: M0 · 2^-shift */
    int shift;
    int relu;
} stat_ae_layer_t;

typedef struct {
    int d, n_layers;
    float s_in, s_out_last;
    const float *mu, *sd;      /* standartlaştırma */
    const stat_ae_layer_t *layers;
} stat_ae_model_t;

/* Aktivasyon arenası (çağıran ayırır; MCU'da .bss) */
typedef struct { int8_t a[STAT_AE_MAX_WIDTH], b[STAT_AE_MAX_WIDTH]; float z[STAT_AE_MAX_WIDTH]; } stat_ae_arena_t;

/* x: ham öznitelikler (model.d adet, sırası modeldeki gibi). NaN → ortalama (z = 0). Dönüş: yeniden kurma MSE. */
float stat_ae_score(const stat_ae_model_t *m, const float *x, stat_ae_arena_t *ar);

#endif
