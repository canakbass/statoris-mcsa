#include "stat_tinyml.h"

#include <math.h>

static int64_t rshift_round(int64_t x, int sh) {   /* sıfırdan uzağa yuvarlama, Python ile aynı */
    int64_t half = (int64_t)1 << (sh - 1);
    return x >= 0 ? (x + half) >> sh : -((-x + half) >> sh);
}

float stat_ae_score(const stat_ae_model_t *m, const float *x, stat_ae_arena_t *ar) {
    int i, j, li;
    int8_t *in = ar->a, *out = ar->b;
    for (i = 0; i < m->d; i++) {
        float z = isfinite(x[i]) ? (x[i] - m->mu[i]) / m->sd[i] : 0.0f;
        float q = floorf(z / m->s_in + 0.5f);
        if (q > 127.0f) q = 127.0f;
        if (q < -127.0f) q = -127.0f;
        ar->z[i] = z;
        in[i] = (int8_t)q;
    }
    for (li = 0; li < m->n_layers; li++) {
        const stat_ae_layer_t *L = &m->layers[li];
        for (j = 0; j < L->n_out; j++) {
            int64_t acc = L->b[j];
            for (i = 0; i < L->n_in; i++) acc += (int64_t)L->W[j * L->n_in + i] * in[i];
            int64_t y = rshift_round(acc * (int64_t)L->M0, L->shift);
            int64_t lo = L->relu ? 0 : -127;
            if (y < lo) y = lo;
            if (y > 127) y = 127;
            out[j] = (int8_t)y;
        }
        { int8_t *t = in; in = out; out = t; }
    }
    double err = 0.0;
    for (i = 0; i < m->d; i++) {
        float rec = (float)in[i] * m->s_out_last;
        double e = (double)(rec - ar->z[i]);
        err += e * e;
    }
    return (float)(err / m->d);
}
