"""Trace verified comparison phases on trusted B42 exports in disposable storage."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import get_ident
from time import perf_counter_ns
from unittest.mock import patch

from b58_replay import TASKS, encoded


def trace(package, project, root, key, metric, expected):
    api, reader, products, cases, integrity = package
    name, kind, arms = TASKS[key]
    integrity._files.close()
    stamps = []
    owner = get_ident()

    def observe(module, method):
        original = getattr(module, method)

        def timed(*args, **kwargs):
            start = perf_counter_ns()
            value = original(*args, **kwargs)
            stamps.append((method, start, perf_counter_ns(), get_ident() == owner))
            return value
        return patch.object(module, method, timed)

    with ExitStack() as stack:
        stack.enter_context(observe(reader, '_panel_reader'))
        stack.enter_context(observe(products, '_verified_inputs'))
        stack.enter_context(observe(cases, 'measurements'))
        if hasattr(integrity, '_warm_input'):
            stack.enter_context(observe(integrity, '_warm_input'))
        begin = perf_counter_ns()
        report = api.compare_saved_seed_metrics(project, root, name, [metric], arms=arms, arm_type=kind,
                                                limit=200, verify_inputs=True)
        end = perf_counter_ns()
    assert sha256(encoded(report)).hexdigest() == expected
    caller = [(method, start, stop) for method, start, stop, main in stamps if main and method != '_warm_input']
    assert [m for m, _, _ in caller] == ['_panel_reader'] + ['measurements']*4 + ['_verified_inputs']
    _, lookup_start, lookup_end = caller[0]
    _, verify_start, verify_end = caller[-1]
    last = caller[-2][2]
    phases = dict(open=lookup_start-begin, history=lookup_end-lookup_start, scores=last-lookup_end,
                  gap=verify_start-last, inputs=verify_end-verify_start, finish=end-verify_end)
    assert sum(phases.values()) == end-begin
    helper = [stop for method, _, stop, main in stamps if not main and method == '_warm_input']
    return dict(phases_ns=phases, elapsed_ns=end-begin, helper_after_scores_ns=max(helper, default=last)-last,
                helper_files=len(helper))


def main(trial, archive, nested):
    from tuldok_project import v1, saved_conditions, saved_products, saved_cases, integrity
    sys.path.insert(0, str(trial.parent))
    from trial.tuldok_project import v1 as api, saved_conditions as reader, saved_products as products
    from trial.tuldok_project import saved_cases as cases, integrity as alternate
    assert Path(api.__file__).is_relative_to(trial.resolve()) and alternate is not integrity
    reference = (v1, saved_conditions, saved_products, saved_cases, integrity)
    comparison = (api, reader, products, cases, alternate)
    assert hasattr(integrity, '_warm_input') == nested and hasattr(alternate, '_warm_input')
    versions = dict(queue=reference, nested=comparison) if nested else dict(released=reference, queue=comparison)
    rows = Path(__file__).with_name('b82-queue.jsonl').read_text().splitlines()
    expected = {row['study']: row['report_sha256'] for row in map(json.loads, rows)}
    with tempfile.TemporaryDirectory() as temp:
        for key, metric in [('byte-decoder', 'nll'), ('character-flow', 'energy'), ('plume-world', 'endpoint')]:
            project = Path(temp)/key
            subprocess.run(['git', 'clone', '-q', archive/key/'study.bundle', project], check=True)
            root = shutil.copytree(archive/key/'lineage', Path(temp)/(key+'-export'))
            for i in range(13):
                for label in (reversed(versions) if i % 2 else versions):
                    result = trace(versions[label], project/'project', root, key, metric, expected[key])
                    print(json.dumps(dict(study=key, reader=label, round=i, **result)), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for this replay.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--nested', action='store_true', help='compare flat and nested queues')
    main(**vars(parser.parse_args()))
