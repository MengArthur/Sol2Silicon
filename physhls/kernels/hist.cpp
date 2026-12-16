// 32-bin histogram over 256 8-bit inputs. The bin index depends on the data,
// so a fully partitioned `local` array needs a 32-way mux/decoder per update.
#define N 256
#define BINS 32

void hist(unsigned char in[N], int h[BINS]) {
    int local[BINS];
init:
    for (int b = 0; b < BINS; b++)
        local[b] = 0;
acc:
    for (int i = 0; i < N; i++)
        local[in[i] & (BINS - 1)]++;
out:
    for (int b = 0; b < BINS; b++)
        h[b] = local[b];
}
