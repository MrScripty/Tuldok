"""Train a small CPU network at a fixed matrix-product budget."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn
from torch.utils.flop_counter import FlopCounterMode

from tuldok_log import TrainingCost, WorkMeter

BATCH = 32


def train(data, settings, out):
    torch.set_num_threads(1)
    torch.manual_seed(settings['seed'])
    sampling = torch.Generator().manual_seed(1000 + settings['seed'])
    width = settings['width']
    activation = settings['activation']
    with np.load(data) as sample:
        x, y = torch.from_numpy(sample['x']), torch.from_numpy(sample['y'])
    model = nn.Sequential(nn.Linear(8, width), {'relu': nn.ReLU, 'tanh': nn.Tanh}[activation](), nn.Linear(width, 1))
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)

    def update():
        idx = torch.randint(len(x), (BATCH,), generator=sampling)
        optimizer.zero_grad(set_to_none=True)
        loss = (model(x[idx]).flatten() - y[idx]).square().mean()
        loss.backward()
        optimizer.step()

    # First linear has no input gradient. Second linear has both gradients.
    variant = {(16, 'tanh'): 'base', (32, 'tanh'): 'wide', (16, 'relu'): 'relu'}[width, activation]
    cost = TrainingCost('linear-v1', variant, (4 * 8 + 6) * width * BATCH, 2)
    with FlopCounterMode(display=False) as counter:
        update()
    ops = counter.get_flop_counts()['Global']
    measured = sum(ops[op] for op in (torch.ops.aten.mm, torch.ops.aten.addmm))
    if measured != cost.flops_per_step:
        raise ValueError(f'Observed {measured} dense FLOPs. Check the cost formula.')
    update()
    meter = WorkMeter('curves', 'examples', batch_size=BATCH, precision='fp32', training=cost)
    for _ in range(settings['steps']):
        with meter.step() as step:
            step.compute(BATCH)
            update()
    np.savez(out / 'model.npz', activation=activation, counted=measured,
             **{key: tensor.numpy() for key, tensor in model.state_dict().items()})
    meter.publish()


if __name__ == '__main__':
    train(sys.argv[1], json.loads(Path(sys.argv[2]).read_bytes()), Path(sys.argv[3]))
