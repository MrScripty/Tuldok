"""Locate relative L2 error in frozen predictions without modifying them."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np
from safetensors.torch import load_file
import torch

from verify import products, require
from verify_readouts import JEPA, close, gradient


def decompose(prediction, truth):
    """Allocate each frame's relative L2 error in proportion to orthogonal error energies."""
    def dot(a, b):
        return (a*b).sum((-2, -1), keepdims=True)

    error = prediction-truth
    offset = error.mean((-2, -1), keepdims=True)
    centered = truth - truth.mean((-2, -1), keepdims=True)
    energy = dot(centered, centered)
    require(np.all(energy > 0), 'Contrast needs nonconstant truth in each frame.')
    contrast = centered * (dot(error, centered)/energy)
    residual = error - offset - contrast
    scale = np.sqrt(dot(error, error)*dot(truth, truth))
    components = [np.broadcast_to(offset, truth.shape), contrast, residual]
    shares = [dot(x, x)/np.where(scale == 0, 1., scale) for x in components]
    total = np.linalg.norm(error, axis=(-2, -1))/np.linalg.norm(truth, axis=(-2, -1))
    close(sum(shares).ravel(), total.ravel())
    return [x.mean() for x in (total, *shares)]


def alignment(prediction, truth):
    """Compare patterns after centering each frame. Keep the signed gain separate."""
    def centered(field):
        flat = field.reshape(len(field), -1)
        return flat-flat.mean(1, keepdims=True)

    x, y = centered(truth), centered(prediction)
    xx, yy, xy = ((a*b).sum(1) for a, b in ((x, x), (y, y), (x, y)))
    require(np.all(xx*yy > 0), 'Correlation requires nonconstant fields.')
    gain = xy/xx
    unexplained = ((y-gain[:, None]*x)**2).sum(1)/(truth**2).sum((-2, -1))
    return (xy/np.sqrt(xx*yy)).mean(), gain.mean(), unexplained.mean()


@torch.no_grad()
def rows(directory):
    runs = products(directory)
    data = runs.get(('datasets/panel', ''), runs['datasets/plumes', ''])
    with np.load(data/'test.npz') as panel:
        ids = panel['ids']
        commands = torch.from_numpy(panel['actions']).flatten(0, 1)
        domains = {key: torch.from_numpy(panel[key]).flatten(0, 1) for key in ('ordinary', 'sharp')}
    for ref, subject in sorted(runs):
        if ref != 'benchmarks/test':
            continue
        state = load_file(runs['recipes/'+subject, '']/'probe.safetensors')
        require(not set(state['calibration'].tolist()).intersection(ids), 'Calibration leaked into test.')
        model = JEPA(16).eval()
        model.load_state_dict({k: state[k] for k in model.state_dict()})
        with np.load(runs[ref, subject]/'fields.npz') as saved:
            np.testing.assert_array_equal(ids, saved['ids'])
            for domain, frames in domains.items():
                features = model(frames[:, 0], commands, True).movedim(1, -1).double()
                density = frames[:, 1].double().numpy()
                field = (features @ state['density'] + state['density_bias']).numpy()
                magnitude = (features @ state['magnitude'] + state['magnitude_bias']).numpy()
                front = gradient(density)
                close(front, saved[domain+'_truth'])
                close(gradient(field), saved[domain+'_density'])
                close(magnitude, saved[domain+'_magnitude'])
                for name, pred, truth in [('field', field, density), ('derived', gradient(field), front),
                                          ('magnitude', magnitude, front)]:
                    yield [subject, domain, name, *decompose(pred, truth), *alignment(pred, truth)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['subject', 'domain', 'target', 'total', 'offset', 'contrast', 'residual', 'correlation', 'gain', 'energy'])
    writer.writerows(rows(args.outputs))
