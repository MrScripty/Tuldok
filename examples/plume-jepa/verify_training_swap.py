"""Check training interventions and optional clean replays against the two full W60 exports."""
import argparse
from pathlib import Path

from safetensors.torch import load_file
import torch

from prepare_training_effects import same_arrays
from spatial_access import COHORTS
from training_effects import ARMS
from verify import products, read, require


def verify(cohort, six, twelve, changed, replay=None):
    old, other = (six, twelve) if cohort == 'six' else (twelve, six)
    source, swap = products(old), products(changed)
    repeat = products(replay) if replay else None
    require(source.keys() == swap.keys() and len(source) == 1+8*len(COHORTS[cohort]), 'Changed subjects.')
    if replay:
        require(source.keys() == repeat.keys(), 'Changed replay subjects.')
    dataset = ('datasets/plumes', '')
    for split in ('train.npz', 'validation.npz', 'test.npz'):
        prior = products(other) if split == 'train.npz' else source
        same_arrays(prior[dataset]/split, swap[dataset]/split)
        if replay:
            same_arrays(swap[dataset]/split, repeat[dataset]/split)
    for seed in COHORTS[cohort]:
        paired = set()
        for arm in ARMS:
            name = f'{arm}-s{seed}'
            fit, evaluation = ('recipes/'+name, ''), ('benchmarks/test', name)
            reports = [read(runs[fit]/'fit.json') for runs in (source, swap)]
            row = reports[1]
            require(row['config']['seed'] == seed and row['config']['objective'] == arm
                    and row['steps'] == (698 if arm == 'direct' else 687), 'Wrong training configuration.')
            paired.add((row['initial_sha256'], row['prefix_sha256']))
            if replay:
                require(row == read(repeat[fit]/'fit.json'), 'Different fit report.')
                left, right = [load_file(r[fit]/'probe.safetensors') for r in (swap, repeat)]
                require(left.keys() == right.keys() and all(torch.equal(left[k], right[k]) for k in left),
                        'Different fitted tensor.')
                same_arrays(swap[evaluation]/'fields.npz', repeat[evaluation]/'fields.npz')
                require(read(swap[evaluation]/'results.json')['values'] == read(repeat[evaluation]/'results.json')['values'],
                        'Different per-case scores.')
            for report in reports:
                report.pop('last_loss')
            require(reports[0] == reports[1], 'Training settings, initialization or index stream changed.')
        require(len(paired) == 1 and all(next(iter(paired))), 'Unpaired common updates.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', choices=COHORTS)
    for key in ('six', 'twelve', 'changed'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--replay', type=Path)
    verify(**vars(parser.parse_args()))
