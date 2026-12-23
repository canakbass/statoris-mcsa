/*
 * Statoris öznitelik motoru — saf C99 uygulaması.
 * dsp_ml/features.py'yi ADIM ADIM izler; sapmalar eşdeğerlik testinde (tests/test_parity.py) yakalanır.
 * Dinamik bellek yok; tüm tamponlar stat_workspace_t içinde.
 */
#include "stat_features.h"

#include <math.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

typedef struct { double re, im; } cplx;

static cplx c_make(double r, double i) { cplx z; z.re = r; z.im = i; return z; }
static cplx c_add(cplx a, cplx b) { return c_make(a.re + b.re, a.im + b.im); }
static cplx c_sub(cplx a, cplx b) { return c_make(a.re - b.re, a.im - b.im); }
static cplx c_mul(cplx a, cplx b) { return c_make(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re); }
static cplx c_scale(cplx a, double s) { return c_make(a.re * s, a.im * s); }
static cplx c_conj(cplx a) { return c_make(a.re, -a.im); }
static double c_abs(cplx a) { return hypot(a.re, a.im); }
static cplx c_div(cplx a, cplx b) {
    double d = b.re * b.re + b.im * b.im;
    return c_make((a.re * b.re + a.im * b.im) / d, (a.im * b.re - a.re * b.im) / d);
}

static const double BUTTER4_Q[2] = {0.54119610014619701, 1.3065629648763766};

static int rnd(double x) { return (int)floor(x + 0.5); }

void stat_cfg_default(stat_motor_cfg_t *c) {
    memset(c, 0, sizeof(*c));
    c->f_nom = 50.0f; c->pole_pairs = 2; c->eta = 0.88f; c->k_start = 6.5f; c->pf_locked = 0.30f;
    c->dol_supply = 1;
}

/* ------------------------------------------------------------- biquad (RBJ, DF2T) */
typedef struct { double b0, b1, b2, a1, a2, z1, z2; } biquad_t;

static void bq_lowpass(biquad_t *f, double fc, double fs, double q) {
    double w = 2.0 * M_PI * fc / fs, c = cos(w), s = sin(w), al = s / (2.0 * q), a0 = 1.0 + al;
    f->b0 = (1.0 - c) / 2.0 / a0; f->b1 = (1.0 - c) / a0; f->b2 = (1.0 - c) / 2.0 / a0;
    f->a1 = -2.0 * c / a0; f->a2 = (1.0 - al) / a0; f->z1 = f->z2 = 0.0;
}

static void bq_highpass(biquad_t *f, double fc, double fs, double q) {
    double w = 2.0 * M_PI * fc / fs, c = cos(w), s = sin(w), al = s / (2.0 * q), a0 = 1.0 + al;
    f->b0 = (1.0 + c) / 2.0 / a0; f->b1 = -(1.0 + c) / a0; f->b2 = (1.0 + c) / 2.0 / a0;
    f->a1 = -2.0 * c / a0; f->a2 = (1.0 - al) / a0; f->z1 = f->z2 = 0.0;
}

static double bq_step(biquad_t *f, double x) {
    double y = f->b0 * x + f->z1;
    f->z1 = f->b1 * x - f->a1 * y + f->z2;
    f->z2 = f->b2 * x - f->a2 * y;
    return y;
}

/* ------------------------------------------------------------- FFT ve spektrum */
static void fft_inplace(float *re, float *im, int n) {
    int i, j, k, len;
    for (i = 1, j = 0; i < n; i++) {                 /* bit ters çevirme */
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) { float t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; }
    }
    for (len = 2; len <= n; len <<= 1) {
        double dr = cos(-2.0 * M_PI / len), di = sin(-2.0 * M_PI / len), wr = 1.0, wi = 0.0;
        for (k = 0; k < len / 2; k++) {               /* döner katsayı: aşama başına bir cos/sin */
            double tr = wr * dr - wi * di;
            for (i = k; i < n; i += len) {
                int b = i + len / 2;
                double vr = re[b] * wr - im[b] * wi, vi = re[b] * wi + im[b] * wr, ur = re[i], ui = im[i];
                re[i] = (float)(ur + vr); im[i] = (float)(ui + vi);
                re[b] = (float)(ur - vr); im[b] = (float)(ui - vi);
            }
            wi = wr * di + wi * dr; wr = tr;
        }
    }
}

