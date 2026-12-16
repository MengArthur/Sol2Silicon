// 16x16 integer matrix multiply. Pragmas are applied from directive files, not here.
#define N 16
typedef short dt;
typedef int acc_t;

void gemm(dt A[N][N], dt B[N][N], acc_t C[N][N]) {
row:
    for (int i = 0; i < N; i++) {
    col:
        for (int j = 0; j < N; j++) {
            acc_t sum = 0;
        prod:
            for (int k = 0; k < N; k++)
                sum += A[i][k] * B[k][j];
            C[i][j] = sum;
        }
    }
}
