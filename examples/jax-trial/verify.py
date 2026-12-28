"""Recompute every update and trajectory in scalar Python without importing the trainer."""
import argparse
import json
import math
import random


def verify(report, device, interaction):
    if report['platform'] != {'cpu': 'cpu', 'cuda': 'gpu'}[device] or report['interaction'] is not interaction:
        raise ValueError('Wrong device or representation')
    rng = random.Random(17)
    rows = [(2 * rng.random() - 1, 2 * rng.random() - 1, rng.choice((-1, 1))) for _ in range(320)]
    if len({row[:2] for row in rows}) != 320:
        raise ValueError('Duplicate state')
    matrix = [[0., 0., 0.], [0., 0., 0.]]

    def features(x, y, sign):
        return (x * sign, y * sign, sign) if interaction else (x, y, sign)

    def apply(row, vector):
        return sum(w * v for w, v in zip(row, vector, strict=True))

    losses = []
    for _ in range(128):
        gradients = [[0., 0., 0.], [0., 0., 0.]]
        loss = 0.
        for x, y, sign in rows[:256]:
            vector = features(x, y, sign)
            for i, expected in enumerate((-sign * y, sign * x)):
                residual = apply(matrix[i], vector) - expected
                loss += residual * residual / 512
                for j, value in enumerate(vector):
                    gradients[i][j] += residual * value / 256
        losses.append(loss)
        for i in range(2):
            for j in range(3):
                matrix[i][j] -= gradients[i][j] / 4

    errors = [[] for _ in range(16)]
    for x, y, sign in rows[256:]:
        truth = complex(x, y)
        for step in errors:
            vector = features(x, y, sign)
            x, y = (apply(row, vector) for row in matrix)
            truth *= sign * 1j
            step.append(abs(complex(x, y) - truth))

    def differences(actual, expected):
        for a, b in zip(actual, expected, strict=True):
            if type(a) not in (float, int) or not math.isclose(a, b, rel_tol=0, abs_tol=1e-4):
                raise ValueError(f'Expected {b}, observed {a}')
            yield abs(a - b)

    maximum = max(differences(report['losses'], losses))
    for key, reference in [('weights', list(zip(*matrix))), ('errors', errors)]:
        for actual, expected in zip(report[key], reference, strict=True):
            maximum = max(maximum, *differences(actual, expected))
    endpoint = sum(report['errors'][-1]) / 64
    if not (endpoint < 0.001 if interaction else endpoint > 0.5):
        raise ValueError('Endpoint criterion missed')
    return dict(mean_error_1=sum(report['errors'][0]) / 64, mean_error_16=endpoint, max_difference=maximum)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('device', choices=['cpu', 'cuda'])
    parser.add_argument('features', choices=['linear', 'interaction'])
    parser.add_argument('report', type=argparse.FileType())
    args = parser.parse_args()
    print(json.dumps(verify(json.load(args.report), args.device, args.features == 'interaction')))
