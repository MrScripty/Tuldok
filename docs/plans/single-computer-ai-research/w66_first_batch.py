"""Explore where the first loss gap appears in the W66 six-seed panel.

Run with examples/plume-jepa and the repository root on PYTHONPATH.
"""
import argparse
import csv
import json
from itertools import product
from pathlib import Path
from statistics import mean
import sys

import numpy as np
import torch
from torch.nn import functional as F

from verify import JEPA, products, require
from jepa import normalize
from verify_teacher import SEEDS


def first_batch(dataset):
    with np.load(dataset/'train.npz') as data:
        frames = torch.from_numpy(data['frames']).flatten(0, 1)
        actions = torch.from_numpy(data['actions']).flatten(0, 1)
    windows = frames.size(1)-8
    draws = torch.randint(len(frames)*windows, (8,), generator=torch.Generator().manual_seed(98))
    scenes, starts = draws.div(windows, rounding_mode='floor'), draws % windows
    commands = torch.stack([actions[i, t:t+8] for i, t in zip(scenes, starts, strict=True)])
    return frames[scenes, starts], commands, frames[scenes, starts+8]


@torch.no_grad()
def measurements(directory):
    runs = products(directory)
    frame, commands, future = first_batch(runs['datasets/plumes', ''])
    for student, teacher in product(SEEDS['six'], repeat=2):
        torch.manual_seed(student)
        model = JEPA(16)
        torch.manual_seed(teacher)
        model.target = JEPA(16).target
        code = normalize(model.context(frame[:, None]))
        forecast = model(frame, commands, True)
        for arm, view in [('jepa', 'patch'), ('center', 'center')]:
            path = runs[f'recipes/{arm}-s{student}-t{teacher}', '']/'training/metrics.jsonl'
            logs = [json.loads(line) for line in path.read_text().splitlines()]
            require([row['step'] for row in logs] == list(range(1, 688)), 'Incomplete log.')
            target = model.encode_target(future, view)
            loss = F.smooth_l1_loss(forecast, target).item()
            require(loss == logs[0]['loss'], 'First loss differs from the run.')
            yield arm, student == teacher, (
                F.smooth_l1_loss(code, model.encode_target(frame, view)).item(),
                F.smooth_l1_loss(code, target).item(), loss, logs[0]['grad'], logs[-1]['loss'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    values = list(measurements(parser.parse_args().directory))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['arm', 'matched', 'count', 'same_frame', 'future_no_predictor', 'first_loss',
                     'first_gradient_norm', 'last_loss'])
    for arm, matched in product(('jepa', 'center'), (True, False)):
        group = [v for a, m, v in values if (a, m) == (arm, matched)]
        writer.writerow([arm, matched, len(group), *map(mean, zip(*group, strict=True))])
