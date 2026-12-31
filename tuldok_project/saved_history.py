"""Recover an older private export's direct input records without executing the project."""
import hashlib
from pathlib import Path

from . import documents, folder, saved_products, snapshot


def _history(path):
    return folder.read_relative(path.parent, path.name, saved_products.LIMIT)


def _match(products, raw):
    records = documents.decode_value(raw)
    if not isinstance(records, list):
        raise ValueError('Use the JSON list saved by tu runs PROJECT --json.')
    by_id = {}
    for row in records:
        key = row.get('id') if isinstance(row, dict) else None
        if not saved_products._hex(key, 32) or key in by_id:
            raise ValueError('Expected a unique full run ID for each history record.')
        by_id[key] = row
    inputs = {}
    for item in products:
        key = item['run_id']
        row = by_id.get(key)
        if item['scratch'] or item['adopted']:
            raise ValueError(f'Run {key} is scratch or adopted and lacks a committed input history.')
        if row and ('scratch' not in row or 'inputs' not in row):
            raise ValueError(f'Run {key} lacks scratch or input records. Use the full tu runs PROJECT --json list.')
        if (not row or row.get('state') != 'succeeded'
                or row.get('scratch') is not False or not isinstance(row.get('inputs'), dict)
                or any(row.get(k) != item[k] for k in ('reference', 'subject', 'commit'))):
            raise ValueError(f'Cannot match committed run {key} to a successful record. Check the original runs list.')
        inputs[key] = row['inputs']
    return inputs


def _check_definitions(project, inventory, inputs):
    # Read each producer at its own revision, even if a later evaluation used the same reference.
    groups, outputs = {}, {}
    for row in inventory['products']:
        groups.setdefault(row['commit'], {}).setdefault(row['reference'], []).append(row)
    for commit, references in groups.items():
        revision = snapshot.ProjectDocuments(project, commit=commit)
        snapshot.require_commit(revision.top, commit, exact=True)
        paths = {folder.PROJECT_FILE: folder.PROJECT_LIMIT}
        paths.update({ref+'.json': folder.DEFINITION_LIMIT for ref in references})
        files = revision.required(paths, {})
        if files is None:
            raise ValueError(f'Restore the project manifest and producer definitions at {commit}.')
        manifest = documents.decode(next(files))
        if documents.schema_problems('project', manifest) or manifest['id'] != inventory['project_id']:
            raise ValueError(f'Invalid project identity at {commit}. Check the Git project and export.')
        for (ref, rows), raw in zip(references.items(), files, strict=True):
            doc = documents.decode(raw)
            kind = documents.KINDS[ref.split('/')[0]]
            if (kind not in ('recipe', 'benchmark', 'dataset', 'step') or doc.get('kind') != kind
                    or not isinstance(doc.get('run'), dict) or documents.schema_problems(kind, doc)):
                raise ValueError(f'Invalid producer definition for {ref} at {commit}.')
            subjects = [entry['name'] for entry in documents.benchmark_subjects(doc)] or ['']
            for row in rows:
                key, subject = row['run_id'], row['subject']
                outputs[key] = set(doc['run'].get('outputs', {}))
                if subjects.count(subject) != 1 or not documents.recorded_inputs(doc, subject, inputs[key]):
                    raise ValueError(f'Run {key} disagrees with the subject or inputs of {ref} at {commit}.')

    for key, edges in inputs.items():
        for edge in edges.values():
            if edge['output'] is not None and edge['output'] not in outputs[edge['run_id']]:
                raise ValueError(f"Run {key} needs an undeclared output from {edge['run_id']}.")


def link(project, directory, history, destination):
    """Publish a fresh v2 copy only after the complete recorded graph and its trees agree."""
    root, path = Path(directory), Path(history)
    checked = {}
    source = saved_products._inventory(root, checked=checked)
    if source['format'] != saved_products.FORMAT:
        raise ValueError('This export already records inputs. Use verify-products --trace instead.')
    original, = checked
    source_digest = hashlib.sha256(original).hexdigest()
    raw = _history(path)
    inputs = _match(source['products'], raw)
    saved_products._check_inputs(source['products'], inputs)
    saved_products._input_chain(dict(source, inputs=inputs), list(inputs))
    _check_definitions(project, source, inputs)

    def recheck():
        saved_products._inventory(root, checked=checked, expect=source_digest)
        if _history(path) != raw:
            raise ValueError('The runs list changed during the copy.')

    rows = [dict(row, directory=root/row['run_id']) for row in source['products']]
    inventory = saved_products._publish(destination, source['project_id'], rows,
                                         [root.resolve(), saved_products._checkout(project)],
                                         inputs=inputs, before_publish=recheck)
    return dict(format='tuldok_linked_runs_v1', source_sha256=source_digest,
                history_sha256=hashlib.sha256(raw).hexdigest(),
                inventory_sha256=hashlib.sha256(saved_products._inventory_bytes(inventory)).hexdigest(),
                inventory=inventory)
