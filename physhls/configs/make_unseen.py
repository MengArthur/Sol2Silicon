"""Pragma sets of the two kernels RouteVision never saw in training (final project: generalisation test).

  fir      32-tap FIR filter (shift register + MAC tree)
  edgecls  8-bit CNN classifier accelerator (conv3x3 + ReLU + maxpool, twice, then a fully connected layer);
           the same accelerator as the module-course solar-panel inspection system
Same parameter encoding as make_dataset.py. Writes directives/ds_<kernel>_<tag>.tcl and unseen.txt.
    python make_unseen.py --utils 0.65 0.75 0.85
"""
import argparse
import math
from pathlib import Path

from make_dataset import PT, part

HERE = Path(__file__).parent


def fir():
    k, SC = 'fir', [('shift', 1), ('c', 1)]
    pm, ps = ['set_directive_pipeline -II 1 fir/mac'], ['set_directive_pipeline -II 1 fir/samp']
    s = [('base', [], 1, 1, 0, 'none'),
         ('pipe_mac', pm, 1, 1, 1, 'none'),
         ('pipe_mac_cyc2', pm + part(k, SC, 'cyclic', 2), 1, 2, 1, 'cyclic')]
    for f in (2, 4, 8):
        s.append((f'u{f}_cyc{f}', [f'set_directive_unroll -factor {f} fir/mac'] + part(k, SC, 'cyclic', f), f, f, 0, 'cyclic'))
    s += [('u4_blk4', ['set_directive_unroll -factor 4 fir/mac'] + part(k, SC, 'block', 4), 4, 4, 0, 'block'),
          ('u4_nopart', ['set_directive_unroll -factor 4 fir/mac'], 4, 1, 0, 'none'),
          ('psamp_nopart', ps, 32, 1, 1, 'none'),
          ('psamp_cyc8', ps + part(k, SC, 'cyclic', 8), 32, 8, 1, 'cyclic'),
          ('psamp_full', ps + part(k, SC, 'complete'), 32, 32, 1, 'complete'),
          ('u32_full', ['set_directive_unroll fir/mac', 'set_directive_unroll fir/shift_loop'] + part(k, SC, 'complete'),
           32, 32, 0, 'complete')]
    return k, s


def edgecls():
    k = 'edgecls'
    F1 = [('f1', 1)]
    pk = ['set_directive_pipeline -II 1 edgecls/conv1_k', 'set_directive_pipeline -II 1 edgecls/conv2_k',
          'set_directive_pipeline -II 1 edgecls/fc_col']
    pp = ['set_directive_pipeline -II 1 edgecls/pool1', 'set_directive_pipeline -II 1 edgecls/pool2',
          'set_directive_pipeline -II 1 edgecls/fc_row']
    s = [('base', [], 1, 1, 0, 'none'),
         ('pipe_k', pk, 1, 1, 1, 'none'),
         ('u3_k', ['set_directive_unroll -factor 3 edgecls/conv1_k', 'set_directive_unroll -factor 3 edgecls/conv2_k'],
          3, 1, 0, 'none'),
         ('u9_k', ['set_directive_unroll edgecls/conv1_k', 'set_directive_unroll edgecls/conv2_k'], 9, 1, 0, 'none'),
         ('u9_k_ic2', ['set_directive_unroll edgecls/conv1_k', 'set_directive_unroll edgecls/conv2_k',
                       'set_directive_unroll -factor 2 edgecls/conv2_ic'] + part(k, F1, 'cyclic', 2), 18, 2, 0, 'cyclic'),
         ('pipe_ic', ['set_directive_pipeline -II 1 edgecls/conv2_ic', 'set_directive_pipeline -II 1 edgecls/conv1_k'],
          9, 1, 1, 'none'),
         ('pipe_pool', pp, 36, 1, 1, 'none'),
         ('pipe_pool_cyc2', pp + part(k, F1, 'cyclic', 2), 36, 2, 1, 'cyclic'),
         ('pipe_pool_full', pp + part(k, F1, 'complete'), 36, 4, 1, 'complete'),
         ('u2_fc', ['set_directive_unroll -factor 2 edgecls/fc_col'], 2, 1, 0, 'none'),
         ('pipe_k_ic_full', pk + ['set_directive_unroll edgecls/conv2_ic'] + part(k, F1, 'complete'), 4, 4, 1, 'complete'),
         ('pipe_pool_f2full', pp + part(k, F1, 'complete') + part(k, [('f2', 1)], 'complete'), 36, 8, 1, 'complete')]
    return k, s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--utils', nargs='+', type=float, default=[0.65, 0.75, 0.85])
    ap.add_argument('--max-layer', default='metal6')
    ap.add_argument('--out', default='unseen.txt')
    a = ap.parse_args()
    ddir = HERE / 'directives'
    lines = ['# name kernel directives util max_layer params(util,layer,log2_unroll,log2_part,pipelined,part_type)']
    layer = int(a.max_layer.replace('metal', ''))
    for make in (fir, edgecls):
        kernel, sets = make()
        for tag, directives, unroll, pfac, piped, ptype in sets:
            fname = f'ds_{kernel}_{tag}.tcl'
            (ddir / fname).write_text('\n'.join(directives) + '\n', newline='\n')
            for u in a.utils:
                name = f'{kernel}_{tag}_u{round(u * 100)}'
                params = f'{u},{layer},{math.log2(unroll):g},{math.log2(pfac):g},{piped},{PT[ptype]}'
                lines.append(f'{name} {kernel} {fname} {u} {a.max_layer} {params}')
    (HERE / a.out).write_text('\n'.join(lines) + '\n', newline='\n')
    print(f'{len(lines) - 1} runs -> {a.out}')


if __name__ == '__main__':
    main()
