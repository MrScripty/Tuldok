"""Generate an eight-draw grid and show the first draw's trajectory under each requested label."""
import argparse
from pathlib import Path
import sys

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent / 'code'))
from evaluate import grid, load  # noqa: E402
from samplers.solver import CALLS, solve  # noqa: E402


def sample(weights, destination, seed, classes, method='euler32'):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    model = load(weights)
    rng = torch.Generator().manual_seed(seed)
    # Keep the batch size used for evaluation, including when displaying a single label.
    noise = torch.randn(64, 784, generator=rng).repeat(10, 1)
    path = solve(method, model, noise, torch.arange(10).repeat_interleave(64)).reshape(5, 10, 64, 784)
    destination.mkdir()
    grid(path[-1, classes, :8]).save(destination / 'samples.png')
    grid(path[:, classes, 0]).save(destination / 'trajectory.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('weights', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--seed', type=int, default=123)
    parser.add_argument('--label', type=int, choices=range(10))
    parser.add_argument('--method', choices=CALLS, default='euler32')
    args = parser.parse_args()
    classes = list(range(10)) if args.label is None else [args.label]
    sample(args.weights, args.destination, args.seed, classes, args.method)