/* rfft((x − ortalama)·Hann): n gerçek örnek n/2 karmaşık noktaya paketlenir (yarı bellek). Büyüklük: rfft_mag(). */
static void rfft(stat_workspace_t *ws, const float *x, int n) {
    double mean = 0.0, c = 1.0, s = 0.0, dc = cos(2.0 * M_PI / n), ds = sin(2.0 * M_PI / n);
    int k;
    for (k = 0; k < n; k++) mean += x[k];
    mean /= n;
    for (k = 0; k < n; k++) {
        double cn = c * dc - s * ds;
        (k & 1 ? ws->im : ws->re)[k / 2] = (float)((x[k] - mean) * (0.5 - 0.5 * c));
        s = s * dc + c * ds; c = cn;
    }
    fft_inplace(ws->re, ws->im, n / 2);
}

static double rfft_mag(const stat_workspace_t *ws, int n, int k) {
    int m = n / 2, a = k % m, b = (m - k) % m;
    double er = 0.5 * ((double)ws->re[a] + ws->re[b]), ei = 0.5 * ((double)ws->im[a] - ws->im[b]);
    double or_ = 0.5 * ((double)ws->im[a] + ws->im[b]), oi = -0.5 * ((double)ws->re[a] - ws->re[b]);
    double wr = cos(2.0 * M_PI * k / n), wi = -sin(2.0 * M_PI * k / n);
    return hypot(er + or_ * wr - oi * wi, ei + or_ * wi + oi * wr);
}

static double interp_peak(const float *X, int n_bins, int k) {
    if (k > 0 && k < n_bins - 1 && X[k - 1] > 0 && X[k + 1] > 0 && X[k] > 0) {
        double a = log(X[k - 1]), b = log(X[k]), c = log(X[k + 1]), den = a - 2.0 * b + c;
        return k + (den != 0.0 ? 0.5 * (a - c) / den : 0.0);
    }
    return (double)k;
}

static int argmax_range(const float *X, int ka, int kb) {
    int k, best = ka;
    for (k = ka + 1; k <= kb; k++) if (X[k] > X[best]) best = k;
    return best;
}

/* [fa, fb] içinde, |f − f0| < 3Δf ana lobu hariç en büyük bin; bulunamazsa NaN */
static double band_peak(const float *X, int n_bins, double df, double fa, double fb, double f0, double *f_at) {
    int ka = (int)ceil(fa / df), kb = (int)floor(fb / df), k, bk = -1;
    double best = -1.0;
    if (ka < 1) ka = 1;
    if (kb > n_bins - 1) kb = n_bins - 1;
    for (k = ka; k <= kb; k++) {
        if (fabs(k * df - f0) < 3.0 * df) continue;
        if (X[k] > best) { best = X[k]; bk = k; }
    }
    if (bk < 0) { if (f_at) *f_at = NAN; return NAN; }
    if (f_at) *f_at = bk * df;
    return best;
}

static double db(double a, double ref) {
    return (a > 0 && ref > 0 && isfinite(a)) ? 20.0 * log10(a / ref) : NAN;
}

static double nanmax2(double a, double b) {
    if (isnan(a)) return b;
    if (isnan(b)) return a;
    return a > b ? a : b;
}

static double median(float *buf, int n) {  /* eklemeli sıralama; n küçük */
    int i, j;
    for (i = 1; i < n; i++) { float t = buf[i]; for (j = i - 1; j >= 0 && buf[j] > t; j--) buf[j + 1] = buf[j]; buf[j + 1] = t; }
    return (n % 2) ? buf[n / 2] : 0.5 * ((double)buf[n / 2 - 1] + buf[n / 2]);
}

/* Çerçeveyi yerinde Hann ile pencerele (periyodik Hann, w[n] = 0.5 − 0.5·cos(2πn/L)).
 * cos(2πn/L) trigonometri çağrısı olmadan döner fazörle üretilir (double; 8192 adımda hata < 1e-12). Dönüş: Σw. */
