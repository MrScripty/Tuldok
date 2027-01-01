"""Reproduce the spatial-band or six-subset inputs of a retained JEPA study."""
import argparse
import json
from pathlib import Path

import numpy as np

from case_overlap import PANELS
from prepare_subsets import differences
from tuldok_project import v1


def paired(select, output):
    def cohort(name):
        def load(ref, subject, filename):
            return json.loads((select(name, ref, subject)/filename).read_bytes())
        return differences(name, load)

    with output.open('xb') as stream:
        np.savez(stream, six=cohort('six'), twelve=cohort('twelve'),
                 six_seeds=PANELS['six'][1], twelve_seeds=PANELS['twelve'][1], first_twelve=PANELS['twelve'][0])


def spatial(cohort):
    from prepare_bands import fields

    def prepare(select, output):
        with output.open('xb') as stream:
            np.savez_compressed(stream, **fields(cohort, select))
    return prepare


def replay(library, project, revision, name, products, *, check=False):
    if name == 'bands':
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        outputs = {'inputs/'+key+'.npz': spatial(key) for key in ('six','twelve')}
    elif name == 'subsets':
        outputs = {'inputs/paired.npz': paired}
    else:
        raise ValueError('Select bands or subsets.')
    return v1.replay_preparation(library, project, revision, 'steps/'+name, products, outputs, check=check)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('library', type=Path)
    p.add_argument('project', type=Path)
    p.add_argument('revision')
    p.add_argument('step', choices=['bands','subsets'])
    for cohort in ('six','twelve'):
        p.add_argument('--'+cohort, nargs=2, required=True, metavar=('EXPORT','SHA256'))
    p.add_argument('--check', action='store_true', help='run preparation without changing the Map')
    args = p.parse_args()
    report = replay(args.library, args.project, args.revision, args.step,
                    dict(six=args.six, twelve=args.twelve), check=args.check)
    print(json.dumps(report))
