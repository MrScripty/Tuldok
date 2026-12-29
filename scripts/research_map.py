"""Build a private, offline guide to selected Tuldok projects and follow-up studies."""
import argparse
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

from tuldok_project import documents, saved_products


def _file(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f'Expected a file inside the collection: {relative}')
    return path


def _recipes(root, project, fields):
    manifest = documents.decode((project / 'tuldok.json').read_bytes())
    if documents.schema_problems('project', manifest) or not (project / 'recipes').is_dir():
        raise ValueError(f'Invalid project at {project}')
    rows = []
    for path in sorted((project / 'recipes').glob('*.json')):
        raw = _file(project, path.relative_to(project)).read_bytes()
        doc = documents.decode(raw)
        if not documents.is_name(path.stem) or doc.get('kind') != 'recipe' or documents.schema_problems('recipe', doc):
            raise ValueError(f'Invalid recipe at {path}')
        run = doc.get('run', {})
        links = {}
        if parent := doc.get('derived_from'):
            links[parent] = ['Design']
        for key, source in run.get('inputs', {}).items():
            ref = source if isinstance(source, str) else source['from']
            if ref.startswith('recipes/'):
                links.setdefault(ref, []).append(f'Input · {key}')
        settings = run.get('settings')
        values = {}
        if isinstance(settings, dict):
            for key, label in fields.items():
                if key in settings:
                    values[label] = settings[key]
        seed = settings.get('seed') if isinstance(settings, dict) else None
        rows.append(dict(id='recipes/' + path.stem, title=doc['title'], links=links,
                         seed=seed if type(seed) is int else None, fields=values, source=str(path.relative_to(root)),
                         sha256=hashlib.sha256(raw).hexdigest()))
    if not rows:
        raise ValueError(f'No recipe definitions at {project}')
    return manifest['id'], rows


def _check_links(nodes):
    index = {row['id']: row for row in nodes}
    if len(index) != len(nodes):
        raise ValueError('Duplicate map entry.')
    for node in nodes:
        if not isinstance(node['id'], str) or not node['id'] or not isinstance(node['title'], str):
            raise ValueError('Use a nonempty ID and a title per entry.')
        if not node['links'].keys() <= index.keys():
            raise ValueError(f"Missing map parent of {node['id']}")
    TopologicalSorter({key: row['links'] for key, row in index.items()}).prepare()


def _imports(root, studies, target, evidence):
    """Follow only completed imports backed by both local saved inventories."""
    source = studies.get(evidence['study'])
    if not source or source is target or 'project' not in source or 'project' not in target:
        raise ValueError('Choose distinct source and destination project entries.')
    parents = {m['id'] for m in source['models']}
    models = {m['id']: m for m in target['models']}
    receipt = documents.decode(_file(root, evidence['receipt']).read_bytes())
    entries = [row for row in receipt['entries'] if row['action'] == 'adopt']
    if not entries:
        raise ValueError('Expected a completed saved-product adoption.')
    for row in entries:
        saved = row.get('saved_product', {})
        if (not saved.get('reference', '').startswith('recipes/') or saved['reference'] not in parents
                or not row['reference'].startswith('recipes/') or row['reference'] not in models
                or not row.get('run_id') or not row['files']):
            raise ValueError('Expected completed recipe imports with both models in the map.')

    def check(key, project, requests):
        folder = _file(root, Path(evidence[key]) / saved_products.MANIFEST).parent
        result = saved_products.verify_files(folder, requests)
        if result['project_id'] != project:
            raise ValueError('Saved products belong to another project.')
        return {item['run_id']: item for item in result['products']}

    originals = check('source_products', source['project'], [
        (row['saved_product']['run_id'], f['saved_path']) for row in entries for f in row['files']])
    copies = check('products', target['project'], [
        (row['run_id'], f['path']) for row in entries for f in row['files']])
    for row in entries:
        saved = row['saved_product']
        original = originals.get(saved['run_id'])
        copy = copies.get(row['run_id'])
        model = models[row['reference']]
        if (not original or not copy or not copy['adopted'] or copy['reference'] != model['id']
                or 'origin' in model or len({f['path'] for f in row['files']}) != len(row['files'])):
            raise ValueError('Ambiguous or mismatched import identity.')
        expected = {k: original[k] for k in saved_products.FIELDS}
        if saved != dict(expected, project_id=source['project']):
            raise ValueError('Source identity differs from the adoption receipt.')
        for item in row['files']:
            if not (original['files'][item['saved_path']] == item['saved_sha256'] == copy['files'][item['path']]):
                raise ValueError('File digests disagree with the adoption receipt.')
        model['origin'] = dict(saved, study=source['id'], import_run_id=row['run_id'], file_count=len(row['files']))


def collect(root, entries):
    """Read only listed projects. Keep names local to each project and revision."""
    root = root.resolve()
    studies = []
    for item in entries:
        report = _file(root, item['report'])
        if report.suffix.lower() not in ('.html', '.md', '.txt', '.csv', '.json'):
            raise ValueError('Link a local report or evidence file.')
        row = dict(id=item['id'], title=item['title'], report=quote(report.relative_to(root).as_posix()),
                   links={item['follows']: ['Follow-up']} if item.get('follows') else {}, models=[])
        if 'project' in item:
            project = _file(root, Path(item['project']) / 'tuldok.json').parent
            row['project'], row['models'] = _recipes(root, project, item.get('fields', {}))
            row['revision'] = item['revision']
        for checkpoint in item.get('checkpoints', []):
            if not checkpoint['id'] or checkpoint['id'].startswith('recipes/'):
                raise ValueError('Give checkpoints a distinct name outside recipes/.')
            source = _file(root, checkpoint['path'])
            with source.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if digest != checkpoint['sha256']:
                raise ValueError(f'Changed checkpoint: {source.name}')
            links = {checkpoint['parent']: ['Checkpoint']} if checkpoint.get('parent') else {}
            row['models'].append(dict(id=checkpoint['id'], title=checkpoint['title'], links=links,
                                      source=str(source.relative_to(root)), sha256=digest))
        _check_links(row['models'])
        studies.append(row)
    if not studies:
        raise ValueError('Choose at least one study.')
    _check_links(studies)
    index = {s['id']: s for s in studies}
    for item in entries:
        for evidence in item.get('imports', []):
            _imports(root, index, index[item['id']], evidence)
    return studies


def render(studies):
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf-8')
    data = json.dumps(studies, allow_nan=False, separators=(',', ':')).replace('<', '\\u003c')
    return template.replace('<!--studies-->', data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    studies = collect(args.output.resolve().parent, json.loads(args.manifest.read_bytes()))
    page = render(studies)
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(page)
