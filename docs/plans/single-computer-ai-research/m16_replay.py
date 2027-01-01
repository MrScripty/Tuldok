"""M16. Compare complete verified pairs in the trusted offline study archives."""
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from m12_compare import answer, direct, require
from m12_direct import chunks, words
from tuldok_project import inside, inside_weights, integrity, saved_products, v1


def projects(root):
    pair = root/'decoder-restore-overlap-2026-12-30'/'handoff'
    yield 'handoff', (pair/'before', pair/'after'), ('decoder', 'decoder'), 'model'
    runs = root/'checkpoint-lineage-2026-12-29'/'outputs'
    yield 'local', (runs, runs), ('decoder', 'local'), 'model'
    for study, a, b, file in [('byte-decoder', 'span-full', 'span-local', 'model'),
                              ('character-flow', 'chars-add', 'chars-gate', 'ema'),
                              ('plume-world', 'plume-gather', 'plume-scatter', 'model')]:
        runs = root/'case-regressions-2026-12-29'/study/'lineage'
        yield study, (runs, runs), (a+'-s17', b+'-s17'), file


def previous(roots, refs, file):
    # e8746edb, valid fixture path only.
    def capture():
        rows = []
        for root in dict.fromkeys(roots):
            selectors = [ref for path, ref in zip(roots, refs) if path == root]
            seen = set()
            for row in saved_products._resolve(root, selectors):
                if row['run_id'] not in seen:
                    saved_products._verify_run(root, row)
                    seen.add(row['run_id'])
                rows.append(row)
        return rows

    rows = capture()
    left, right = [inside.Product(row['run_id'], root/row['run_id']) for root, row in zip(roots, rows)]
    result = inside_weights.scan_weights(left, path=file, other=right, other_path=file, engine='exact')
    require(capture() == rows, 'Changed runs.')
    result['saved_products'] = dict(candidate=rows[0], baseline=rows[1])
    return result


def locate(roots, refs):
    inventories = {}
    for root in dict.fromkeys(roots):
        doc = json.loads((root/'products.json').read_bytes())
        require(set(p.name for p in root.iterdir()) == {'products.json', *(r['run_id'] for r in doc['products'])},
                'Wrong inventory.')
        inventories[root] = doc
    rows = []
    for root, ref in zip(roots, refs):
        doc = inventories[root]
        row, = [r for r in doc['products'] if r['reference'] == ref]
        rows.append(dict(row, project_id=doc['project_id']))
    return rows


def control(roots, refs, file, scan):
    def checked():
        rows = locate(roots, refs)
        paths = [root/row['run_id'] for root, row in zip(roots, rows)]
        ahead = integrity.ReadAhead(paths)
        for path, row in zip(paths, rows):
            require(integrity.tree_digest(path, ahead=ahead) == row['content_sha256'], 'Damaged run.')
        return paths, rows

    paths, rows = checked()
    result = scan(*(p/file for p in paths))
    require(checked() == (paths, rows), 'Changed runs.')
    return result, rows


def orders(keys, before):
    if before:
        return [keys, keys]
    cycle = [[keys[(j+i) % 5] for j in (0, 1, 4, 2, 3)] for i in range(5)]
    return [keys] + (cycle + [k[::-1] for k in cycle])*2


def measure(task, roots, names, stem, series):
    file = stem+'.safetensors'
    refs = ['recipes/'+n for n in names]
    rows = locate(roots, refs)
    oracle = direct('pt', *(root/row['run_id']/file for root, row in zip(roots, rows)))
    methods = dict(previous=lambda: previous(roots, refs, file),
                   current=lambda: v1.compare_saved_weights(roots[0], refs[0], file, refs[1], file,
                                                           other_directory=roots[1], engine='exact'),
                   torch=lambda: control(roots, refs, file, lambda a, b: words(a, b, False)),
                   numpy=lambda: control(roots, refs, file, lambda a, b: words(a, b, True)),
                   chunks=lambda: control(roots, refs, file, chunks))
    keys = list(methods)
    expected = None
    if series == 'reverse':
        keys.reverse()
    for i, order in enumerate(orders(keys, series == 'before')):
        times = {}
        for key in order:
            integrity._files.close()
            start = perf_counter_ns()
            result = methods[key]()
            times[key] = perf_counter_ns()-start
            if key in ('previous', 'current'):
                if expected is None:
                    expected = result
                require(result == expected, 'Different full report.')
                origins = result['saved_products']
                result = answer(result), [origins['candidate'], origins['baseline']]
            require(result == (oracle, rows), 'Different verdict or provenance.')
        digest = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
        print(json.dumps(dict(task=task, series=series, round=i, report=digest, ns=times,
                              changed=sum(not same for _, same in oracle.values()),
                              parameters=sum(count for count, _ in oracle.values()))), flush=True)


if __name__ == '__main__':
    series = sys.argv[2]
    require(series in ('before', 'forward', 'reverse'), 'Unknown series.')
    cases = list(projects(Path(sys.argv[1])))
    for case in reversed(cases) if series == 'reverse' else cases:
        measure(*case, series)
