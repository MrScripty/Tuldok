"""Extend a freshly prepared CPU decoder with two matched low-rank adaptation paths."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def extend(root, quick):
    project, code = root / 'project', root / 'code'
    for name in ('adapter.py', 'adapt.py', 'score_adapter.py'):
        with (code / name).open('xb') as f:
            f.write((HERE / 'code' / name).read_bytes())

    def define(kind, name, title, command, inputs, outputs, *, settings=None, **fields):
        run = dict(command=['python', *command], environment='environments/python',
                   resources=dict(cpu_threads=1, wall_hours=0.1666, disk_gb=0.1),
                   env=dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'),
                   sources=['adapter.py', 'model.py', 'corpus.py'], inputs=inputs,
                   outputs={key: dict(path=p, role=r) for key, (p, r) in outputs.items()})
        if command[0] != 'adapter.py':
            run['sources'].append(command[0])
        if settings:
            run['settings'] = settings
            run['sources'].extend(['train.py', 'tuldok_log'])
        doc = dict(format='tuldok_definition_v1', kind=kind, title=title, run=run, **fields)
        with (project / (kind + 's') / (name + '.json')).open('x') as f:
            print(json.dumps(doc, indent=2), file=f)

    def source(ref, name):
        return {'from': ref, 'output': name}

    bases = dict(fp32=source('recipes/decoder', 'weights'), int4=source('recipes/pack', 'weights'))
    define('recipe', 'pack', 'Pack all decoder projections', ['adapter.py', '{inputs.base}', '{output}'],
           dict(base=bases['fp32']), dict(weights=('packed.safetensors', 'weights')))
    subjects = []
    for seed in ([29] if quick else [29, 43]):
        for mode, base in bases.items():
            name = f'{mode}-s{seed}'
            define('recipe', name, f'Rank-eight QKV adaptation · {mode} · seed {seed}',
                   ['adapt.py', '{inputs.data}', '{inputs.base}', '{settings}', '{output}'],
                   dict(data=source('datasets/python', 'train'), base=base),
                   dict(weights=('adapter.safetensors', 'weights'), report=('fit.json', 'report'),
                        trace=('trace.jsonl', 'log')),
                   settings=dict(mode=mode, rank=8, lr=0.002, steps=4 if quick else 48, batch=2, context=128, seed=seed))
            subjects.append(dict(name=name, recipe='recipes/' + name, argument='{recipe}/adapter.safetensors'))
    define('benchmark', 'adapters', 'Validation before and after adaptation',
           ['score_adapter.py', '{inputs.data}', '{inputs.fp32}', '{inputs.int4}', '{subject}',
            '{subject.name}', '{benchmark.name}', '{output}'],
           dict(data=source('datasets/python', 'validation'), **bases), dict(results=('results.json', 'results')),
           cases=dict(dataset='datasets/python', split='validation', count=32), subjects=subjects,
           metrics=[dict(id=key, title=title, units='nats', better='lower') for key, title in
                    [('nll', 'Adapted loss'), ('before', 'Frozen loss'), ('change', 'Adapted minus frozen loss')]])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--reference', action='store_true')
    args = parser.parse_args()
    subprocess.run([sys.executable, HERE.parent / 'byte-decoder' / 'prepare.py', args.root,
                    '--profile', 'reference' if args.reference else 'quick'], check=True)
    extend(args.root, not args.reference)
