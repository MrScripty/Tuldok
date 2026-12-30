"""Describe initialization and sampling interventions in a complete crossed teacher experiment."""
from itertools import product
from math import isfinite
from statistics import mean


def contrasts(grid, focal, *, axes=('initialization', 'stream')):
    """Apply the same single-switch rule to both axes of a matched seed grid."""
    if axes not in (('initialization', 'stream'), ('student', 'teacher')):
        raise ValueError('Expected a supported pair of intervention axes.')
    first, second = axes
    seeds = sorted({i for i, _ in grid})
    others = [s for s in seeds if s != focal]
    if (focal not in seeds or not others or set(grid) != set(product(seeds, repeat=2))
            or not all(isfinite(v) for v in grid.values())):
        raise ValueError('Expected finite effects in every pairing, including the selected seed.')
    origin = grid[focal, focal]
    switches = []
    for k in others:
        diagonal = grid[k, k] - origin
        a, b = grid[k, focal] - origin, grid[focal, k] - origin
        switches.append({'seed': k, 'diagonal': diagonal, first: a, second: b, 'interaction': diagonal-a-b})

    def averages(rows):
        return {k: mean(r[k] for r in rows) for k in ('diagonal', first, second, 'interaction')}

    average = averages(switches)
    omissions = {str(k): averages([r for r in switches if r['seed'] != k]) for k in others} if len(others) > 1 else {}
    sufficient = {key: bool(omissions) and all(r[key] > 0 for r in switches)
                  and all(row['diagonal'] > 0 and row[key] > row['diagonal']/2
                          for row in (average, *omissions.values())) for key in axes}
    row = 'fixed_init' if first == 'initialization' else 'fixed_'+first
    margins = [{'seed': s, row: mean(grid[s, w] for w in seeds),
                'fixed_'+second: mean(grid[i, s] for i in seeds)} for s in seeds]
    return dict(focal=focal, gain=origin, switches=switches, average=average, omissions=omissions,
                sufficient=sufficient if omissions else None, margins=margins)
