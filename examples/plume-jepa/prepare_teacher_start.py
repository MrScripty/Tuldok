"""Cross the starting EMA teacher with intact students on one shared window sequence."""
import argparse
from pathlib import Path

from prepare_seed_grid import PILOT, intervention
from prepare_teacher import COHORTS


def prepare(root, quick=False, bundle=None):
    seeds = PILOT if quick else COHORTS['six']
    variants = ((f'{arm}-s{s}-t{t}', dict(seed=s, objective=arm, teacher_seed=t))
                for s in seeds for t in seeds for arm in ('jepa', 'center'))
    intervention(root, quick, bundle, branch='teacher-start', variants=variants,
                 title='JEPA teacher start pilot' if quick else 'JEPA seed 97 · starting teacher and student',
                 controls=lambda seed: dict(teacher_seed=seed, objective='jepa'), label='{objective} t{teacher_seed}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--bundle', type=Path, help='Trusted W63 seed-grid bundle with the same profile')
    prepare(**vars(parser.parse_args()))
