"""Compare M17 with the original weight scanner, M15 scans and M16 export verification."""
from importlib import util
import json
import math
from pathlib import Path
import sys
from unittest.mock import patch

from m13_drift import check, direct, require
from m15_drift import FILE, FULL, LOCAL, parallel, tasks, timed
from m16_replay import control, locate
from tuldok_project import inside, inside_weights, v1


def total(rows):
    # The mapped controls only run on the known finite reference models.
    def norm(field):
        return math.sqrt(math.fsum(r[field]**2 for r in rows.values()))

    a, b, d = map(norm, ('norm', 'other_norm', 'difference_norm'))
    dot = math.fsum((r['cosine'] or 0.)*r['norm']*r['other_norm'] for r in rows.values())
    return dict(parameters=sum(r['parameters'] for r in rows.values()), norm=a, other_norm=b,
                difference_norm=d, largest_change=max(r['largest_change'] for r in rows.values()),
                relative_change=d/b, cosine=dot/(a*b), nonfinite=0)


def trial(case, left, right, readers, reverse, fastest):
    reference = direct(left, right, 'numpy')
    aggregate = total(reference)
    a = inside.Product(left.parent.name, left.parent)
    b = inside.Product(right.parent.name, right.parent)
    opts = dict(path=left.name, other=b, other_path=right.name, engine='numpy')
    before = readers['prior'](a, **opts)
    require(before['coverage']['complete'], case)

    def validate(name, result):
        if name in readers:
            check({'total': result['total']}, {'total': aggregate})
            require({k: v for k, v in result.items() if k not in ('tensors', 'total')} ==
                    {k: v for k, v in before.items() if k not in ('tensors', 'total')}, case)
            result = {r['array']: {k: v for k, v in r.items() if k != 'array'} for r in result['tensors']}
        check(result, reference)

    methods = {k: lambda f=f: f(a, **opts) for k, f in readers.items()}
    methods.update({k: lambda k=k: parallel(left, right, k) for k in ('mapped', 'blocks')})
    result = timed(methods, reverse, validate)
    print(json.dumps(dict(task=case, reverse=reverse, **result)), flush=True)
    if case != 'windows':
        return
    if not reverse:
        fastest = min(('mapped', 'blocks'), key=result['median_ms'].get)
    roots = (left.parent.parent, right.parent.parent)
    refs = ['recipes/local', 'recipes/decoder']
    rows = locate(roots, refs)
    require([r['run_id'] for r in rows] == [LOCAL, FULL], 'Origins')
    before['saved_products'] = dict(candidate=rows[0], baseline=rows[1])

    def saved(f):
        with patch.object(inside_weights, 'scan_weights', f):
            return v1.compare_saved_weights(roots[0], refs[0], FILE, refs[1], FILE, engine='numpy')

    def mapped():
        values, origins = control(roots, refs, FILE, lambda x, y: parallel(x, y, fastest))
        return values, total(values), origins

    def verify(name, result):
        if name == fastest:
            result, combined, origins = result
            require(rows == origins, 'Producers')
            check({'total': combined}, {'total': aggregate})
        validate(name, result)

    methods = {k: lambda f=f: saved(f) for k, f in readers.items()}
    methods[fastest] = mapped
    result = timed(methods, reverse, verify)
    print(json.dumps(dict(task='saved', reverse=reverse, **result)), flush=True)


if __name__ == '__main__':
    archive, original, mode = sys.argv[1:4]
    work = tasks(Path(archive)/'checkpoint-lineage-2026-12-29/outputs',
                 Path(archive)/'checkpoint-restart-2026-12-30')
    spec = util.spec_from_file_location('tuldok_project.m17_prior', original)
    old = util.module_from_spec(spec)
    spec.loader.exec_module(old)
    readers = dict(prior=old.scan_weights, candidate=inside_weights.scan_weights)
    if mode == 'forward':
        for task in work:
            trial(*task, readers, False, None)
    elif mode == 'reverse':
        forward = json.loads(Path(sys.argv[4]).read_text().splitlines()[0])
        best = min(('mapped', 'blocks'), key=forward['median_ms'].get)
        for task in reversed(work):
            trial(*task, readers, True, best)
    else:
        raise SystemExit('Choose forward or reverse.')
