"""Roll a fitted model forward from one state under a new sequence of velocity commands."""
import argparse
from pathlib import Path
import sys

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from evaluate import load  # noqa: E402


@torch.inference_mode()
def forecast(weights, initial, commands):
    if (initial.shape != (24, 24) or commands.ndim != 4 or commands.shape[1:] != (24, 24, 2)
            or not 1 <= len(commands) <= 512):
        raise ValueError('Supply one 24×24 initial density and 1 to 512 commands shaped 24×24×2.')
    if not np.isfinite(initial).all() or initial.min() < 0 or not np.isfinite(commands).all():
        raise ValueError('Use nonnegative finite densities and finite commands.')
    if np.max(np.abs(commands)) > 0.341:
        raise ValueError('Commands exceed the velocity range of this study.')
    model = load(weights)
    x = torch.tensor(initial[None], dtype=torch.float32)
    actions = torch.tensor(commands[None], dtype=torch.float32)
    frames = model.rollout(x, actions)[0].numpy()
    if not np.isfinite(frames).all():
        raise ValueError('Non-finite forecast.')
    return frames


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('commands', type=Path, help='NPZ containing initial and commands only')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with np.load(args.commands) as source:
        if set(source.files) != {'initial', 'commands'}:
            parser.error('Supply only initial and commands.')
        result = forecast(args.weights, source['initial'], source['commands'])
    with args.output.open('xb') as stream:
        np.save(stream, result)
