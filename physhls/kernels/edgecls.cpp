// Edge module classifier: 3x3 conv + ReLU + 2x2 max-pool (twice), then a fully connected layer.
// 8-bit weights and activations, shifts only. Pragmas are applied from directive files, not here.
#include "edgecls_weights.h"

void edgecls(const unsigned char img[IN_H * IN_W], int scores[N_OUT]) {
    unsigned char f1[C1][P1_H][P1_W];
    unsigned char f2[C2][P2_H][P2_W];

conv1_oc:
    for (int oc = 0; oc < C1; oc++) {
    conv1_row:
        for (int i = 0; i < P1_H; i++) {
        conv1_col:
            for (int j = 0; j < P1_W; j++) {
                int best = 0;
            pool1:
                for (int p = 0; p < 4; p++) {
                    int y = 2 * i + (p >> 1), x = 2 * j + (p & 1);
                    int acc = B1[oc];
                conv1_k:
                    for (int k = 0; k < 9; k++)
                        acc += W1[oc][k] * ((int)img[(y + k / 3) * IN_W + x + k % 3] - 128);
                    acc >>= S1;
                    if (acc < 0) acc = 0;
                    if (acc > 255) acc = 255;
                    if (acc > best) best = acc;
                }
                f1[oc][i][j] = (unsigned char)best;
            }
        }
    }

conv2_oc:
    for (int oc = 0; oc < C2; oc++) {
    conv2_row:
        for (int i = 0; i < P2_H; i++) {
        conv2_col:
            for (int j = 0; j < P2_W; j++) {
                int best = 0;
            pool2:
                for (int p = 0; p < 4; p++) {
                    int y = 2 * i + (p >> 1), x = 2 * j + (p & 1);
                    int acc = B2[oc];
                conv2_ic:
                    for (int ic = 0; ic < C1; ic++) {
                    conv2_k:
                        for (int k = 0; k < 9; k++)
                            acc += W2[oc][ic][k] * (int)f1[ic][y + k / 3][x + k % 3];
                    }
                    acc >>= S2;
                    if (acc < 0) acc = 0;
                    if (acc > 255) acc = 255;
                    if (acc > best) best = acc;
                }
                f2[oc][i][j] = (unsigned char)best;
            }
        }
    }

fc_out:
    for (int o = 0; o < N_OUT; o++) {
        int acc = BF[o];
    fc_c:
        for (int c = 0; c < C2; c++) {
        fc_row:
            for (int i = 0; i < P2_H; i++) {
            fc_col:
                for (int j = 0; j < P2_W; j++)
                    acc += WF[o][(c * P2_H + i) * P2_W + j] * (int)f2[c][i][j];
            }
        }
        scores[o] = acc;
    }
}
