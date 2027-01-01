"""Group recorded benchmark inputs without inferring independence from matching names."""
from collections import Counter, defaultdict

from . import documents, saved_products


def audit(directory, benchmark, *, against=None, expect=None, expect_against=None, fit_file=None):
    copies = [(directory, expect)]
    if against is not None:
        copies.append((against, expect_against))
    elif expect_against is not None:
        raise ValueError('Choose a second export before supplying its inventory digest.')
    if fit_file is not None and (documents.relative_path_problem(fit_file) or not fit_file.isprintable()
                                 or len(fit_file.encode()) > 4096):
        raise ValueError('Choose a printable relative path up to 4096 bytes within each fit.')
    leaves = {}

    def record(run, name, digest):
        if name == fit_file and digest is not None:
            leaves[run] = digest.hex()

    project, pins, roots, products = saved_products.benchmark_origins(
        benchmark, copies, record_entry=record if fit_file is not None else None)
    subjects = {}
    evaluations = Counter()
    fits = defaultdict(set)
    roles = defaultdict(dict)
    for index, runs in enumerate(roots, 1):
        for run in runs:
            score = products[run]
            recipe = score['inputs'].get('{recipe}')
            if not recipe or not score['subject']:
                raise ValueError(f'Expected a subject and recorded recipe for evaluation {run}.')
            fit = recipe['run_id']
            member = f"{index}/{score['subject']}"
            subjects[member] = dict(evaluation=run, fit=fit)
            evaluations[run] += 1
            fits[fit].add(run)
            for stage, row in (('evaluation', score), ('fit', products[fit])):
                for name, edge in row['inputs'].items():
                    if name != '{recipe}':
                        roles[stage, name][member] = edge
    fit_digests = {}
    if fit_file is not None:
        for fit in fits:
            if fit not in leaves:
                raise ValueError(f'No regular file {fit_file!r} in saved fit {fit}.')
            fit_digests[fit] = leaves[fit]
    return dict(format='tuldok_benchmark_origins_v1', project_id=project, benchmark=benchmark,
                inventories=pins, subjects=subjects, products=products,
                repeated_evaluations=sorted(run for run, count in evaluations.items() if count > 1),
                shared_fits=sorted(fit for fit, scores in fits.items() if len(scores) > 1),
                matching_fit_trees=_matches({run: products[run]['content_sha256'] for run in fits}),
                matching_evaluation_trees=_matches({run: products[run]['content_sha256'] for run in evaluations}),
                fit_file=fit_file, fit_digests=fit_digests,
                matching_fit_files=_matches(fit_digests) if fit_file is not None else None,
                roles=[_role(stage, name, members, subjects, products)
                       for (stage, name), members in sorted(roles.items())],
                scope='Verified recorded trees and links in trusted exports. Whole-tree digests and output keys '
                      'cannot establish sample equality, model equality or independent fits.')


def _matches(digests):
    groups = defaultdict(list)
    for run, digest in digests.items():
        groups[digest].append(run)
    return sorted(sorted(group) for group in groups.values() if len(group) > 1)


def _role(stage, name, members, subjects, products):
    groups = {}
    for member, edge in members.items():
        digest = products[edge['run_id']]['content_sha256']
        output = edge['output']
        groups.setdefault((digest, output), []).append(member)
    return dict(stage=stage, name=name, missing=sorted(subjects.keys() - members.keys()),
                variants=[dict(content_sha256=digest, output=output, members=labels)
                          for (digest, output), labels in groups.items()])
