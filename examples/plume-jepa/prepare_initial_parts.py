"""Swap initial encoder and predictor weights independently at one fixed window stream."""
import argparse
from pathlib import Path

from prepare_seed_grid import intervention
from prepare_teacher import COHORTS


def design(quick):
    seeds = (307, 311) if quick else COHORTS['six']
    focal = 307 if quick else 97
    pairs = [(e, p) for e in seeds for p in seeds if e == p or focal in (e, p)]
    return focal, pairs


def prepare(root, quick=False, bundle=None):
    focal, pairs = design(quick)
    variants = ((f'{arm}-e{e}-p{p}', dict(seed=focal, objective=arm, encoder_seed=e, predictor_seed=p))
                for e, p in pairs for arm in ('jepa', 'center'))
    intervention(root, quick, bundle, branch='initial-parts', variants=variants,
                 title='JEPA encoder and predictor pilot' if quick else 'JEPA seed 97 · encoder and predictor',
                 controls=dict(encoder_seed=focal, predictor_seed=focal, objective='jepa'),
                 label='{objective:.1} e{encoder_seed} p{predictor_seed}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--quick', action='store_true')
    parser.add_argument('--bundle', type=Path, help='Trusted archived W63 Git bundle for this profile')
    prepare(**vars(parser.parse_args()))
