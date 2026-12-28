"""Recompute a single additive fit and validation panel using the study's CPU verifier."""
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import torch

from verify import check_partitions, load, panel, read, require, score, pool, training


def verify(source, data, fit, evaluation):
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'Verify with the GPU hidden.')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    check_partitions(source, data)
    identity, schedule = training(fit)
    bank, _ = panel(data / 'bank.npz', 200)
    real, ids = panel(data / 'validation.npz', 64)
    rows = read(evaluation / 'results.json')['values']
    with np.load(evaluation / 'observations.npz') as observed:
        result = score(load(fit / 'ema.safetensors'), observed, real, ids, pool(bank / 255), 'validation', rows)
    require(result['learning_check'], 'Failed comparison against noise.')
    scores = json.dumps(result['by_class'], sort_keys=True, separators=(',', ':')).encode()
    validation = {name: hashlib.sha256((evaluation / name).read_bytes()).hexdigest()
                  for name in ('samples.png', 'trajectory.png')}
    validation.update(class_scores_sha256=hashlib.sha256(scores).hexdigest(),
                      observations_sha256=result['observations_sha256'])
    return dict(identity, schedule_sha256=schedule, validation=validation)


if __name__ == '__main__':
    print(json.dumps(verify(*map(Path, sys.argv[1:])), allow_nan=False))
