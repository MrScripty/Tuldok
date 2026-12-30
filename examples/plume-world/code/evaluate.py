"""Evaluate open-loop forecasts and one-step predictions on separate paths. Keep all spatial fields."""
from datetime import date
import json
from pathlib import Path
import sys
import time

import numpy as np
from safetensors import safe_open
import torch

from forecast_trace import observation
from transport import Transport


def load(path):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with safe_open(path, framework='pt', device='cpu') as file:
        meta = file.metadata()
        cfg = json.loads(meta['config'])
        if not (1 <= cfg['width'] <= 512 and type(cfg['scatter']) is bool and int(meta['step']) == cfg['steps'] + 2):
            raise ValueError('Check the selected rule, model width and training step.')
        with torch.device('meta'):
            model = Transport(cfg['width'], cfg['scatter'])
        model.load_state_dict({k: file.get_tensor(k) for k in file.keys()}, assign=True)
        return model.eval()


def relative(predicted, reference):
    def norm(a):
        return np.sqrt(np.sum(np.square(a), axis=(-1, -2)))
    scale = norm(reference)
    if (scale == 0).any():
        raise ValueError('Relative error is undefined for zero reference norm.')
    return norm(predicted - reference) / scale


def measure(frames, forecasts, teacher):
    frames, forecasts, teacher = (x.astype('f8') for x in (frames, forecasts, teacher))
    real = frames[:, :, 1:]
    mass = frames[:, :, :1].sum(axis=(-1, -2))
    free = relative(forecasts, real)
    forced = relative(teacher, real)
    drift = abs(forecasts.sum(axis=(-1, -2)) / mass - 1)
    response = relative(forecasts[:, 1, -1] - forecasts[:, 0, -1], real[:, 1, -1] - real[:, 0, -1])
    scores = dict(endpoint=free[:, :, -1].mean(1), average=free.mean((1, 2)), teacher=forced.mean((1, 2)),
                  mass=drift.max((1, 2)), response=response,
                  persistence=relative(frames[:, :, 0], real[:, :, -1]).mean(1))
    curves = dict(rollout=free, one_step=forced, mass=drift, minimum=forecasts.min(axis=(-1, -2)))
    return scores, curves


def predictions(names, frames, forecasts, scores, curves):
    """Report each prefix using the same reductions as the final scores."""
    free = curves['rollout']
    initial = frames[:, :, 0].astype('f8')
    rows = []
    for step in range(1, frames.shape[2]):
        target = frames[:, :, step].astype('f8')
        predicted = forecasts[:, :, step-1].astype('f8')
        if step == frames.shape[2] - 1:
            measures = scores
        else:
            change = target[:, 1] - target[:, 0]
            effect = predicted[:, 1] - predicted[:, 0]
            defined = change.any(axis=(-1, -2))
            response = np.full(len(names), None)
            response[defined] = relative(effect[defined], change[defined])
            measures = dict(endpoint=free[:, :, step-1].mean(1), average=free[:, :, :step].mean((1, 2)),
                            teacher=curves['one_step'][:, :, :step].mean((1, 2)),
                            mass=curves['mass'][:, :, :step].max((1, 2)), response=response,
                            persistence=relative(initial, target).mean(1))
        rows.extend(observation(name, step, target[i], predicted[i], measures, i)
                    for i, name in enumerate(names))
    return rows


def fields(out, names, split, forecasts, real):
    cases, members = [], []
    for i, name in enumerate(names):
        for branch in range(2):
            ordinal = 2*i + branch
            identifier = name + ('-turn' if branch else '-continue')
            members.append(dict(ordinal=ordinal, frozen_reference=dict(member_id=identifier, split=split)))
            case = dict(member_ordinal=ordinal)
            for role, data in [('reference', real), ('predicted', forecasts)]:
                path = out / f'{role}-{ordinal}.npy'
                # The default cut in the workspace is the last axis.
                np.save(path, np.ascontiguousarray(data[i, branch].transpose(1, 2, 0)))
                case[role] = dict(name=path.name, bytes=path.stat().st_size)
            cases.append(case)
    (out / 'field-index.json').write_text(json.dumps([dict(cases=cases)]))
    (out / 'probe.json').write_text(json.dumps(dict(format='probe_v1', members=members)))


@torch.inference_mode()
def evaluate(data, split, weights, subject, benchmark, out):
    model = load(weights)
    with np.load(data) as sequences:
        frames, actions, ids = sequences['frames'], sequences['actions'], sequences['ids']
    x = torch.from_numpy(frames).flatten(0, 1)
    controls = torch.from_numpy(actions).flatten(0, 1)
    start = time.perf_counter()
    forecasts = model.rollout(x[:, 0], controls)
    seconds = time.perf_counter() - start
    teacher = torch.stack([model(x[:, k], action) for k, action in enumerate(controls.unbind(1))], dim=1)
    shape = frames[:, :, 1:].shape
    forecasts, teacher = (a.numpy().reshape(shape) for a in (forecasts, teacher))
    scores, curves = measure(frames, forecasts, teacher)
    names = [f'{split}-scene-{i}' for i in ids]
    values = [dict(case=case, metric=key, value=float(array[i]))
              for i, case in enumerate(names) for key, array in scores.items()]
    payload = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
                   produced=date.today().isoformat(), values=values)
    out.mkdir(exist_ok=True)
    (out / 'results.json').write_text(json.dumps(payload, allow_nan=False))
    trace = predictions(names, frames, forecasts, scores, curves)
    (out / 'predictions.json').write_text(json.dumps(trace, allow_nan=False))
    np.savez(out / 'curves.npz', ids=ids, forced=teacher, **curves)
    fields(out, names, split, forecasts, frames[:, :, 1:])
    timing = dict(seconds=seconds, frames=len(x)*controls.size(1))
    (out / 'timing.json').write_text(json.dumps(timing, allow_nan=False))
    print({k: float(v.mean()) for k, v in scores.items()})


if __name__ == '__main__':
    evaluate(*sys.argv[1:6], Path(sys.argv[6]))
