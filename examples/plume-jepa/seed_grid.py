"""Describe initialization and sampling interventions in a complete crossed teacher experiment."""
from itertools import product
from math import isfinite
from statistics import mean


def contrasts(grid, focal):
    seeds = sorted({i for i, _ in grid})
    others = [s for s in seeds if s != focal]
    if (focal not in seeds or not others or set(grid) != set(product(seeds, repeat=2))
            or not all(isfinite(v) for v in grid.values())):
        raise ValueError('Expected finite effects in every pairing, including the selected seed.')
    origin = grid[focal, focal]
    switches = []
    for k in others:
        diagonal = grid[k, k] - origin
        init, stream = grid[k, focal] - origin, grid[focal, k] - origin
        switches.append(dict(seed=k, diagonal=diagonal, initialization=init, stream=stream,
                             interaction=diagonal-init-stream))

    def averages(rows):
        return {k: mean(r[k] for r in rows) for k in ('diagonal', 'initialization', 'stream', 'interaction')}

    average = averages(switches)
    omissions = {str(k): averages([r for r in switches if r['seed'] != k]) for k in others} if len(others) > 1 else {}
    sufficient = {key: bool(omissions) and all(r[key] > 0 for r in switches)
                  and all(row['diagonal'] > 0 and row[key] > row['diagonal']/2
                          for row in (average, *omissions.values())) for key in ('initialization', 'stream')}
    margins = [dict(seed=s, fixed_init=mean(grid[s, w] for w in seeds),
                    fixed_stream=mean(grid[i, s] for i in seeds)) for s in seeds]
    return dict(focal=focal, gain=origin, switches=switches, average=average, omissions=omissions,
                sufficient=sufficient if omissions else None, margins=margins)
