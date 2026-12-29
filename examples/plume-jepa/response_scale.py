"""Recover response length and cosine from measured errors, using the simulator as an oracle."""
import csv
import math
from pathlib import Path
import sys

import numpy as np

from command_strength import IDS, inputs, intervention


def diagnostic(energy, gain, response):
    square = response/energy+2*gain-1
    if not (math.isfinite(square) and square > 0):
        raise ValueError('Cannot match a zero or invalid response length.')
    length = math.sqrt(square)
    cosine = gain/length
    if abs(cosine) > 1+1e-10:
        raise ValueError('Inconsistent response records.')
    cosine = max(-1., min(1., cosine))
    return length, cosine, response, 2*(1-cosine)*energy


def run(path, folder):
    energies = {}
    args = inputs()
    for strength in (.25, .5, .75, 1.):
        y = intervention(*args, strength)[1].numpy()
        diff = (y[:, 0]-y[:, 1])/2
        ratios = (diff**2).sum((1, 2))/((y**2).sum((1, 2, 3))/2)
        for i, value in zip(IDS, ratios, strict=True):
            energies[i, strength] = float(value)
    folder.mkdir(exist_ok=True)
    with path.open(newline='') as source, (folder/'scale.csv').open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow('cohort arm seed family strength length cosine original matched'.split())
        for r in csv.DictReader(source):
            strength = float(r['strength'])
            if strength:
                family = int(r['family'])
                values = diagnostic(energies[family, strength], float(r['gain']), float(r['response']))
                writer.writerow([r['cohort'], r['arm'], r['seed'], family, strength, *values])


if __name__ == '__main__':
    run(*map(Path, sys.argv[1:]))
