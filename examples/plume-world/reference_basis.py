"""Prepare an alternate rsync basis for one missing validation run in a trusted, stable plume export."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from tuldok_project import v1


def prepare(study, destination, pin):
    root = study.resolve(strict=True)
    target = destination.parent.resolve(strict=True)/destination.name
    if target.is_relative_to(root) or target.name in ('', '..'):
        raise ValueError('Choose a new directory outside the export.')
    report = v1.diagnose_saved_products(root, expect=pin)
    rows = {r['run_id']: r for r in report['products']}
    missing = [k for k, r in rows.items() if r['reference'] == 'benchmarks/validation' and r['tree'] == 'missing']
    if len(missing) != 1 or report['unexpected_entries']:
        raise ValueError('Expected one missing validation run and no unexpected entries.')
    run, = missing
    raw = (root/'products.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('Inventory changed after diagnosis.')
    edges = json.loads(raw).get('inputs', {}).get(run) or {}
    source = edges.get('data')
    if not source or source['reference'] != 'datasets/plumes' or source['output'] != 'validation':
        raise ValueError('Expected a recorded plume validation input.')
    dataset = rows.get(source['run_id'])
    if not dataset or dataset['tree'] != 'verified' or dataset['inputs'] != 'verified':
        raise ValueError('Restore the original plume dataset and its inputs first.')
    with np.load(root/source['run_id']/'validation.npz', allow_pickle=False) as archive:
        frames = archive['frames']
    if frames.shape != (12, 2, 49, 24, 24) or frames.dtype != np.dtype('<f4'):
        raise ValueError('Expected 12 paired trajectories from the plume-world example.')

    # Match the evaluator layout. This is a copy hint, never an evaluation or an inventory.
    target.mkdir(mode=0o700)
    (target/run).mkdir(mode=0o700)
    for i, scene in enumerate(frames):
        for branch, sequence in enumerate(scene):
            field = np.ascontiguousarray(sequence[1:].transpose(1, 2, 0))
            with (target/run/f'reference-{2*i+branch}.npy').open('xb') as output:
                np.save(output, field, allow_pickle=False)
    return run


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--expect-inventory', required=True)
    args = parser.parse_args()
    try:
        run = prepare(args.study, args.destination, args.expect_inventory)
    except (v1.Error, OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f'Prepared 24 reference fields for {run}. Verify the full transfer before use.')