static double window_frame(float *x, int L) {
    double c = 1.0, s = 0.0, dc = cos(2.0 * M_PI / L), ds = sin(2.0 * M_PI / L), sw = 0.0;
    int n;
    for (n = 0; n < L; n++) {
        double w = 0.5 - 0.5 * c, cn;
        x[n] = (float)(w * x[n]);
        sw += w;
        cn = c * dc - s * ds; s = s * dc + c * ds; c = cn;
    }
    return sw;
}

/* Pencerelenmiş çerçevede tek bin DFT — tepe genlik fazörü (en sıcak döngü: pencere başına ~8 milyon adım).
 * İç döngü float32'dir (ESP32-S3'te double donanımı yok); fazör 64 örnekte bir double ile tazelenir, hata birikmez. */
static cplx bin_phasor_w(const float *xw, int L, double f, double fs, double sw) {
    const double ang = 2.0 * M_PI * f / fs, Dr = cos(64.0 * ang), Di = sin(64.0 * ang);
    const float dr = (float)cos(ang), di = (float)sin(ang);
    double Cr = 1.0, Ci = 0.0, sr = 0.0, si = 0.0;
    int n0, n;
    for (n0 = 0; n0 < L; n0 += 64) {
        float cr = (float)Cr, ci = (float)Ci, ar = 0.0f, ai = 0.0f;
        const int end = n0 + 64 < L ? n0 + 64 : L;
        for (n = n0; n < end; n++) {
            const float cn = cr * dr - ci * di;
            ar += xw[n] * cr; ai += xw[n] * ci;
            ci = ci * dr + cr * di; cr = cn;
        }
        sr += ar; si += ai;
        { const double cn = Cr * Dr - Ci * Di; Ci = Ci * Dr + Cr * Di; Cr = cn; }
    }
    return c_make(2.0 * sr / sw, -2.0 * si / sw);
}

/* halka tamponu yerinde doğrusala çevir (üç ters çevirme) */
static void reverse(float *a, int lo, int hi) {
    while (lo < hi) { float t = a[lo]; a[lo] = a[hi]; a[hi] = t; lo++; hi--; }
}
static void rotate_left(float *a, int n, int r) {
    if (r <= 0 || r >= n) return;
    reverse(a, 0, r - 1); reverse(a, r, n - 1); reverse(a, 0, n - 1);
}

