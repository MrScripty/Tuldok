"""Transfer the average shift to previously fitted models without recalibration."""
import csv
from pathlib import Path
from statistics import mean
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from command_motion import directions, measurements, network, panel, predict
from simulate import setup


def multipliers(source):
    choices = {'direct': {}, 'jepa': {}}
    with source.open(newline='') as stream:
        for r in csv.DictReader(stream):
            if r['domain'] == 'sharp' and r['method'] == 'along':
                choice = choices[r['arm']]
                a = float(r['coefficient'])
                if choice.setdefault(r['seed'], a) != a:
                    raise ValueError('Each trained model must use one coefficient.')
    if len(choices['direct']) != 12 or choices['direct'].keys() != choices['jepa'].keys():
        raise ValueError('Expected the twelve matched calibration pairs.')
    return {name: mean(values.values()) for name, values in choices.items()}


def check_holdout():
    tests = {setup(i, .5)[0].astype('f4').tobytes() for i in range(78_000_000, 78_000_128)}
    if len(tests) != 128:
        raise ValueError('Repeated test field.')
    for base, count in ((0, 256), (4, 32), (5, 64), (6, 96), (7, 32), (8, 64),
                        (51, 96), (52, 32), (53, 64), (76, 64), (77, 128)):
        for i in range(count):
            for width in (1., .5):
                if setup(base*10**6+i, width)[0].astype('f4').tobytes() in tests:
                    raise ValueError('Test field repeated across panels.')


@torch.no_grad()
def run(source, out):
    coefficients = multipliers(source)
    check_holdout()
    x, u, y = panel(78_000_000, 128, .5)
    along, across = directions(u)
    out.mkdir(exist_ok=True)
    with (out/'transfer.csv').open('x', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('cohort arm seed family future method density derived learned'.split())
        for path in sorted(Path('original').glob('*.safetensors')):
            cohort, arm, seed = path.stem.split('-')
            state = load_file(path)
            field, _, learned = predict(network(state), state, x, u, 'raw')
            for method, direction in [('raw', 0*along), ('along', along), ('across', across), ('back', -along)]:
                errors = measurements(field.numpy(), learned.numpy(), y, coefficients[arm]*direction)
                for i, row in enumerate(np.sqrt(errors)):
                    writer.writerow([cohort, arm, seed, 78_000_000+i//2, i%2, method, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(*map(Path, sys.argv[1:]))
