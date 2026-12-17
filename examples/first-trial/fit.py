"""A teaching example with two features, two classes and a fixed validation split.

Compare nearest-centroid predictions before and after dividing coordinate
differences by the training ranges. These invented cases illustrate both
gains and losses. They give no estimate of performance on new data.
"""
import argparse
import csv
from pathlib import Path
from statistics import mean

TRAIN = [(0, 0, 'A'), (2, 100, 'A'), (4, 20, 'B'), (6, 120, 'B')]
VALIDATION = [(1, 80, 'A'), (5, 40, 'B'), (1, 40, 'A'), (5, 80, 'B'), (4, 40, 'A')]


def fit(training, scale):
    centers = {}
    for label in sorted({row[2] for row in training}):
        points = [(x, y) for x, y, target in training if target == label]
        centers[label] = tuple(map(mean, zip(*points)))
    xs, ys, _ = zip(*training)
    ranges = (max(xs) - min(xs) or 1, max(ys) - min(ys) or 1) if scale else (1, 1)

    def predict(x, y):
        def distance(label):
            a, b = centers[label]
            return ((x - a) / ranges[0]) ** 2 + ((y - b) / ranges[1]) ** 2

        return min(centers, key=distance)

    return predict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--scale', action='store_true')
    args = parser.parse_args()
    predict = fit(TRAIN, args.scale)
    rows = [(i, truth, predict(x, y)) for i, (x, y, truth) in enumerate(VALIDATION, 1)]
    with (args.output / 'cases.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['case', 'truth', 'prediction'])
        writer.writerows(rows)
    correct = sum(truth == prediction for _, truth, prediction in rows)
    print(f'{correct}/{len(rows)} correct on validation')


if __name__ == '__main__':
    main()
