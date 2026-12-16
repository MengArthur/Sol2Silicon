// 32-tap FIR filter over 256 samples with a shift register. Unrolling the MAC loop and partitioning
// the delay line and coefficients turns it into a wide adder tree fed by many registers.
#define N 256
#define T 32

void fir(const int x[N], const short c[T], int y[N]) {
    int shift[T];
init:
    for (int i = 0; i < T; i++)
        shift[i] = 0;
samp:
    for (int n = 0; n < N; n++) {
    shift_loop:
        for (int i = T - 1; i > 0; i--)
            shift[i] = shift[i - 1];
        shift[0] = x[n];
        int acc = 0;
    mac:
        for (int i = 0; i < T; i++)
            acc += shift[i] * c[i];
        y[n] = acc;
    }
}
