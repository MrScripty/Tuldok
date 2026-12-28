"""Score held-out next-byte windows in FP32 and emit a reproducible raw-byte completion."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors import safe_open
import torch
from torch.nn import functional as F

from model import Decoder, generate


def load_model(path):
    with safe_open(path, framework='pt', device='cpu') as saved:
        cfg = json.loads(saved.metadata()['settings'])
        with torch.device('meta'):
            model = Decoder(cfg)
        model.load_state_dict({key: saved.get_tensor(key) for key in saved.keys()}, assign=True)
    return model.eval()


@torch.inference_mode()
def evaluate(data, weights, subject, benchmark, out):
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    model = load_model(weights)
    with np.load(data, allow_pickle=False) as panel:
        ids = panel['ids'].tolist()
        rows = torch.from_numpy(panel['data'].astype(np.int64))
    losses = []
    for batch in rows.split(4):
        logits = model(batch[:, :-1])
        nll = F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), reduction='none')
        losses.extend(nll.reshape(len(batch), -1).double().mean(-1).tolist())
    values = [dict(case=key, metric='nll', value=value) for key, value in zip(ids, losses, strict=True)]
    doc = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
               produced=date.today().isoformat(), values=values)
    out.mkdir(exist_ok=True)
    (out / 'results.json').write_text(json.dumps(doc, allow_nan=False))
    prompt = 'def count(items):\n    '
    sample = generate(model, prompt.encode(), 32, 23)
    (out / 'sample.json').write_text(json.dumps(dict(prompt=prompt, seed=23, hex=sample.hex(),
                                                    text=sample.decode('utf-8', errors='replace'))))


if __name__ == '__main__':
    evaluate(*sys.argv[1:5], Path(sys.argv[5]))
