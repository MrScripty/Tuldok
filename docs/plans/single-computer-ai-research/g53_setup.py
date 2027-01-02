"""Convert a fresh quick decoder checkout into the four G53 timing recipes."""
import json
from pathlib import Path
import shutil
import sys


def prepare(root):
    plan = Path(__file__).resolve().parent
    code = root / 'code'
    recipe = root / 'project/recipes/decoder.json'
    template = json.loads(recipe.read_bytes())
    run = template['run']
    settings = run['settings']
    assert settings['device'] == 'cpu' and settings['precision'] == 'bf16' and settings['threads'] == 1
    settings.update(steps=46, save_every=24)
    train = code / 'train.py'
    source = train.read_text()

    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f'Expected exactly one occurrence of {old!r}')
        source = source.replace(old, new)

    replace('import argparse', '''import argparse
from g53_load import Load
from tuldok_log.probes import host_timing''')
    replace('out, *, bare=False', 'out, *, rotation, bare=False')
    replace('with log or nullcontext(),', 'with Load(rotation) as load, log or nullcontext(),')
    replace('            with meter.step()', '            load.prepare(fit.step)\n            with meter.step()')
    replace('                row = fit.update(measurement)', '''                with host_timing() as clocks:
                    load.apply()
                    row = fit.update(measurement)''')
    replace('log.log(fit.step, loss=', 'log.log(fit.step, condition=load.mode, **clocks, loss=')
    replace('    args = parser.parse_args()', """    parser.add_argument('--rotation', type=int, choices=range(4), required=True)
    args = parser.parse_args()""")
    replace('args.output, bare=args.bare', 'args.output, rotation=args.rotation, bare=args.bare')
    compile(source, str(train), 'exec')
    train.write_text(source)
    shutil.copyfile(plan / 'g53_load.py', code / 'g53_load.py')
    shutil.copyfile(plan.parents[2] / 'tuldok_log/probes.py', code / 'tuldok_log/probes.py')
    run['sources'].append('g53_load.py')
    run['command'].extend(['--rotation', '0'])
    for rotation in range(4):
        template['title'] = f'Decoder timing rotation {rotation}'
        run['command'][-1] = str(rotation)
        filename = recipe if not rotation else recipe.with_name(f'decoder-{rotation}.json')
        filename.write_text(json.dumps(template, indent=2) + '\n')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
