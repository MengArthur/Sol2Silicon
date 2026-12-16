// 3x3 convolution over a 32x32 image. The image is first copied into a local buffer so that
// partition pragmas apply to on-chip storage instead of multiplying the top-level ports.
#define R 32
#define C 32
typedef short dt;
typedef int acc_t;

void stencil(dt in[R][C], dt filt[3][3], acc_t out[R][C]) {
    dt buf[R][C];
load_r:
    for (int r = 0; r < R; r++) {
    load_c:
        for (int c = 0; c < C; c++)
            buf[r][c] = in[r][c];
    }
row:
    for (int r = 1; r < R - 1; r++) {
    col:
        for (int c = 1; c < C - 1; c++) {
            acc_t s = 0;
        kr:
            for (int i = 0; i < 3; i++) {
            kc:
                for (int j = 0; j < 3; j++)
                    s += filt[i][j] * buf[r + i - 1][c + j - 1];
            }
            out[r][c] = s;
        }
    }
}
