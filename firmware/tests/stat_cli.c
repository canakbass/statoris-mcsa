/*
 * Eşdeğerlik/ölçüm aracı: ikili girdi dosyasını okur, stat_features_compute() çalıştırır,
 * öznitelikleri satır başına bir değer olarak yazar; süreyi stderr'e yazar.
 * Biçim (küçük uçlu): int32 magic 'STAT', int32 n_i, n_v, n; float fs, f_track;
 *   float cfg[15] = f_nom, pole_pairs, P_rated, V_rated, I_rated, eta, rpm_rated, Rs,
 *                   k_start, pf_locked, n_balls, ball_d, pitch_d, contact_deg, dol_supply;
 *   float i[n_i*n], v[n_v*n].
 * Kullanım: stat_cli girdi.bin [tekrar]
 */
#define _POSIX_C_SOURCE 199309L
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "stat_features.h"

static stat_workspace_t WS;   /* .bss — MCU'daki gibi statik */

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "kullanım: %s girdi.bin [tekrar]\n", argv[0]); return 2; }
    int repeat = argc > 2 ? atoi(argv[2]) : 1;
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror("fopen"); return 2; }
    int hdr[4]; float ff[2], c[15];
    if (fread(hdr, 4, 4, f) != 4 || hdr[0] != 0x54415453 || fread(ff, 4, 2, f) != 2 || fread(c, 4, 15, f) != 15) {
        fprintf(stderr, "başlık okunamadı\n"); return 2;
    }
    int n_i = hdr[1], n_v = hdr[2], n = hdr[3];
    float *i = malloc(sizeof(float) * (size_t)n_i * n);          /* yalnız araçta: girdi dosyası tamponu */
    float *v = n_v ? malloc(sizeof(float) * (size_t)n_v * n) : NULL;
    if (!i || (n_v && !v)) { fprintf(stderr, "bellek\n"); return 2; }
    if (fread(i, 4, (size_t)n_i * n, f) != (size_t)n_i * n || (n_v && fread(v, 4, (size_t)n_v * n, f) != (size_t)n_v * n)) {
        fprintf(stderr, "veri okunamadı\n"); return 2;
    }
    fclose(f);
    stat_motor_cfg_t cfg;
    stat_cfg_default(&cfg);
    cfg.f_nom = c[0]; cfg.pole_pairs = (int)c[1]; cfg.P_rated = c[2]; cfg.V_rated = c[3]; cfg.I_rated = c[4];
    cfg.eta = c[5]; cfg.rpm_rated = c[6]; cfg.Rs = c[7]; cfg.k_start = c[8]; cfg.pf_locked = c[9];
    cfg.n_balls = (int)c[10]; cfg.ball_d = c[11]; cfg.pitch_d = c[12]; cfg.contact_deg = c[13]; cfg.dol_supply = (int)c[14];
    float out[STAT_N_FEATURES];
    struct timespec t0, t1;
    int rc = 0, r;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    for (r = 0; r < repeat; r++) rc = stat_features_compute(&WS, &cfg, i, n_i, v, n_v, n, ff[0], ff[1], out);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    double us = ((t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec)) / 1e3 / repeat;
    if (rc != 0) { fprintf(stderr, "hata kodu %d\n", rc); return 1; }
    for (r = 0; r < STAT_N_FEATURES; r++) printf("%s %.9g\n", STAT_FEATURE_NAMES[r], out[r]);
    fprintf(stderr, "sure_us %.1f\nworkspace_bytes %zu\n", us, sizeof(stat_workspace_t));
    free(i); free(v);
    return 0;
}
