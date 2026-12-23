/* TinyML eşdeğerlik aracı: girdi = int32 n, int32 d, float x[n*d]; çıktı = satır başına skor. */
#include <stdio.h>
#include <stdlib.h>
#include "stat_tinyml.h"
#include "tinyml_model.h"

static stat_ae_arena_t ARENA;

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    int hd[2];
    if (!f || fread(hd, 4, 2, f) != 2 || hd[1] != TINYML_MODEL.d) { fprintf(stderr, "girdi/boyut hatası\n"); return 2; }
    float *x = malloc(sizeof(float) * (size_t)hd[0] * hd[1]);
    if (!x || fread(x, 4, (size_t)hd[0] * hd[1], f) != (size_t)hd[0] * hd[1]) return 2;
    for (int r = 0; r < hd[0]; r++) printf("%.9g\n", stat_ae_score(&TINYML_MODEL, x + (size_t)r * hd[1], &ARENA));
    fprintf(stderr, "arena_bytes %zu\n", sizeof(stat_ae_arena_t));
    free(x); fclose(f);
    return 0;
}
