// 8x8 two-dimensional DCT (the core of JPEG compression), 16-bit fixed point.
// out = C * in * C^T, C = DCT-II basis scaled by 2^12.
static const short COEF[8][8] = {
  { 1448,  1448,  1448,  1448,  1448,  1448,  1448,  1448},
  { 2009,  1703,  1138,   400,  -400, -1138, -1703, -2009},
  { 1892,   784,  -784, -1892, -1892,  -784,   784,  1892},
  { 1703,  -400, -2009, -1138,  1138,  2009,   400, -1703},
  { 1448, -1448, -1448,  1448,  1448, -1448, -1448,  1448},
  { 1138, -2009,   400,  1703, -1703,  -400,  2009, -1138},
  {  784, -1892,  1892,  -784,  -784,  1892, -1892,   784},
  {  400, -1138,  1703, -2009,  2009, -1703,  1138,  -400},
};

void dct8(short in[8][8], short out[8][8]) {
  int tmp[8][8];
  rows:
  for (int i = 0; i < 8; i++) {
    rcols:
    for (int j = 0; j < 8; j++) {
      int acc = 0;
      rmac:
      for (int k = 0; k < 8; k++) acc += COEF[j][k] * in[i][k];
      tmp[i][j] = acc >> 12;
    }
  }
  cols:
  for (int j = 0; j < 8; j++) {
    crows:
    for (int i = 0; i < 8; i++) {
      int acc = 0;
      cmac:
      for (int k = 0; k < 8; k++) acc += COEF[i][k] * tmp[k][j];
      out[i][j] = (short)(acc >> 12);
    }
  }
}
