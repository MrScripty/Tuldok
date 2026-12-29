"""Exchange frozen JEPA components within each seed and check the original forecasts first."""
import csv
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from jepa import JEPA, readout
from simulate import check, simulate
from tuldok_log.probes import paired_error

ARMS = ('scaled', 'paired')
DOMAINS = ('ordinary', 'sharp')
METRICS = ('shared', 'response', 'total', 'density')


def panels(quick):
    seen = set()

    def panel(start, count, domain):
        ids = range(start, start+count)
        frames, commands = simulate(ids, 0.5 if domain == 'sharp' else 1.)
        hashes = {}
        check(ids, frames, commands, hashes)
        if seen.intersection(hashes.values()):
            raise ValueError('Duplicate initial field across panels.')
        seen.update(hashes.values())
        x = torch.from_numpy(frames[:, :, 8].reshape(-1, 24, 24))
        u = torch.from_numpy(commands[:, :, 8:16].reshape(-1, 8, 24, 24, 2))
        y = torch.from_numpy(frames[:, :, 16].reshape(-1, 24, 24)).double()
        return ids, x, u, y

    panel(61_000_000, 96, 'ordinary')
    calibration = panel(62_000_000, 32, 'ordinary')

    def domains(start, count=64):
        selected = {d: panel(start, count, d) for d in DOMAINS}
        torch.testing.assert_close(selected['ordinary'][2], selected['sharp'][2], rtol=0, atol=0)
        return selected

    domains(63_000_000)
    previous = domains(67_000_000)
    domains(68_000_000)
    pilot = domains(70_000_000, 4)
    return calibration, previous, pilot if quick else domains(69_000_000)


def load(path):
    state = load_file(path)
    head = state.pop('density'), state.pop('density_bias')
    model = JEPA(16).eval()
    model.load_state_dict(state, strict=True)
    return model, head


def forecast(features, head):
    weight, bias = head
    return (features.movedim(1, -1).double() @ weight + bias).unflatten(0, (-1, 2))


def check_native(models, heads, original, expected):
    for arm in ARMS:
        for domain, (_, x, u, _) in original.items():
            fields = forecast(models[arm](x, u, True), heads[arm])
            digest = hashlib.sha256(fields.numpy().astype('<f8').tobytes()).hexdigest()
            if digest != expected[arm][domain]:
                raise ValueError(f'Cannot reproduce the original {arm} {domain} fields.')


def score(predicted, target):
    parts = paired_error(predicted, target)
    norms = torch.linalg.vector_norm
    density = (norms(predicted-target, dim=(-2, -1)) / norms(target, dim=(-2, -1))).mean().item()
    if not np.isclose(parts['shared']+parts['response'], parts['total'], atol=1e-12, rtol=0):
        raise ValueError('Forecast components do not sum to the total.')
    return dict(shared=parts['shared'], response=parts['response'], total=parts['total'], density=density)


@torch.no_grad()
def measure(folder, seed, expected, data):
    calibration, previous, tests = data
    models, heads = {}, {}
    for arm in ARMS:
        models[arm], heads[arm] = load(folder/f'{seed}-{arm}.safetensors')
    check_native(models, heads, previous, expected)
    _, x, u, y = calibration
    for encoder, predictor in product(ARMS, repeat=2):
        model = JEPA(16).eval()
        model.context = models[encoder].context
        model.predictor = models[predictor].predictor
        heads['refit'] = readout(model(x, u, True), y)
        if encoder == predictor:
            for before, after in zip(heads[encoder], heads['refit'], strict=True):
                torch.testing.assert_close(before, after, rtol=1e-9, atol=1e-9)
        for domain, (ids, frames, commands, truth) in tests.items():
            features = model(frames, commands, True)
            for name, head in heads.items():
                predictions = forecast(features, head)
                selection = dict(seed=seed, domain=domain, encoder=encoder, predictor=predictor, readout=name)
                for family, p, target in zip(ids, predictions, truth.reshape_as(predictions), strict=True):
                    yield dict(**selection, family=family, **score(p, target))


def run(folder, destination, quick):
    data = panels(quick)
    expected = json.loads((folder/'original.json').read_bytes())
    fields = ['seed', 'domain', 'encoder', 'predictor', 'readout', 'family', *METRICS]
    destination.mkdir(exist_ok=True)
    with (destination/'cases.csv').open('x', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        for seed, hashes in expected.items():
            writer.writerows(measure(folder, seed, hashes, data))


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path('weights'), Path(sys.argv[2]), sys.argv[1] == 'quick')
