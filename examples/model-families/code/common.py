"""Shared mechanics for the trusted CPU examples."""
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import random
import re

import numpy as np
import torch


def family(name):
    if not re.fullmatch('[a-z][a-z0-9_]{0,31}(_eval)?', name):
        raise ValueError('Use a local module name.')
    path = Path(__file__).with_name(name + '.py')
    spec = spec_from_file_location('experiment_' + name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seed(value):
    if torch.version.cuda is not None:
        raise ValueError('Use the CPU-only PyTorch build for this study.')
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    random.seed(value)
    np.random.seed(value)
    torch.manual_seed(value)


def fingerprint(state):
    h = hashlib.sha256()
    for key, tensor in sorted(state.items()):
        a = tensor.detach().cpu().numpy()
        h.update(json.dumps([key, a.shape, a.dtype.str]).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def write(path, value):
    with path.open('x', encoding='utf-8') as f:
        print(json.dumps(value, allow_nan=False, indent=2), file=f)
