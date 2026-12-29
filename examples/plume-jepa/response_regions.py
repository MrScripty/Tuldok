"""Regional error contributions on the same full steering commands for both models."""
import csv
from pathlib import Path
import sys

from safetensors.torch import load_file
import torch

from jepa import JEPA
from region_probes import paired_error
from simulate import simulate

CUTS = (.4, .5, .6)
REGIONS = ('front', 'core', 'background')
PANELS = [('prior', 80_000_000, .5), ('sharp', 81_000_000, .5), ('ordinary', 81_000_000, 1.)]


def partition(y, cut):
    dx, dy = [(y.roll(-1, i)-y.roll(1, i))/2 for i in (-1, -2)]
    speed = torch.hypot(dx, dy)
    front = (speed >= cut*speed.amax((-2, -1), keepdim=True)).any(0)
    dense = (y >= .25*y.amax((-2, -1), keepdim=True)).any(0)
    return torch.where(front, 0, torch.where(dense, 1, 2)).long()


def optimal(pred, truth):
    # Change only the size of the response, keeping its pattern and midpoint.
    change, actual = (p[0]-p[1] for p in (pred, truth))
    square = change.square().sum()
    if not square:
        return pred
    factor = ((change*actual).sum()/square).clamp_min(0)
    return pred.mean(0) + torch.stack([change, -change])*(factor/2)


def contributions(pair, truth, masks):
    corrected = optimal(pair, truth)
    for cut, labels in masks:
        raw = paired_error(pair, truth, regions=labels)
        best = paired_error(corrected, truth, regions=labels)
        if abs(sum(r['response'] for r in best['regions'])-best['response']) > 1e-10:
            raise ValueError('Regional contributions disagree with the field.')
        for a, b in zip(raw['regions'], best['regions'], strict=True):
            yield [cut, REGIONS[a['region']], a['sites'], a['signal'], a['response'], b['response']]


@torch.no_grad()
def run(destination):
    paths = sorted(Path('original').glob('*.safetensors'))
    if len(paths) != 36:
        raise ValueError('Expected the 36 retained fits.')
    destination.mkdir(exist_ok=True)
    with (destination/'regions.csv').open('x', newline='') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow('cohort arm seed panel family cut region sites signal raw optimal'.split())
        for panel, start, width in PANELS:
            ids = range(start, start+128)
            frames, actions = simulate(ids, width)
            x = torch.from_numpy(frames[:, :, 8]).flatten(0, 1)
            u = torch.from_numpy(actions[:, :, 8:16]).flatten(0, 1)
            y = torch.from_numpy(frames[:, :, 16]).double()
            masks = [[(cut, partition(pair, cut)) for cut in CUTS] for pair in y]
            for path in paths:
                cohort, arm, seed = path.stem.split('-')
                state = load_file(path)
                model = JEPA(16).eval()
                model.load_state_dict({k: state[k] for k in model.state_dict()})
                h = model(x, u, True).movedim(1, -1).double()
                pred = (h @ state['density'] + state['density_bias']).unflatten(0, (-1, 2))
                for family, p, t, m in zip(ids, pred, y, masks, strict=True):
                    for row in contributions(p, t, m):
                        writer.writerow([cohort, arm, seed, panel, family, *row])


if __name__ == '__main__':
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    run(Path(sys.argv[1]))
