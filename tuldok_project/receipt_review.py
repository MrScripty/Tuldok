"""Read one portable comparison without consulting the workspace or claiming verification."""
import hashlib

from . import case_notes, documents, replay
from .store import ProjectError


def read(project_id, raw):
    saved, links, prerequisites = case_notes.delivery(project_id, raw)
    # A syntactically valid receipt can omit a target. Do not call that a complete handoff.
    targets = set(saved['validation'] + saved['final'])
    covered = set()
    for key, row in saved['runs'].items():
        ref, separator, subject = key.partition('#')
        benchmark = ref.startswith('benchmarks/')
        if (ref not in targets or benchmark != bool(separator) or (benchmark and not documents.is_name(subject))
                or not all(documents.is_name(name) for name in row['files'])):
            raise ProjectError('Check the receipt targets and output names.', 'invalid')
        covered.add(ref)
    if targets != covered:
        raise ProjectError('Missing target citations.', 'invalid')
    return saved, links, prerequisites, hashlib.sha256(raw).hexdigest()


def describe(saved, digest, *, files=False):
    runs = {key: dict(run=row['run'], commit=row['commit']) for key, row in saved['runs'].items()}
    for ref, match in replay.trial_matches(saved).items():
        runs[ref].update(match)
    result = dict(sha256=digest, validation=saved['validation'], final=saved['final'], runs=runs)
    if files:
        for key, row in runs.items():
            row['files'] = saved['runs'][key]['files']
    return result


def lines(item, *, files=False):
    producers = {}
    for key, row in item['runs'].items():
        producers.setdefault(key.partition('#')[0], []).append((key, row))
    for panel in ('validation', 'final'):
        if not item[panel]:
            yield '  Final · undeclared'
        for ref in item[panel]:
            for key, row in producers[ref]:
                yield f"  {panel.capitalize()} · {key} · run {row['run']}"
                suffix = f" · revision {row['source']}" if 'source' in row else ''
                yield f"    Git {row['commit']}{suffix}"
                if 'trial' in row:
                    yield f"    Trial {row['trial']} · author recorded matching files"
                if files:
                    for name, digest in row['files'].items():
                        yield f"    {name} · SHA-256 {digest}"
