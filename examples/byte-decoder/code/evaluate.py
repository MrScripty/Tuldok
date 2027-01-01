"""Score held-out next-byte windows in FP32 and emit a reproducible raw-byte completion."""
import argparse
from datetime import date
import json
from pathlib import Path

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
def evaluate(data, weights, subject, benchmark, out, *, trace=False):
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    model = load_model(weights)
    with np.load(data, allow_pickle=False) as panel:
        ids = panel['ids'].tolist()
        rows = torch.from_numpy(panel['data'].astype(np.int64))
    losses, points = [], []
    for batch in rows.split(4):
        logits = model(batch[:, :-1])
        nll = F.cross_entropy(logits.flatten(0, 1), batch[:, 1:].flatten(), reduction='none')
        per_byte = nll.reshape(len(batch), -1).double()
        means = per_byte.mean(-1).tolist()
        if trace:
            guesses = logits.argmax(dim=-1).tolist()
            for i, case in enumerate(ids[len(losses):len(losses)+len(batch)]):
                prefix = 0.0
                targets = batch[i, 1:].tolist()
                for step, (target, prediction, loss) in enumerate(
                        zip(targets, guesses[i], per_byte[i].tolist(), strict=True), 1):
                    prefix += loss
                    points.append(dict(case=case, step=step, target=target, prediction=prediction,
                                       byte_nll=loss, nll=prefix/step))
                # The inspector requires exact agreement with the original reduction.
                points[-1]['nll'] = means[i]
        losses.extend(means)
    values = [dict(case=key, metric='nll', value=value) for key, value in zip(ids, losses, strict=True)]
    doc = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
               produced=date.today().isoformat(), values=values)
    out.mkdir(exist_ok=True)
    (out / 'results.json').write_text(json.dumps(doc, allow_nan=False))
    if trace:
        raw = json.dumps(points, allow_nan=False, separators=(',', ':')).encode()
        if rows.shape[1] - 1 > 512 or len(raw) > 4 * 1024**2:
            raise ValueError('Prediction trace exceeds the case inspector limits.')
        (out / 'predictions.json').write_bytes(raw)
    prompt = 'def count(items):\n    '
    sample = generate(model, prompt.encode(), 32, 23)
    (out / 'sample.json').write_text(json.dumps(dict(prompt=prompt, seed=23, hex=sample.hex(),
                                                    text=sample.decode('utf-8', errors='replace'))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trace', action='store_true', help='Record next-byte predictions for case inspection.')
    parser.add_argument('data')
    parser.add_argument('weights')
    parser.add_argument('subject')
    parser.add_argument('benchmark')
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    evaluate(**vars(args))
