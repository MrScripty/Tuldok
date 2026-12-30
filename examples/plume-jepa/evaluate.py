"""Evaluate both possible futures from one shared frame without updating any weights."""
from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from forecast_trace import observation
from jepa import HORIZON, JEPA
from simulate import FORK


def scores(predicted, future, initial):
    def relative(x, y):
        return np.linalg.norm(x - y, axis=(-2, -1)) / np.linalg.norm(y, axis=(-2, -1))

    return dict(endpoint=relative(predicted, future).mean(1),
                swapped=relative(predicted[:, ::-1], future).mean(1),
                response=relative(predicted[:, 1] - predicted[:, 0], future[:, 1] - future[:, 0]),
                persistence=relative(initial, future).mean(1))


@torch.no_grad()
def evaluate(data, split, model_file, subject, benchmark, out):
    state = load_file(model_file)
    weights, bias, conditioned = (state.pop(k) for k in ('readout', 'bias', 'conditioned'))
    model = JEPA(len(weights))
    model.load_state_dict(state)
    model.eval()
    with np.load(data) as archive:
        ids = archive['ids']
        frames = archive['frames']
        initial = frames[:, :, FORK]
        future = frames[:, :, FORK + HORIZON].astype('f8')
        actions = archive['actions'][:, :, FORK:FORK + HORIZON]
    features = model(torch.from_numpy(initial).flatten(0, 1), torch.from_numpy(actions).flatten(0, 1),
                     conditioned.item())
    predicted = (features.movedim(1, -1).double() @ weights + bias).numpy().reshape(future.shape)
    measures = scores(predicted, future, initial)
    rows = [dict(case=f'{split}-scene-{scene}', metric=metric, value=float(value))
            for metric, vector in measures.items() for scene, value in zip(ids, vector, strict=True)]
    result = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject,
                  produced=date.today().isoformat(), commit='', values=rows)
    (out / 'results.json').write_text(json.dumps(result, allow_nan=False))
    trace = [observation(f'{split}-scene-{scene}', FORK + HORIZON, future[i], predicted[i], measures, i)
             for i, scene in enumerate(ids)]
    (out / 'predictions.json').write_text(json.dumps(trace, allow_nan=False))
    np.savez(out / 'fields.npz', ids=ids, initial=initial, predicted=predicted, future=future)


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    destination = Path(sys.argv[6])
    destination.mkdir(exist_ok=True)
    evaluate(*sys.argv[1:6], destination)
