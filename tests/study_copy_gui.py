"""Desktop copy regression. Use a new private profile and output directory."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from research_workspace_gui import Desktop, assert_same_controls


def commit(repo, message, *paths):
    def git(*args):
        subprocess.run(['git', '-c', 'user.name=Study fixture', '-c', 'user.email=study@example.invalid',
                        *args], cwd=repo, check=True)
    git('add', '--', *paths)
    git('commit', '-qm', message)


def fixture(repo):
    fixtures = Path(__file__).parent / 'fixtures' / 'tuldok_project'
    shutil.copytree(fixtures / 'buildable', repo)
    shutil.copyfile(fixtures / 'score_controls.py', repo / 'code/score.py')
    source = repo / 'project/benchmarks/score.json'
    doc = json.loads(source.read_text())
    doc['assessment'] = {
        'objectives': [dict(title='Tiny error', subject='zero', metric='error', at_most=1)],
        'tolerances': {'error': dict(absolute=1e-12, relative=1e-9)}}
    doc['run']['settings'] = dict(seed=9007199254740993, temperature=1.0)
    doc['run']['command'].extend(['--settings', '{settings}', '--benchmark', 'score'])
    doc['run']['outputs']['controls'] = dict(path='controls.json', role='report')
    doc['subjects'][0]['argument'] = ''
    doc['subjects'][1]['argument'] = 'first\nsecond'
    source.write_text(json.dumps(doc, indent=2) + '\n')
    subprocess.run(['git', 'init', '-q'], cwd=repo, check=True)
    commit(repo, 'Declare controls before copying', '.')
    return source


def make_copies(manifest, out):
    desktop = Desktop(manifest, out)
    try:
        with desktop.browser(1366, 768) as app:
            app.find('score')
            app.tap('Branch study')
            app.keep_copy()
            app.find('score')
            app.tap('Branch study')
            app.key('variant:name').fill('recheck')
            # Adding and removing a row redraws the subject fields.
            app.tap('Add subject')
            app.tap('Remove subject 3')
            app.aside.locator('.variant-list').first.locator('summary').first.click()
            assert app.key('subject:0:whenBlank').input_value() == 'empty'
            app.shot('explicit-empty')
            app.aside.locator('.variant-list').first.locator('summary').nth(1).click()
            argument = app.key('subject:1:argument')
            assert argument.input_value() == 'first\nsecond'
            argument.scroll_into_view_if_needed()
            app.shot('multiline')
            # The fixture writes a literal benchmark ID. Change only that token.
            command = app.key('variant:command')
            assert command.input_value().endswith('\nscore')
            command.fill(command.input_value().removesuffix('score') + 'recheck')
            app.tap('Keep new study')
            app.aside.locator('.save-scope').wait_for()
            app.tap('Save', app.aside.get_by_role('button', name='Save', exact=True))
            app.aside.get_by_text('Open study', exact=True).wait_for()
    finally:
        desktop.close()


def run_studies(manifest, out):
    desktop = Desktop(manifest, out)
    try:
        with desktop.browser(1366, 768) as app:
            for name in ('score', 'recheck'):
                app.find(name)
                if '1 to set up' in app.plan(name):
                    app.connect(name)
                app.build(name)
                app.tap('Inspect current benchmark')
                app.assessment.wait_for()
                app.record(name + '-criteria', app.assessment)
            document_result(app)
    finally:
        desktop.close()


def document_result(app):
    # A later form edit must not round a copied setting when rewriting the definition.
    app.tap('Edit study')
    app.tap('Document findings')
    app.key('finding:benchmarks/recheck:text').fill('Compared each error with its matching original case.')
    app.tap('Update description')
    app.tap('Keep', app.aside.get_by_role('button', name='Keep', exact=True))
    app.aside.locator('.save-scope').wait_for()
    app.tap('Save', app.aside.get_by_role('button', name='Save', exact=True))
    app.aside.get_by_text('Open study', exact=True).wait_for()


def verify_saved(source, documented=False):
    original = json.loads(source.read_bytes())
    for name in ('copy-check', 'recheck'):
        doc = json.loads(source.with_name(name + '.json').read_bytes())
        if name == 'recheck':
            if documented:
                assert doc['description'].startswith('Compared each error')
            assert doc['run']['command'][-1] == name
            doc['run']['command'][-1] = 'score'
        assert_same_controls(original, doc)


def verify(source, products, out):
    # Inspect the files emitted by the evaluator independently of the GUI summaries.
    original = json.loads(source.read_text())
    measured, inputs = {}, {}
    for path in products.glob('*/output/values.json'):
        result = json.loads(path.read_text())
        name, subject = result['benchmark'], result['subject']
        control = json.loads(path.with_name('controls.json').read_text())
        assert subject not in inputs.setdefault(name, {})
        inputs[name][subject] = control
        for row in result['values']:
            if row['metric'] == 'error':
                key = subject + '/' + row['case']
                assert key not in measured.setdefault(name, {})
                measured[name][key] = row['value']
    assert measured.keys() == {'score', 'recheck'}
    assert len(measured['score']) == 12 and measured['score'].keys() == measured['recheck'].keys()
    changes = [k for k, value in measured['score'].items() if measured['recheck'][k] != value]
    receipt = dict(controls=inputs, errors=measured, changed=changes)
    (out / 'comparison.json').write_text(json.dumps(receipt, indent=2, sort_keys=True))
    print('Changed errors', len(changes), 'of 12')
    expected = {s['name']: dict(argument=s['argument'], settings=original['run']['settings'])
                for s in original['subjects']}
    for actual in inputs.values():
        assert json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True), actual
    assert not changes, changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    if not __debug__ or os.getenv('TULDOK_TEST_DESKTOP') != '1' or not all(
            os.getenv(k) for k in ('TULDOK_DATABASE_URL', 'TULDOK_PROJECT_HOME', 'BROWSER_BIN')):
        parser.error('Use disposable desktop settings, a private database and product store, and debug assertions.')
    os.environ['CPU'] = sys.executable
    out = args.out.absolute()
    out.mkdir()
    repo = out / 'fixture'
    source = fixture(repo)
    original = source.read_bytes()
    manifest = repo / 'project/tuldok.json'
    products = Path(os.environ['TULDOK_PROJECT_HOME']) / json.loads(manifest.read_text())['id'] / 'runs'
    assert not products.exists(), 'Use a fresh profile.'
    make_copies(manifest, out)
    assert original == source.read_bytes()
    verify_saved(source)
    commit(repo, 'Keep a copy and a runnable copy', 'project/benchmarks/copy-check.json', 'project/benchmarks/recheck.json')
    run_studies(manifest, out)
    assert original == source.read_bytes()
    verify(source, products, out)
    verify_saved(source, documented=True)
    print('Verified both saved copies, criteria, effective arguments, exact settings and all 12 errors.')


if __name__ == '__main__':
    main()