/* ======================================================================= ana fonksiyon */
int stat_features_compute(stat_workspace_t *ws, const stat_motor_cfg_t *cfg,
                          const float *i, int n_i, const float *v, int n_v, int n,
                          float fs_f, float f_track, float *out) {
    const double fs = fs_f;
    const cplx A3 = c_make(-0.5, 0.86602540378443864676), A3s = c_make(-0.5, -0.86602540378443864676);
    unsigned dq = 0;
    int k, t;
    for (k = 0; k < STAT_N_FEATURES; k++) out[k] = NAN;
    if (n_i < 1 || n_i > 3 || n < 16 || (n_v != 0 && n_v != 1 && n_v != 3)) return -1;
    if (v == NULL) n_v = 0;

    /* -------- NaN taraması (Python: nan_to_num ile sıfırlanır; burada okurken sıfır sayılır) */
    for (k = 0; k < n_i * n; k++) if (!isfinite(i[k])) { dq |= STAT_DQ_NAN; break; }
    for (k = 0; k < n_v * n; k++) if (!isfinite(v[k])) { dq |= STAT_DQ_NAN; break; }
#define IX(ch, tt) (isfinite(i[(ch) * n + (tt)]) ? (double)i[(ch) * n + (tt)] : 0.0)
#define VX(ch, tt) (isfinite(v[(ch) * n + (tt)]) ? (double)v[(ch) * n + (tt)] : 0.0)

    /* ====================== yavaş yol: alçak geçiren + seyreltme, halka tampona yaz */
    int D = rnd(fs / 1000.0);
    if (D < 1) D = 1;
    const double fs_s = fs / D;
    biquad_t lp_a[2], lp_p[2];
    for (k = 0; k < 2; k++) { bq_lowpass(&lp_a[k], 0.4 * fs_s, fs, BUTTER4_Q[k]); lp_p[k] = lp_a[k]; }
    long n_slow = 0;
    int wpos = 0;
    for (t = 0; t < n; t++) {
        double xa = IX(0, t), pv = 0.0;
        if (n_v == 3) {
            int nk = n_i == 3 ? 3 : n_i;
            for (k = 0; k < nk; k++) pv += VX(k, t) * IX(k, t);
        } else {
            for (k = 0; k < n_i; k++) { double q = IX(k, t); pv += q * q; }
        }
        if (D > 1) {
            for (k = 0; k < 2; k++) { xa = bq_step(&lp_a[k], xa); pv = bq_step(&lp_p[k], pv); }
            if ((t % D) != D - 1) continue;
        }
        ws->xa[wpos] = (float)xa; ws->pr[wpos] = (float)pv;
        wpos = (wpos + 1) % STAT_NFFT_MAX;
        n_slow++;
    }
    if (n_slow < 64) return -2;
    int nfft = 1;
    while ((long)nfft * 2 <= n_slow && nfft * 2 <= STAT_NFFT_MAX) nfft *= 2;
    /* son nfft örneği doğrusal düzene getir: halkada en eski örnek wpos'ta (n_slow ≥ kapasite ise) */
    if (n_slow >= STAT_NFFT_MAX) {
        rotate_left(ws->xa, STAT_NFFT_MAX, wpos); rotate_left(ws->pr, STAT_NFFT_MAX, wpos);
    }
    int avail = n_slow >= STAT_NFFT_MAX ? STAT_NFFT_MAX : (int)n_slow;
    float *xa_lin = ws->xa + (avail - nfft);
    float *pr_lin = ws->pr + (avail - nfft);
    const int nb = nfft / 2 + 1;
    const double dfs = fs_s / nfft;
    rfft(ws, xa_lin, nfft);
    for (k = 0; k < nb; k++) ws->Xa[k] = (float)rfft_mag(ws, nfft, k);

    double lo = cfg->f_nom * 0.5 > 5.0 ? cfg->f_nom * 0.5 : 5.0;
    double hi = 1.5 * cfg->f_nom < 0.5 * fs_s - 2.0 * dfs ? 1.5 * cfg->f_nom : 0.5 * fs_s - 2.0 * dfs;
    int ka = (int)ceil(lo / dfs), kb = (int)floor(hi / dfs);
    int k0 = argmax_range(ws->Xa, ka, kb);
    double f0 = interp_peak(ws->Xa, nb, k0) * dfs;
    double A0 = ws->Xa[k0 - 1];
    if (ws->Xa[k0] > A0) A0 = ws->Xa[k0];
    if (ws->Xa[k0 + 1] > A0) A0 = ws->Xa[k0 + 1];
    out[SF_F0] = (float)f0;

    /* pencere içi frekans kayması: iki yarının f0'ı (yalnız aranan bant ws->med'e yazılır) */
    const int half = nfft / 2;
    const double dh = fs_s / half, df_thr = 0.25 * dh > 0.05 ? 0.25 * dh : 0.05;
    {
        int a_ = (int)ceil(lo / dh), m = (int)floor(hi / dh) - a_ + 3, s;     /* a_−1 … b_+1 */
        double fh[2];
        if (m > STAT_MED_MAX) return -5;
        for (s = 0; s < 2; s++) {
            rfft(ws, xa_lin + s * half, half);
            for (k = 0; k < m; k++) ws->med[k] = (float)rfft_mag(ws, half, a_ - 1 + k);
            fh[s] = (a_ - 1 + interp_peak(ws->med, m, argmax_range(ws->med, 1, m - 2))) * dh;
        }
        out[SF_DF_SLOW] = (float)(fh[1] - fh[0]);
    }

    /* ====================== hızlı yol: 0,2 s çerçeveler */
    const double ft = (f_track > 0) ? (double)f_track : f0;
    const int L = rnd(0.2 * fs);
    const int nfr = n / L;
    if (nfr == 0) { out[SF_DQ_FLAGS] = (float)(dq | STAT_DQ_SHORT); return 0; }
    if (nfr > STAT_MAX_FRAMES) return -3;
    int hmax = (int)floor(0.5 * fs / ft - 1e-9);
    if (hmax > 13) hmax = 13;
    int use_hp = fs > 2600.0;
    biquad_t hp;
    double hp_sumsq = 0.0;
    if (use_hp) {
        bq_highpass(&hp, 1000.0, fs, 0.70710678118654752);
        for (t = 0; t < nfr * L; t++) { double y = bq_step(&hp, IX(0, t)); hp_sumsq += y * y; }
    }
    double sumsq_i[3] = {0, 0, 0}, sumsq_v[3] = {0, 0, 0};
    double acc_I2I1 = 0, acc_VUF = 0, acc_I2r = 0, acc_P = 0, acc_Q = 0, acc_Te = 0, acc_THDI = 0, acc_THDV = 0,
           acc_H5 = 0, acc_H7 = 0;
    cplx I2r_ph = c_make(0, 0);
    double prev_rn[3] = {0, 0, 0}, contact = 0.0;
    const int p = cfg->pole_pairs;
    const double Rs = cfg->Rs > 0 ? cfg->Rs : 0.0;
    int have_Yn = 0;
    cplx Yn = c_make(0, 0);
    if (cfg->V_rated > 0 && cfg->I_rated > 0) {
        double Vph = cfg->V_rated / sqrt(3.0), mag = cfg->k_start * cfg->I_rated / Vph, ang = -acos(cfg->pf_locked);
        Yn = c_make(mag * cos(ang), mag * sin(ang)); have_Yn = 1;
    }
    float *buf = ws->frame;
    if (L > STAT_FRAME_MAX) return -4;
    int fi, h;
    for (fi = 0; fi < nfr; fi++) {
        const int base = fi * L;
        cplx Ip[3], Vp[3], I1 = c_make(0, 0), I2 = c_make(0, 0);
        double rms_fr[3];
        double h1_i = 0.0, hs2_i = 0.0, h5_i = 0.0, h7_i = 0.0;
        for (k = 0; k < n_i; k++) {
            double ss = 0.0, sw;
            for (t = 0; t < L; t++) { double q = IX(k, base + t); buf[t] = (float)q; ss += q * q; }
            sumsq_i[k] += ss; rms_fr[k] = sqrt(ss / L);
            sw = window_frame(buf, L);
            Ip[k] = bin_phasor_w(buf, L, ft, fs, sw);
            if (k == 0) {                                   /* harmonikler: faz a akımı, aynı pencereli tampon */
                h1_i = c_abs(Ip[0]);
                for (h = 2; h <= hmax; h++) {
                    double a = c_abs(bin_phasor_w(buf, L, h * ft, fs, sw));
                    hs2_i += a * a;
                    if (h == 5) h5_i = a;
                    if (h == 7) h7_i = a;
                }
            }
        }
        if (n_i == 3) {
            I1 = c_scale(c_add(c_add(Ip[0], c_mul(A3, Ip[1])), c_mul(A3s, Ip[2])), 1.0 / 3.0);
            I2 = c_scale(c_add(c_add(Ip[0], c_mul(A3s, Ip[1])), c_mul(A3, Ip[2])), 1.0 / 3.0);
            if (c_abs(I1) > 0) acc_I2I1 += c_abs(I2) / c_abs(I1);
        }
        if (h1_i > 0) { acc_THDI += sqrt(hs2_i) / h1_i; acc_H5 += hmax >= 5 ? h5_i / h1_i : 0.0; acc_H7 += hmax >= 7 ? h7_i / h1_i : 0.0; }
        /* kontak olayları: fazlar arası göreli RMS sıçraması */
        if (n_i > 1) {
            double m = 0.0, rn[3];
            for (k = 0; k < n_i; k++) m += rms_fr[k];
            m /= n_i;
            if (m < 1e-12) m = 1e-12;
            for (k = 0; k < n_i; k++) rn[k] = rms_fr[k] / m;
            if (fi > 0) {
                int ev = 0;
                for (k = 0; k < n_i; k++) if (fabs(rn[k] - prev_rn[k]) > 0.05) ev = 1;
                contact += ev;
            }
            for (k = 0; k < n_i; k++) prev_rn[k] = rn[k];
        }
        if (n_v > 0) {
            double h1_v = 0.0, hs2_v = 0.0;
            for (k = 0; k < n_v; k++) {
                double ss = 0.0, sw;
                for (t = 0; t < L; t++) { double q = VX(k, base + t); buf[t] = (float)q; ss += q * q; }
                sumsq_v[k] += ss;
                sw = window_frame(buf, L);
                Vp[k] = bin_phasor_w(buf, L, ft, fs, sw);
                if (k == 0) {
                    h1_v = c_abs(Vp[0]);
                    for (h = 2; h <= hmax; h++) { double a = c_abs(bin_phasor_w(buf, L, h * ft, fs, sw)); hs2_v += a * a; }
                }
            }
            if (n_v == 1) { Vp[1] = c_mul(Vp[0], A3s); Vp[2] = c_mul(Vp[0], A3); }
            if (h1_v > 0) acc_THDV += sqrt(hs2_v) / h1_v;
            if (n_i == 3) {
                cplx V1 = c_scale(c_add(c_add(Vp[0], c_mul(A3, Vp[1])), c_mul(A3s, Vp[2])), 1.0 / 3.0);
                cplx V2 = c_scale(c_add(c_add(Vp[0], c_mul(A3s, Vp[1])), c_mul(A3, Vp[2])), 1.0 / 3.0);
                if (n_v == 3) {
                    if (c_abs(V1) > 0) acc_VUF += c_abs(V2) / c_abs(V1);
                    if (have_Yn && c_abs(I1) > 0) {
                        cplx r = c_div(c_sub(I2, c_mul(Yn, V2)), I1);
                        acc_I2r += c_abs(r); I2r_ph = c_add(I2r_ph, r);
                    }
                }
                double sP = 0.0, sQ = 0.0, pag = 0.0;
                for (k = 0; k < 3; k++) {
                    cplx S = c_mul(Vp[k], c_conj(Ip[k]));
                    cplx E = c_sub(Vp[k], c_scale(Ip[k], Rs));
                    sP += S.re; sQ += S.im; pag += c_mul(E, c_conj(Ip[k])).re;
                }
                acc_P += 0.5 * sP; acc_Q += 0.5 * sQ;
                double te = 0.5 * pag * p / (2.0 * M_PI * ft);
                acc_Te += te; ws->te_fr[fi] = (float)te;
            }
        }
    }
    out[SF_DF0] = (float)(f0 - ft);
    double rms_i[3] = {0, 0, 0}, rms_v[3] = {0, 0, 0}, mean_rms_i = 0.0, mean_rms_v = 0.0;
    for (k = 0; k < n_i; k++) { rms_i[k] = sqrt(sumsq_i[k] / ((double)nfr * L)); out[SF_I_RMS_A + k] = (float)rms_i[k]; mean_rms_i += rms_i[k]; }
    mean_rms_i /= n_i;
    for (k = 0; k < n_v; k++) { rms_v[k] = sqrt(sumsq_v[k] / ((double)nfr * L)); out[SF_V_RMS_A + k] = (float)rms_v[k]; mean_rms_v += rms_v[k]; }
    if (n_v > 0) mean_rms_v /= n_v;
    if (n_i == 3) out[SF_I2_I1] = (float)(acc_I2I1 / nfr);
    out[SF_THD_I] = (float)(acc_THDI / nfr);
    out[SF_H5_I] = hmax >= 5 ? (float)(acc_H5 / nfr) : NAN;
    out[SF_H7_I] = hmax >= 7 ? (float)(acc_H7 / nfr) : NAN;
    double P = NAN, Te = NAN, VUF = NAN;
    if (n_v > 0) {
        out[SF_THD_V] = (float)(acc_THDV / nfr);
        if (n_i == 3) {
            double S = 0.0;
            P = acc_P / nfr;
            out[SF_P] = (float)P; out[SF_Q] = (float)(acc_Q / nfr);
            for (k = 0; k < 3; k++) S += (n_v == 3 ? rms_v[k] : rms_v[0]) * rms_i[k];
            out[SF_S] = (float)S;
            out[SF_PF] = S > 0 ? (float)(P / S) : NAN;
            Te = acc_Te / nfr;
            out[SF_TE] = (float)Te;
            {
                double m = 0.0, s2 = 0.0;
                for (fi = 0; fi < nfr; fi++) m += ws->te_fr[fi];
                m /= nfr;
                for (fi = 0; fi < nfr; fi++) { double d = ws->te_fr[fi] - m; s2 += d * d; }
                out[SF_TE_RIPPLE] = fabs(m) > 0 ? (float)(sqrt(s2 / nfr) / fabs(m)) : NAN;
            }
            if (n_v == 3) {
                VUF = acc_VUF / nfr;
                out[SF_VUF] = (float)VUF;
                if (have_Yn) { out[SF_I2_RES] = (float)(acc_I2r / nfr); out[SF_I2_RES_ANG] = (float)atan2(I2r_ph.im, I2r_ph.re); }
            }
        }
    }
    double lam = NAN;
    if (isfinite(P) && cfg->P_rated > 0) lam = P / (cfg->P_rated / cfg->eta);
    else if (cfg->I_rated > 0) lam = mean_rms_i / cfg->I_rated;
    out[SF_LAM] = (float)lam;
    out[SF_CONTACT_EVENTS] = (float)contact;
    out[SF_ENV_HF] = (use_hp && rms_i[0] > 0) ? (float)(sqrt(hp_sumsq / ((double)nfr * L)) / rms_i[0]) : NAN;

    /* ====================== kayma */
    double s_rated = cfg->rpm_rated > 0 ? 1.0 - cfg->rpm_rated * p / (60.0 * cfg->f_nom) : 0.03;
    if (s_rated < 1e-3) s_rated = 1e-3;
    double T_rated = cfg->P_rated > 0 ? cfg->P_rated / (2.0 * M_PI * cfg->f_nom / p * (1.0 - s_rated)) : 0.0;
    double lam_t = (T_rated > 0 && isfinite(Te)) ? Te / T_rated : (isfinite(lam) ? lam : 0.75);
    double slip_fb = s_rated * lam_t;
    if (slip_fb < 1e-3) slip_fb = 1e-3;
    if (slip_fb > 0.1) slip_fb = 0.1;
    double best_sc = -1.0, best_s = NAN;
    int ks;
    for (ks = 0; ks < 157; ks++) {
        double sk = 0.002 + ks * 0.0005, fr = f0 * (1.0 - sk) / p;
        int k1 = rnd((f0 - fr) / dfs), k2 = rnd((f0 + fr) / dfs);
        if (k1 < 1 || k2 >= nb) continue;
        double sc = (double)ws->Xa[k1] + ws->Xa[k2];
        if (sc > best_sc) { best_sc = sc; best_s = sk; }
    }
    double slip = slip_fb, src = 1.0;
    if (isfinite(best_s)) {
        double fr = f0 * (1.0 - best_s) / p;
        int w5 = rnd(5.0 / dfs), ok_sides = 1, sgn;
        for (sgn = -1; sgn <= 1; sgn += 2) {
            int kq = rnd((f0 + sgn * fr) / dfs), a_ = kq - w5 < 1 ? 1 : kq - w5, b_ = kq + w5 + 1, m = 0, q;
            if (b_ > nb) b_ = nb;
            for (q = a_; q < b_ && m < STAT_MED_MAX; q++) ws->med[m++] = ws->Xa[q];
            if (!(ws->Xa[kq] > 4.0 * median(ws->med, m))) ok_sides = 0;
        }
        if (ok_sides && best_s >= 0.3 * slip_fb && best_s <= 2.0 * slip_fb) { slip = best_s; src = 0.0; }
    }
    out[SF_SLIP] = (float)slip; out[SF_SLIP_SRC] = (float)src;
    double fr = f0 * (1.0 - slip) / p, d = 2.0 * slip * f0, fat;
    if (d * 0.7 < 3.0 * dfs) dq |= STAT_DQ_SHORT;
    double al = band_peak(ws->Xa, nb, dfs, f0 - 1.3 * d, f0 - 0.7 * d, f0, &fat);
    double au = band_peak(ws->Xa, nb, dfs, f0 + 0.7 * d, f0 + 1.3 * d, f0, NULL);
    out[SF_BRB_LSB_DB] = (float)db(al, A0); out[SF_BRB_USB_DB] = (float)db(au, A0); out[SF_BRB_F] = (float)fat;
    {
        double tol = 0.02 * fr > 2.0 * dfs ? 0.02 * fr : 2.0 * dfs;
        double e1 = band_peak(ws->Xa, nb, dfs, f0 - fr - tol, f0 - fr + tol, f0, NULL);
        double e2 = band_peak(ws->Xa, nb, dfs, f0 + fr - tol, f0 + fr + tol, f0, NULL);
        out[SF_ECC_DB] = (float)db(nanmax2(e1, e2), A0);
    }
    if (cfg->n_balls > 0 && cfg->ball_d > 0 && cfg->pitch_d > 0) {
        double rr = cfg->ball_d / cfg->pitch_d * cos(cfg->contact_deg * M_PI / 180.0);
        double fcs[2] = {cfg->n_balls / 2.0 * fr * (1.0 - rr), cfg->n_balls / 2.0 * fr * (1.0 + rr)};
        int idx[2] = {SF_BRG_O_DB, SF_BRG_I_DB}, j, sgn;
        for (j = 0; j < 2; j++) {
            double best = NAN; int any = 0;
            for (sgn = -1; sgn <= 1; sgn += 2) {
                double fc_ = fabs(f0 + sgn * fcs[j]);
                if (fc_ > 3.0 * dfs && fc_ < 0.5 * fs_s - 2.0 * dfs) {
                    best = nanmax2(best, band_peak(ws->Xa, nb, dfs, fc_ - 0.02 * fcs[j], fc_ + 0.02 * fcs[j], f0, NULL));
                    any = 1;
                }
            }
            out[idx[j]] = any ? (float)db(best, A0) : NAN;
        }
    }
    /* LF dalgalanma: yük vekilinin 0,5–40 Hz bant genliği / DC (Σ Hann = nfft/2) */
    {
        double dc = 0.0, s2 = 0.0;
        int k2 = (int)floor(40.0 / dfs), q;
        for (q = 0; q < nfft; q++) dc += pr_lin[q];
        rfft(ws, pr_lin, nfft);
        for (q = (int)ceil(0.5 / dfs); q <= k2 && q < nb; q++) { double a = rfft_mag(ws, nfft, q); s2 += a * a; }
        dc = fabs(0.5 * dc);
        out[SF_LF_RIPPLE] = dc > 0 ? (float)(sqrt(s2) / dc) : NAN;
    }

    /* ====================== veri kalitesi */
    if (n_v > 0 && cfg->V_rated > 0 && mean_rms_v < 0.1 * cfg->V_rated / sqrt(3.0)) dq |= STAT_DQ_FLAT;
    if (cfg->I_rated > 0) {
        double mx = 0.0;
        for (k = 0; k < n_i; k++) if (rms_i[k] > mx) mx = rms_i[k];
        if (mx < 0.005 * cfg->I_rated) dq |= STAT_DQ_FLAT;
    }
    for (k = 0; k < n_i; k++) {
        double mn = INFINITY, mxv = -INFINITY, mabs = 0.0;
        long cnt = 0;
        for (t = 0; t < n; t++) { double q = IX(k, t); if (q < mn) mn = q; if (q > mxv) mxv = q; if (fabs(q) > mabs) mabs = fabs(q); }
        if (rms_i[k] < 1e-9 || mxv - mn == 0.0) dq |= STAT_DQ_FLAT;
        if (mabs > 0) {
            for (t = 0; t < n; t++) if (fabs(IX(k, t)) >= 0.999 * mabs) cnt++;
            if ((double)cnt / n > 0.01) dq |= STAT_DQ_CLIP;
        }
    }
    if (n_i == 3) {
        double mn = rms_i[0], mx = rms_i[0];
        for (k = 1; k < 3; k++) { if (rms_i[k] < mn) mn = rms_i[k]; if (rms_i[k] > mx) mx = rms_i[k]; }
        if (mn > 0 && mx / mn > 2.0 && !(isfinite(VUF) && VUF > 0.02)) dq |= STAT_DQ_IMBAL;
    }
    if (isfinite(P) && P < 0) dq |= STAT_DQ_PNEG;
    if (!(f0 >= 0.5 * cfg->f_nom && f0 <= 1.5 * cfg->f_nom)) dq |= STAT_DQ_FRANGE;
    if (cfg->dol_supply && (fabs(f0 - cfg->f_nom) > 1.0 || fabs(out[SF_DF_SLOW]) > df_thr)) dq |= STAT_DQ_SUPPLY;
    out[SF_DQ_FLAGS] = (float)dq;
#undef IX
#undef VX
    return 0;
}
