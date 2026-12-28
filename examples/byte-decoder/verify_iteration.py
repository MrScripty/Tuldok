"""Check the bytes, trajectory and validation panel of one decoder iteration trial."""
import hashlib
import json
import os
from pathlib import Path
import sys

import torch

from verify import training, verify_panel


def verify(data, fit, evaluation, *, updates=4096, context=512):
    if os.environ.get('CUDA_VISIBLE_DEVICES') != '':
        raise ValueError('Verify the validation panel with CUDA hidden.')
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    with (data / 'train.bin').open('rb') as stream:
        packed = hashlib.file_digest(stream, 'sha256').hexdigest()
    paths = {'fit': fit, 'evaluation': evaluation}
    report = dict(fits={'baseline': {'run': 'fit'}}, runs={'baseline': 'evaluation'})
    scores = verify_panel(paths, data, report, 'validation', context)['baseline']
    return dict(training(fit, [(fit, updates)]), packed=packed, validation=scores)


if __name__ == '__main__':
    print(json.dumps(verify(*map(Path, sys.argv[1:])), allow_nan=False))
