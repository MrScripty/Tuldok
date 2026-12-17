"""Read one portable comparison without consulting the workspace or claiming verification."""
import hashlib

from . import case_notes, replay


def read(project_id, raw):
    saved, links, prerequisites = case_notes.delivery(project_id, raw)
    replay.validate_citations(saved)
    return saved, links, prerequisites, hashlib.sha256(raw).hexdigest()


def describe(saved, digest, *, files=False):
    runs = {key: dict(run=row['run'], commit=row['commit']) for key, row in saved['runs'].items()}
    for ref, match in replay.trial_matches(saved).items():
        runs[ref].update(match)
    result = dict(sha256=digest, validation=saved['validation'], final=saved['final'], runs=runs)
    if 'counts' in saved:
        result['counts'] = saved['counts']
    if files:
        for key, row in runs.items():
            row['files'] = saved['runs'][key]['files']
    return result


def count_line(item):
    return (f"{item['benchmark']}#{item['subject']} · {item['metric']} > {item['above']} · "
            f"recorded {item['count']}/{item['cases']}")


def lines(item, *, files=False):
    for count in item.get('counts', ()):
        yield '  Unchecked count · ' + count_line(count)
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
