"""Train once and evaluate frozen observations separately on paired futures."""
from datetime import date
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file, save_file
import torch

from command_access import SOURCES, TARGETS, WIDTHS, errors
from fit_readouts import fit
from jepa import JEPA


def stages(last):
    return {8: (0, 2, 4, 8), 687: (0, 8, 32, 64, 128, 256, 512, 687)}[last]


def train(data, calibration, settings, out):
    cfg = json.loads(settings.read_bytes())
    steps = stages(cfg['updates'][cfg['objective']])
    snapshots = {}

    def capture(step, model):
        if step in steps:
            for key, value in model.state_dict().items():
                snapshots[f'{step}.{key}'] = value.detach().clone()

    fit(data, calibration, settings, out, observe=capture)
    save_file(snapshots, out/'timeline.safetensors')


@torch.no_grad()
def evaluate(test, validation, weights, subject, benchmark, out):
    out.mkdir(exist_ok=True)
    states = load_file(weights)
    with np.load(validation) as panel:
        calibration = dict(panel)
    with np.load(test) as panel:
        held = dict(panel)
    ids = held['ids']
    if np.intersect1d(ids, calibration['ids']).size:
        raise ValueError('Calibration families overlap test families.')
    model = JEPA(16).eval()
    steps = stages(max(int(key.split('.')[0]) for key in states))
    if set(states) != {f'{step}.{k}' for k in model.state_dict() for step in steps}:
        raise ValueError('Incomplete or unexpected timeline states.')
    values, sequence = [], []
    for step in steps:
        model.load_state_dict({k: states[f'{step}.{k}'] for k in model.state_dict()})
        measured = errors(model, calibration, held)
        sequence.append(measured)
        for t, source in product(range(len(TARGETS)), (2, 3)):
            metric = TARGETS[t]+'_'+SOURCES[source]
            for scene, pair in zip(ids, measured[1, t, source], strict=True):
                for future, value in zip(('continue', 'turn'), pair, strict=True):
                    values.append(dict(case=f'scene-{scene}', metric=metric, value=float(value),
                                       group=dict(future=future, update=step)))
    np.savez(out/'errors.npz', ids=ids, steps=steps, widths=WIDTHS, sources=SOURCES, targets=TARGETS, errors=sequence)
    report = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                  commit='', produced=date.today().isoformat(), values=values)
    (out/'results.json').write_text(json.dumps(report, allow_nan=False))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if sys.argv[1] == 'train':
        train(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == 'score':
        evaluate(*sys.argv[2:7], Path(sys.argv[7]))
    else:
        raise SystemExit('Choose train or score.')
