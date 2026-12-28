"""Evaluate the EMA on disjoint character panels with fixed, paired noise."""
from datetime import date
import json
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image
from safetensors import safe_open
import torch
from torch.nn import functional as F

from flow import Flow, PIXELS, bridge, integrate

COUNT = 64
SEEDS = {'validation': 419, 'test': 821}


def load(path, kind='ema'):
    with safe_open(path, framework='pt', device='cpu') as file:
        meta = file.metadata()
        cfg = json.loads(meta['config'])
        if meta['kind'] != kind or int(meta['step']) != cfg['steps'] + 2:
            raise ValueError('Check the selected weights and training step.')
        if not 1 <= cfg['width'] <= 2048 or not 1 <= cfg['depth'] <= 16:
            raise ValueError('Unsupported model size.')
        with torch.device('meta'):
            model = Flow(cfg['width'], cfg['depth'], cfg['gated'])
        model.load_state_dict({k: file.get_tensor(k) for k in file.keys()}, assign=True)
        # Frequencies are a non-persistent buffer. Recreate them outside the meta device.
        model.bands = torch.arange(1, 17) * torch.pi
        return model.eval()


def pixels(x):
    return ((x + 1) / 2).clamp(0, 1)


def pool(x):
    return F.avg_pool2d(x.reshape(-1, 1, 28, 28), 2).flatten(1)


def distance(a, b):
    """V-statistic energy distance in the common 14x14 pixel representation."""
    def mean(x, y):
        return torch.cdist(x.double(), y.double(), compute_mode='donot_use_mm_for_euclid_dist').mean() / 14
    spread = mean(a, a)
    return (2 * mean(a, b) - spread - mean(b, b)).item(), spread.item()


def panel(path, n):
    with np.load(path, allow_pickle=False) as data:
        indices = np.concatenate([np.flatnonzero(data['labels'] == k)[:n] for k in range(10)])
        labels = torch.from_numpy(data['labels'][indices]).long()
        if not torch.equal(labels, torch.arange(10).repeat_interleave(n)):
            raise ValueError('Need a full balanced evaluation panel.')
        return torch.from_numpy(data['images'][indices]).float().flatten(1) / 255, labels, data['ids'][indices]


def grid(array):
    """First axis is row, second is column. Map the model's [-1,1] range to grayscale."""
    rows, cols = array.shape[:2]
    tile = pixels(array).reshape(rows, cols, 28, 28).permute(0, 2, 1, 3).reshape(rows * 28, cols * 28)
    return Image.fromarray((tile * 255).round().byte().numpy()).resize((cols * 112, rows * 112), Image.Resampling.NEAREST)


@torch.inference_mode()
def evaluate(data, bank, split, weights, subject, benchmark, out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    model = load(weights)
    real, labels, ids = panel(data, COUNT)
    bank_x, bank_y, _ = panel(bank, 200)
    rng = torch.Generator().manual_seed(SEEDS[split])
    # Reuse each latent across all ten labels. Pair corresponding draws across arms and fit seeds too.
    noise = torch.randn(COUNT, PIXELS, generator=rng).repeat(10, 1)
    start = time.perf_counter()
    paths = integrate(model, noise, labels)
    seconds = time.perf_counter() - start
    samples = paths[-1]
    t = torch.rand(len(real), generator=rng)
    xt, target = bridge(torch.randn(real.shape, generator=rng), real * 2 - 1, t)
    error = (model(xt, t, labels) - target).square().mean(dim=1)
    generated, reference, prior = pool(pixels(samples)), pool(real), pool(pixels(noise))
    neighbors = torch.cdist(torch.cat([generated, reference, prior]), pool(bank_x)).argmin(dim=1)
    predicted, actual, random = bank_y[neighbors].chunk(3)
    values = []
    for k in range(10):
        mask = labels == k
        energy, diversity = distance(generated[mask], reference[mask])
        metrics = dict(energy=energy, spread=diversity, mse=error[mask].double().mean().item(),
                       agreement=(predicted[mask] == k).double().mean().item(),
                       reference=(actual[mask] == k).double().mean().item(),
                       noise_agreement=(random[mask] == k).double().mean().item(),
                       noise_energy=distance(prior[mask], reference[mask])[0])
        values.extend(dict(case=f'{split}-{k}', metric=key, value=value) for key, value in metrics.items())
    out.mkdir(exist_ok=True)
    payload = dict(format='tuldok_results_v1', benchmark=benchmark, subject=subject, commit='',
                   produced=date.today().isoformat(), values=values)
    (out / 'results.json').write_text(json.dumps(payload, allow_nan=False))
    info = dict(seed=SEEDS[split], steps=32, samples=len(labels), seconds=seconds, samples_per_second=len(labels)/seconds)
    (out / 'sampling.json').write_text(json.dumps(info, allow_nan=False))
    np.savez(out / 'observations.npz', labels=labels.numpy(), generated=samples.numpy(), ids=ids, times=t.numpy(),
             error=error.numpy(), predicted=predicted.numpy(), reference=actual.numpy(), path=paths[:, ::COUNT].numpy())
    grid(samples.reshape(10, COUNT, PIXELS)[:, :8]).save(out / 'samples.png')
    grid(paths[:, ::COUNT]).save(out / 'trajectory.png')


if __name__ == '__main__':
    evaluate(*sys.argv[1:7], Path(sys.argv[7]))
