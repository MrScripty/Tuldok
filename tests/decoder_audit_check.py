"""Independent literal phrase search over the decoder's original training and validation products."""
import hashlib
import json
from pathlib import Path
import sys
import unicodedata


def cross_check(test, manifest, dataset, audit, report):
    import numpy as np

    # Derive boundaries from packed EOS markers instead of inventory sizes.
    pairs = np.fromfile(dataset / 'train.bin', dtype='<u2').reshape(-1, 2)
    source = {}
    for item in json.loads(manifest.read_bytes()):
        if item['split'] == 'train':
            source.setdefault(item['sha256'], item['name'])
    train = {}
    first = 0
    for last in np.flatnonzero(pairs[:, 1] == 257):
        raw = bytes(pairs[first:last, 1].tolist())
        name = source.pop(hashlib.sha256(raw).hexdigest())
        train[name] = raw
        first = last + 1
    test.assertEqual(first, len(pairs))
    test.assertFalse(source)
    with np.load(dataset / 'validation.npz', allow_pickle=False) as panel:
        validation = dict(zip(panel['ids'].tolist(), map(bytes, panel['data']), strict=True))
    test.assertEqual(len(validation), 32)

    records = (audit / 'records.jsonl').read_bytes().splitlines()
    seen, documents = {}, set()
    for line in records:
        row = json.loads(line)
        if row['split'] == 'train':
            documents.add(row['id'])
            test.assertEqual(row['meta']['source'], row['id'])
            test.assertEqual((audit / row['path']).read_bytes(), train[row['id']])
        else:
            case = row['meta']['case']
            test.assertEqual(row['split'], 'validation')
            test.assertEqual(row['meta']['source'], case.split('@')[0])
            test.assertEqual(row['text'].encode(), validation[case])
            seen[row['id']] = case
    test.assertEqual(documents, set(train))
    test.assertEqual(set(seen.values()), set(validation))
    test.assertEqual(len(records), len(train) + len(validation))

    width = report['phrase_words']

    def phrases(raw):
        words = unicodedata.normalize('NFKC', raw.decode()).casefold().split()
        return zip(*(words[i:] for i in range(width)))

    queries = {key: list(phrases(validation[case])) for key, case in seen.items()}
    wanted = {phrase for windows in queries.values() for phrase in windows}
    matches = {}
    count = 0
    for name in sorted(train):
        for phrase in phrases(train[name]):
            count += 1
            if phrase in wanted:
                matches.setdefault(phrase, name)
    expected = []
    for key, windows in sorted(queries.items()):
        witnesses = [matches[p] for p in windows if p in matches]
        if witnesses:
            expected.append(dict(benchmark=key, training_by_reason=dict(phrase=min(witnesses))))
    test.assertEqual(report['examples'], expected)
    test.assertEqual(report['matched'], len(expected))
    test.assertEqual(report['status'], 'overlap' if expected else 'no_match')
    test.assertEqual(report['by_reason'], dict(phrase=len(expected)) if expected else {})
    test.assertFalse(report['truncated'])
    test.assertEqual(report['independence'], 'unknown')
    for side, data, windows in [
        ('training', train, count),
        ('benchmark', validation, sum(map(len, queries.values())))
    ]:
        sizes = [len(unicodedata.normalize('NFKC', raw.decode()).casefold().split()) for raw in data.values()]
        coverage = report[side]
        test.assertEqual(coverage['selected'], len(data))
        test.assertEqual(coverage['records'], len(records))
        test.assertEqual(coverage['with_text'], sum(size > 0 for size in sizes))
        test.assertEqual(coverage['with_phrase'], sum(size >= width for size in sizes))
        test.assertEqual(coverage['file_text_bytes'], sum(map(len, train.values())))
        test.assertEqual(coverage['manifest_bytes'], (audit / 'records.jsonl').stat().st_size)
        test.assertEqual(coverage['phrase_windows'], windows)
    return {seen[row['benchmark']]: row['training_by_reason']['phrase'] for row in expected}


def check_managed_audit(test, root, cli, commit, command):
    from decoder_sensitivity_check import verify
    from tuldok_project import v1

    def products():
        return {p['reference']: p for p in json.loads(cli('products', '--json'))}

    original = products()['datasets/python']
    files = Path(__file__).resolve().parents[1] / 'examples/byte-decoder/audit'
    script = root / 'code/validation_audit.py'
    script.write_bytes((files / script.name).read_bytes())
    definition = root / 'project/datasets/validation-audit.json'
    definition.write_bytes((files / definition.name).read_bytes())
    commit('Audit the packed data.')
    target = 'datasets/validation-audit'
    test.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 1)
    cli('build', target, '--yes')
    audit = products()[target]
    run = audit['run_id']
    inputs = json.loads(cli('run', run, '--json'))['inputs']
    test.assertEqual(inputs, {k: dict(output=k, reference='datasets/python', run_id=original['run_id'])
                              for k in ['train', 'validation']})
    matched = {}
    for width in [5, 3]:
        result = json.loads(cli('contamination', run, run, '--train-split', 'train', '--benchmark-split', 'validation',
                                '--group-by', 'meta.source', '--phrase-words', str(width), '--limit', '32', '--json'))
        direct = v1.contamination(root / 'project', run, run, train_split='train', benchmark_split='validation',
                                  group_by=['meta.source'], phrase_words=width, limit=32)
        test.assertEqual(result, direct)
        test.assertEqual(result['phrase_words'], width)
        found = cross_check(test, root / 'code/manifest.json', Path(original['directory']), Path(audit['directory']), result)
        matched[width] = set(found)
    start = cli('runs', '--json')
    script_path = files.parent / 'sensitivity.py'
    raw = command(sys.executable, script_path, root)
    test.assertEqual(command(sys.executable, script_path, root), raw)
    test.assertEqual(cli('runs', '--json'), start)
    verify(test, json.loads(cli('products', '--json')), json.loads(raw), matched)
    test.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 0)
    with script.open('a') as stream:
        stream.write('\n# Audit-only revision.\n')
    commit('Revise the audit alone.')
    test.assertEqual(json.loads(cli('plan', target, '--json'))['counts']['build'], 1)
    cli('build', target, '--yes')
    current = products()
    test.assertNotEqual(current[target]['run_id'], run)
    test.assertEqual(current['datasets/python']['run_id'], original['run_id'])
    test.assertEqual(json.loads(cli('plan', 'benchmarks/span-validation', '--json'))['counts']['build'], 0)
