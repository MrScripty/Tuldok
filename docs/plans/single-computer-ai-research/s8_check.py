"""Independent forward propagation check for the two retained plume pilots."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import torch

from compare import endpoint_trace, fields, load, mass_trace, scene_data, write_viewer


def advance(inputs, coefficients, scatter):
    # One column per injected term, all propagated in parallel.
    y, x = np.indices((24, 24))
    result = np.zeros_like(inputs)
    for i, (dy, dx) in enumerate([(0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)]):
        yy, xx = (y + dy) % 24, (x + dx) % 24
        weight = coefficients[:, :, :, i]
        if scatter:
            weight = weight[:, yy, xx]
        result += weight[..., None] * inputs[:, yy, xx]
    return result


@torch.inference_mode()
def forward(model, real, saved, actions):
    truth, predictions, commands = (torch.from_numpy(x).flatten(0, 1) for x in (real, saved, actions))
    terms = np.empty((len(truth), 24, 24, 0))
    weights = []

    def capture(net, inputs, output):
        weights.append(output.softmax(-1).numpy().astype('f8'))

    with model.net.register_forward_hook(capture):
        for t in range(48):
            model(truth[:, t], commands[:, t])
            model(predictions[:, t], commands[:, t])
            forced, free = weights
            weights.clear()
            y, p = truth[:, t].numpy().astype('f8'), predictions[:, t].numpy().astype('f8')
            truth_move = advance(y[..., None], forced, model.scatter)
            replay = advance(np.stack([y, p], -1), free, model.scatter)
            terms = np.concatenate([advance(terms, free, model.scatter),
                                    truth_move - truth[:, t+1].numpy()[..., None],
                                    replay[..., :1] - truth_move,
                                    predictions[:, t+1].numpy()[..., None] - replay[..., 1:]], -1)
            error = predictions[:, t+1].numpy().astype('f8') - truth[:, t+1].numpy()
            np.testing.assert_allclose(terms.sum(-1), error, atol=1e-10, rtol=0)
    norm = lambda x: np.linalg.norm(x, axis=(1, 2))  # noqa: E731
    scale = norm(error) * norm(truth[:, -1].numpy().astype('f8'))
    return ((terms * error[..., None]).sum((1, 2)) / scale[:, None]).reshape(-1, 2, 48, 3)


def check(source, out, seed):
    original = json.JSONDecoder().raw_decode(
        (source / f'pilot-{seed}.html').read_text().split('const data = ', 1)[1])[0]
    outputs = source / 'outputs'
    dataset, = outputs.glob('*/test.npz')
    with np.load(dataset) as data:
        real, actions, ids = data['frames'], data['actions'], data['ids']
    rows, forecasts, traces, balances = {}, [], [], []
    for rule in ('gather', 'scatter'):
        run = original['runs'][rule]
        model = load(outputs / run['fit'] / 'model.safetensors')
        path = outputs / run['evaluation']
        np.testing.assert_equal(fields(path, 'reference', len(ids)), real[:, :, 1:])
        forecast = np.concatenate([real[:, :, :1], fields(path, 'predicted', len(ids))], 2)
        forecasts.append(forecast)
        start = perf_counter()
        trace = endpoint_trace(model, real, forecast, actions)
        elapsed = perf_counter() - start
        traces.append(trace)
        balances.append(mass_trace(model, forecast, actions))
        saved = np.array([[[r[k] for k in ('local', 'routing', 'residual')] for r in pair] for pair in trace])
        oracle = forward(model, real, forecast, actions).swapaxes(-1, -2)
        np.testing.assert_allclose(saved, oracle, atol=1e-9, rtol=0)
        net = saved.sum(2)
        case = np.flatnonzero(ids == 33).item()
        peak = int(np.argmax(np.abs(net[case, 1])))
        rows[rule] = dict(run=run, seconds=elapsed, maximum_difference=float(abs(saved-oracle).max()),
                          mean_terms=saved.sum(-1).mean((0, 1)).tolist(), negative=int((net < 0).sum()),
                          residual=float(abs(saved[:, :, 2]).sum(-1).max()),
                          turn33=dict(terms=saved[case, 1].sum(-1).tolist(), peak=peak+1,
                                      peak_amount=float(net[case, 1, peak]), ninth=float(net[case, 1, 8])))
    sizes = {}
    for name in ('basic', 'error', 'both'):
        scenes = [scene_data(int(i), real[k], [a[k] for a in forecasts], actions[k],
                             [b[k] for b in balances] if name == 'both' else None,
                             [t[k] for t in traces] if name != 'basic' else None)
                  for k, i in enumerate(ids)]
        if name == 'basic':
            np.testing.assert_equal(scenes, original['scenes'])
        target = out / f'{name}-{seed}.html'
        write_viewer(target, dict(original, scenes=scenes))
        sizes[name] = target.stat().st_size
    return dict(rows=rows, sizes=sizes)


if __name__ == '__main__':
    torch.set_num_threads(1)
    source, out = map(Path, sys.argv[1:])
    print(json.dumps({seed: check(source, out, seed) for seed in (17, 29)}, allow_nan=False, indent=2))
