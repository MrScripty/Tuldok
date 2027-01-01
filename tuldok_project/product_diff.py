"""Compare verified bytes by logical product and relative path across two offline exports."""
from pathlib import Path

from . import saved_products


def _weights(left, right, project_id, before, after, path, engine, pins):
    from . import v1
    report = v1.compare_saved_weights(right, after['run_id'], path, before['run_id'], path,
                                      other_directory=left, engine=engine,
                                      expect_inventory=pins[1], expect_other_inventory=pins[0])
    for role, row in (('baseline', before), ('candidate', after)):
        origin = report['saved_products'][role]
        if origin['project_id'] != project_id or any(origin[k] != value for k, value in row.items()):
            raise ValueError('Product identity changed during the weight scan.')
    coverage, total = report['coverage'], report['total']
    valid = coverage['complete'] and not total['nonfinite'] and total['largest_change'] is not None
    if coverage.get('wide_integers') and total['largest_change'] == 0:
        valid = False
    return dict(coverage=coverage, nonfinite=total['nonfinite'], largest_change=total['largest_change'],
                values_equal=total['largest_change'] == 0 if valid else None)


def compare(directory, other_directory, *, limit, check_weights, pins=(None, None)):
    if type(limit) is not int or not 1 <= limit <= 10_000:
        raise ValueError('Choose a difference limit from 1 to 10000.')
    if check_weights not in (None, 'python', 'numpy'):
        raise ValueError('Choose python or numpy to check weights.')
    left, right = Path(directory), Path(other_directory)
    products = []
    changed = shared = paths = differences = scans = 0
    for project_id, (before, a), (after, b) in saved_products.paired_trees(left, right, pins=pins):
        row = before or after
        same_run = bool(before and after and before['run_id'] == after['run_id'])
        shared += same_run
        names = a.keys() | b.keys()
        changes, count = [], 0
        for name in sorted(names):
            x, y = a.get(name), b.get(name)
            if x == y:
                continue
            count += 1
            if differences + count <= limit:
                item = dict(path=name, before=x, after=y)
                if check_weights and name.lower().endswith('.safetensors') and x and y and 'directory' not in (x, y):
                    item['weights'] = _weights(left, right, project_id, before, after, name, check_weights, pins)
                    scans += 1
                changes.append(item)
        state = 'added' if not before else 'removed' if not after else 'changed' if count else 'unchanged'
        products.append(dict(reference=row['reference'], subject=row['subject'], state=state,
                             before=before, after=after, same_run=same_run, paths=len(names),
                             differences=count, changes=changes))
        changed += state != 'unchanged'
        paths += len(names)
        differences += count
    return dict(format='tuldok_product_diff_v1', project_id=project_id, products=products,
                identical=changed == 0, changed_products=changed, shared_runs=shared,
                paths=paths, differences=differences, truncated=differences > limit,
                weight_engine=check_weights, weight_scans=scans)
