"""Cross-check archived decoder schedules and both new quick reports against the training iterator."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import torch

from train import Packed
import verify


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replay(packed, seed, context, batch, steps):
    iterator = Packed(packed, dict(seed=seed, context=context, batch=batch))
    optimizer = torch.optim.AdamW([torch.zeros(1)], lr=0.0004)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, steps, eta_min=0.0004 / 10)
    samples = sha256()
    schedule = []
    rows = []
    for i in range(steps):
        x, y, offsets = iterator.fetch(i, 'cpu')
        samples.update(np.stack((x.numpy(), y.numpy()), axis=-1).astype('<u2').tobytes())
        rows.append(dict(step=i+1, offsets=offsets))
        schedule.append((offsets, optimizer.param_groups[0]['lr']))
        optimizer.step()
        scheduler.step()
    result = verify.sample_evidence(rows, packed.read_bytes(), seed, batch, context)
    require(result['sampled_pairs_sha256'] == samples.hexdigest(), 'Input or label changed')
    return dict(sampling=result, schedule=verify.digest(schedule))


def long_study(packed):
    study = verify.read(Path(__file__).with_name('l3-results.json'))
    protocol = study['protocol']
    require(sha256(packed.read_bytes()).hexdigest() == study['identical']['packed_sha256'], 'L3 bytes')
    results = {}
    for seed in protocol['seeds']:
        result = replay(packed, seed, protocol['context'], protocol['batch'], protocol['steps'])
        for arm in protocol['arms']:
            fit = study['identical']['fits'][f'span-{arm}-s{seed}']
            require(fit['schedule'] == result['schedule'] and fit['updates'] == protocol['steps'], 'L3 schedule')
        results[seed] = result
    return results


def quick_study(root):
    report = verify.read(root / 'new.json')
    runs, = (root / 'backup/payload/products').glob('*/runs')
    data = runs / report['runs'][0] / 'output'
    packed = data / 'train.bin'
    require(sha256(packed.read_bytes()).hexdigest() == report['packed_sha256'], 'Training bytes')
    require(packed.stat().st_size == 4 * report['packed_pairs'], 'Length')
    for split in ('validation', 'test'):
        expected = report['panel_sha256'][split]
        require(sha256((data / f'{split}.npz').read_bytes()).hexdigest() == expected, split)
    for seed in (17, 29):
        result = replay(packed, seed, 128, 2, 16)
        for arm in ('full', 'local'):
            name = f'span-{arm}-s{seed}'
            require(report['sampling'][name] == result['sampling'], name)
            require(report['training'][name]['schedule'] == result['schedule'], name)
    return report, packed


if __name__ == '__main__':
    primary, packed = quick_study(Path(sys.argv[1]))
    clone, _ = quick_study(Path(sys.argv[2]))
    verify.check_replay(primary, clone)
    original = verify.read(Path(sys.argv[1]) / 'old.json')
    require(all(primary[k] == v for k, v in original.items()), 'Legacy fields')
    print(json.dumps(dict(quick={k: primary[k] for k in ('packed_sha256', 'packed_pairs', 'panel_sha256', 'sampling')},
                          long_study=long_study(packed)), indent=2))
