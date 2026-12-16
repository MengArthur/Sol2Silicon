// 64-point radix-2 fixed-point FFT (Q14 twiddles). Butterflies reach across the whole array,
// so unrolling + partitioning creates long, crossing wires.
#define N 64
#define LOGN 6
typedef short dt;
typedef int acc_t;

static const short W_RE[N / 2] = {16384, 16305, 16069, 15679, 15137, 14449, 13623, 12665, 11585, 10394, 9102, 7723, 6270, 4756, 3196, 1606, 0, -1606, -3196, -4756, -6270, -7723, -9102, -10394, -11585, -12665, -13623, -14449, -15137, -15679, -16069, -16305};
static const short W_IM[N / 2] = {0, -1606, -3196, -4756, -6270, -7723, -9102, -10394, -11585, -12665, -13623, -14449, -15137, -15679, -16069, -16305, -16384, -16305, -16069, -15679, -15137, -14449, -13623, -12665, -11585, -10394, -9102, -7723, -6270, -4756, -3196, -1606};
static const unsigned char REV[N] = {0, 32, 16, 48, 8, 40, 24, 56, 4, 36, 20, 52, 12, 44, 28, 60, 2, 34, 18, 50, 10, 42, 26, 58, 6, 38, 22, 54, 14, 46, 30, 62, 1, 33, 17, 49, 9, 41, 25, 57, 5, 37, 21, 53, 13, 45, 29, 61, 3, 35, 19, 51, 11, 43, 27, 59, 7, 39, 23, 55, 15, 47, 31, 63};

void fft(dt in_re[N], dt in_im[N], dt out_re[N], dt out_im[N]) {
    dt re[N], im[N];
bitrev:
    for (int i = 0; i < N; i++) {
        re[REV[i]] = in_re[i];
        im[REV[i]] = in_im[i];
    }
stage:
    for (int s = 1; s <= LOGN; s++) {
        int half = 1 << (s - 1);
    bfly:
        for (int k = 0; k < N / 2; k++) {
            int j = k & (half - 1);
            int i0 = ((k >> (s - 1)) << s) + j;
            int i1 = i0 + half;
            int tw = j << (LOGN - s);
            acc_t tr = ((acc_t)W_RE[tw] * re[i1] - (acc_t)W_IM[tw] * im[i1]) >> 14;
            acc_t ti = ((acc_t)W_RE[tw] * im[i1] + (acc_t)W_IM[tw] * re[i1]) >> 14;
            dt r0 = re[i0], m0 = im[i0];
            re[i1] = r0 - tr; im[i1] = m0 - ti;
            re[i0] = r0 + tr; im[i0] = m0 + ti;
        }
    }
out:
    for (int i = 0; i < N; i++) {
        out_re[i] = re[i];
        out_im[i] = im[i];
    }
}
