"""Write the dataset config list and its directive files.

Each pragma set = (tag, directive lines, unroll factor, partition factor, pipelined, partition type).
params (6) = util, max routing layer, log2(unroll), log2(partition), pipelined, partition type
partition type: 0 none, 1 cyclic, 2 block, 3 complete (complete uses the array size as its factor).
Usage: python make_dataset.py --utils 0.65 0.75 0.85 --max-layer metal6 [--out dataset.txt]
"""
import argparse
import math
from pathlib import Path

HERE = Path(__file__).parent
PT = {'none': 0, 'cyclic': 1, 'block': 2, 'complete': 3}


def part(kernel, arrays, kind, factor=None):
    """arrays: list of (name, dim)."""
    out = []
    for name, dim in arrays:
        if kind == 'complete':
            out.append(f'set_directive_array_partition -type complete -dim {dim} {kernel} {name}')
        else:
            out.append(f'set_directive_array_partition -type {kind} -factor {factor} -dim {dim} {kernel} {name}')
    return out


def gemm():
    k, AB = 'gemm', [('A', 2), ('B', 1)]
    pipe_col = ['set_directive_pipeline -II 1 gemm/col']
    s = [('base', [], 1, 1, 0, 'none'),
         ('pipe', ['set_directive_pipeline -II 1 gemm/prod'], 1, 1, 1, 'none')]
    for f in (2, 4, 8):
        s.append((f'u{f}_cyc{f}', [f'set_directive_unroll -factor {f} gemm/prod'] + part(k, AB, 'cyclic', f), f, f, 0, 'cyclic'))
    s += [('u4_blk2', ['set_directive_unroll -factor 4 gemm/prod'] + part(k, AB, 'block', 2), 4, 2, 0, 'block'),
          ('u4_nopart', ['set_directive_unroll -factor 4 gemm/prod'], 4, 1, 0, 'none'),
          ('pcol_full', pipe_col + part(k, AB, 'complete'), 16, 16, 1, 'complete'),
          ('pcol_cyc4', pipe_col + part(k, AB, 'cyclic', 4), 16, 4, 1, 'cyclic'),
          ('pcol_nopart', pipe_col, 16, 1, 1, 'none'),
          ('pprod_cyc2', ['set_directive_pipeline -II 1 gemm/prod'] + part(k, AB, 'cyclic', 2), 1, 2, 1, 'cyclic'),
          ('u16_full', ['set_directive_unroll gemm/prod'] + part(k, AB, 'complete'), 16, 16, 0, 'complete')]
    return k, s


def hist():
    k, L = 'hist', [('local', 1)]
    pipe = ['set_directive_pipeline -II 1 hist/acc']
    s = [('base', [], 1, 1, 0, 'none'), ('pipe', pipe, 1, 1, 1, 'none')]
    for f in (2, 4, 8, 16):
        s.append((f'pipe_cyc{f}', pipe + part(k, L, 'cyclic', f), 1, f, 1, 'cyclic'))
    s += [('pipe_full', pipe + part(k, L, 'complete'), 1, 32, 1, 'complete'),
          ('full', part(k, L, 'complete'), 1, 32, 0, 'complete'),
          ('u2_full', ['set_directive_unroll -factor 2 hist/acc'] + part(k, L, 'complete'), 2, 32, 0, 'complete'),
          ('u4_full', ['set_directive_unroll -factor 4 hist/acc'] + part(k, L, 'complete'), 4, 32, 0, 'complete'),
          ('u4_cyc4', ['set_directive_unroll -factor 4 hist/acc'] + part(k, L, 'cyclic', 4), 4, 4, 0, 'cyclic'),
          ('u2_nopart', ['set_directive_unroll -factor 2 hist/acc'], 2, 1, 0, 'none')]
    return k, s


def fft():
    k, RI = 'fft', [('re', 1), ('im', 1)]
    s = [('base', [], 1, 1, 0, 'none'),
         ('pipe', ['set_directive_pipeline -II 1 fft/bfly'], 1, 1, 1, 'none')]
    for f in (2, 4, 8):
        s.append((f'u{f}_cyc{f}', [f'set_directive_unroll -factor {f} fft/bfly'] + part(k, RI, 'cyclic', f), f, f, 0, 'cyclic'))
    for f in (2, 4, 8):
        s.append((f'u{f}_full', [f'set_directive_unroll -factor {f} fft/bfly'] + part(k, RI, 'complete'), f, 64, 0, 'complete'))
    s += [('pipe_full', ['set_directive_pipeline -II 1 fft/bfly'] + part(k, RI, 'complete'), 1, 64, 1, 'complete'),
          ('pipe_cyc4', ['set_directive_pipeline -II 1 fft/bfly'] + part(k, RI, 'cyclic', 4), 1, 4, 1, 'cyclic'),
          ('u4_blk4', ['set_directive_unroll -factor 4 fft/bfly'] + part(k, RI, 'block', 4), 4, 4, 0, 'block'),
          ('u32_full', ['set_directive_unroll fft/bfly'] + part(k, RI, 'complete'), 32, 64, 0, 'complete')]
    return k, s


def stencil():
    k = 'stencil'
    pcol = ['set_directive_pipeline -II 1 stencil/col']
    filt = part(k, [('filt', 0)], 'complete')
    s = [('base', [], 1, 1, 0, 'none'),
         ('pipe_kc', ['set_directive_pipeline -II 1 stencil/kc'], 1, 1, 1, 'none'),
         ('pcol_nopart', pcol, 9, 1, 1, 'none'),
         ('pcol_cyc3', pcol + filt + part(k, [('buf', 2)], 'cyclic', 3), 9, 3, 1, 'cyclic'),
         ('pcol_full2', pcol + filt + part(k, [('buf', 2)], 'complete'), 9, 32, 1, 'complete'),
         ('pcol_full0', pcol + filt + part(k, [('buf', 0)], 'complete'), 9, 1024, 1, 'complete'),
         ('u3kc', ['set_directive_unroll stencil/kc'] + filt, 3, 1, 0, 'none'),
         ('u9_cyc3', ['set_directive_unroll stencil/kr', 'set_directive_unroll stencil/kc'] + filt
          + part(k, [('buf', 2)], 'cyclic', 3), 9, 3, 0, 'cyclic'),
         ('pcol_u2_full2', pcol + ['set_directive_unroll -factor 2 stencil/col'] + filt
          + part(k, [('buf', 2)], 'complete'), 18, 32, 1, 'complete'),
         ('pcol_u2_cyc4', pcol + ['set_directive_unroll -factor 2 stencil/col'] + filt
          + part(k, [('buf', 2)], 'cyclic', 4), 18, 4, 1, 'cyclic'),
         ('pcol_blk3', pcol + filt + part(k, [('buf', 2)], 'block', 3), 9, 3, 1, 'block'),
         ('pipe_kr', ['set_directive_pipeline -II 1 stencil/kr'], 3, 1, 1, 'none')]
    return k, s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--utils', nargs='+', type=float, default=[0.65, 0.75, 0.85])
    ap.add_argument('--max-layer', default='metal6')
    ap.add_argument('--out', default='dataset.txt')
    a = ap.parse_args()
    ddir = HERE / 'directives'
    lines = ['# name kernel directives util max_layer params(util,layer,log2_unroll,log2_part,pipelined,part_type)']
    layer = int(a.max_layer.replace('metal', ''))
    for make in (gemm, hist, fft, stencil):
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
