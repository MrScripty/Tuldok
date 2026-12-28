"""One absolute error per example with globally distinct case IDs."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn.functional import linear

data, split, weights, subject, benchmark, out = sys.argv[1:]
torch.set_num_threads(1)
with np.load(data) as sample, np.load(weights) as params:
    x, y = torch.from_numpy(sample['x']), torch.from_numpy(sample['y'])
    hidden = linear(x, torch.from_numpy(params['0.weight']), torch.from_numpy(params['0.bias']))
    act = {'tanh': torch.tanh, 'relu': torch.relu}[str(params['activation'])]
    z = linear(act(hidden), torch.from_numpy(params['2.weight']), torch.from_numpy(params['2.bias']))
errors = (y - z.flatten()).abs().tolist()
doc = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='', produced=date.today().isoformat(),
           values=[dict(case=f'{split}-{i}', metric='mae', value=value) for i, value in enumerate(errors)])
Path(out, 'results.json').write_text(json.dumps(doc, allow_nan=False), encoding='utf-8')
