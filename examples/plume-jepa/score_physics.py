"""Append physical diagnostics from the exact fields already produced by the evaluator."""
import json
from pathlib import Path
import sys

import numpy as np
import torch

from constrained_readout import DOMAINS, score


def append(data, out):
    path = out/'results.json'
    results = json.loads(path.read_bytes())
    with np.load(data) as test, np.load(out/'fields.npz') as fields:
        np.testing.assert_array_equal(test['ids'], fields['ids'])
        for domain in DOMAINS:
            truth = test[domain][:, :, 1]
            prediction = fields[domain].reshape(truth.shape)
            actual = truth.sum((2, 3), dtype='f8')
            if not (actual > 0).all():
                raise ValueError('Mass error needs a positive reference sum.')
            metrics = dict(mass_error=np.abs(prediction.sum((2, 3))/actual-1),
                           negative_fraction=(prediction < 0).mean((2, 3)))
            for key, values in metrics.items():
                for scene, pair in zip(test['ids'], values, strict=True):
                    for future, value in zip(('continue', 'turn'), pair, strict=True):
                        results['values'].append(dict(case=f'scene-{scene}', metric=domain+'_'+key,
                                                      value=value.item(), group=dict(future=future)))
    path.write_text(json.dumps(results, allow_nan=False))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    folder = Path(sys.argv[5])
    score(*sys.argv[1:5], folder)
    append(sys.argv[1], folder)
