"""Select a paired panel and apply the declared update schedule."""
import json
from pathlib import Path
import sys

import torch

from fit_readouts import fit
from jepa import WARMUP


def train(folder, calibration, settings, out):
    cfg = json.loads(settings.read_bytes())
    geometry, amount = cfg['geometry'], cfg['amount']
    if geometry not in ('wide', 'narrow') or amount not in ('wide', 'narrow'):
        raise ValueError('Choose wide or narrow for each factor.')
    cfg['steps'] = cfg['updates'][cfg['objective']] - WARMUP
    out.mkdir(exist_ok=True)
    actual = out/'actual.json'
    actual.write_text(json.dumps(cfg))
    fit(folder/f'{geometry}-{amount}.npz', calibration, actual, out)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train(*map(Path, sys.argv[1:]))
