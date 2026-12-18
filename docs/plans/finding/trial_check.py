"""Reproduce each historical author's validation command in a disposable checkout at 3c37ebb."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from tuldok_project import v1


AUTHORS = {'01685c6': 'validation', '09ab6ac': 'variant', '20b8163': 'validation'}


def git(*args):
    return subprocess.check_output(['git', *args])


def original(tip, name):
    return git('show', tip + ':' + name)


def trial(tip, target):
    run = json.loads(original(tip, 'project/' + target + '.json'))['run']
    name = target.split('/')[1]
    command = run['command']
    assert command[:2] == ['python', 'digits.py']
    assert command[2:] in (['{output}'], ['{output}', '--five'], [name, '{output}'])
    outputs = {key: value['path'] for key, value in run['outputs'].items()}

    def approve(review):
        assert review['plan']['counts']['build'] == 1 and review['target'] == target
        assert review['scratch'] and review['variables'] == ['DATA'] and review['seconds'] == 60
        assert review['sources'] == ['digits.py'] and review['packages'] == {'numpy': '2.5.4'}
        print('Approve', target, command, flush=True)
        return True

    setup = dict(interpreter=os.environ['CPU'], use=['numpy']) if name == 'baseline' else {}
    result = v1.trial('project', name, command, outputs=outputs, confirm=approve,
                      extra_env={'DATA': os.environ['DATA']}, **setup)
    assert result['state'] == 'succeeded', result['problem']
    assert json.loads(Path('project', target + '.json').read_bytes())['run'] == run
    return result


def manual_paths(session, trials):
    # Before check-trials, compare the outputs directly using the public product paths.
    products = {p['reference']: p for p in session.call('products')['products']}
    pairs = 0
    for ref, trial in trials.items():
        current = products[ref]
        assert current['outputs'].keys() == trial['outputs'].keys()
        for key, path in trial['outputs'].items():
            other = Path(current['directory'], current['outputs'][key]['path'])
            assert Path(path).read_bytes() == other.read_bytes()
            pairs += 1
    return pairs


def exercise(tip, route):
    assert __debug__ and route in ('before', 'after', 'prepare')
    assert Path.cwd() == Path(os.environ['D'], 'work')
    assert git('rev-parse', '--short=7', 'HEAD').strip() == b'3c37ebb'
    assert not git('status', '--porcelain') and not Path('project').exists()
    expected = json.loads(original(tip, 'HANDOFF.md').split(b'```tuldok-replay-v1')[1].split(b'```')[0])
    selected, control = 'steps/' + AUTHORS[tip], 'steps/baseline'
    assert set(expected['validation']) == {control, selected}
    for path in ('digits.py', 'test_digits.py'):
        Path(path).write_bytes(original(tip, path))
    subprocess.run([os.environ['CPU'], '-B', '-m', 'unittest'], check=True, timeout=60, stdout=subprocess.DEVNULL)
    trials = {ref: trial(tip, ref) for ref in (control, selected)}
    for ref, item in trials.items():
        assert {k: sha256(Path(p).read_bytes()).hexdigest() for k, p in item['outputs'].items()} == expected['runs'][ref]['files']
    git('add', 'digits.py', 'test_digits.py', 'project')
    git('commit', '-qm', 'Freeze the two unchanged validation commands for a reproduction')
    ids = [trials[ref]['run'] for ref in (selected, control)]
    print('Selected and control', *ids, flush=True)
    if route == 'prepare':
        return
    # These are the two reviewed commands above, now run from the Git snapshot.
    if route == 'before':
        cli = ['build', 'project', selected, control, '--recover']
    else:
        cli = ['check-trials', 'project', ids[0], '--control', ids[1], '--build']
    completed = subprocess.run(['tu', *cli, '--env', 'DATA=' + os.environ['DATA']], text=True,
                               input='y\n', capture_output=True, timeout=180)
    assert completed.returncode == 0, (completed.stderr, completed.stdout[-600:])
    with v1.Project('project') as session:
        if route == 'before':
            print('Manual path pairs', manual_paths(session, trials))
            receipt = session.evidence([selected, control])
        else:
            assert 'File comparison matched' in completed.stdout
            checked = session.check_trials(ids[0], control=ids[1])
            assert checked['state'] == 'matched' and not checked['plan']['counts']['build']
            receipt = checked['receipt']
            print('Compared by the project', len(checked['files']))
            # Independent verification of both paths, outside the workflow counts.
            assert receipt == session.evidence([selected, control])
            assert manual_paths(session, trials) == len(checked['files'])
        for ref in trials:
            assert receipt['runs'][ref]['files'] == expected['runs'][ref]['files']
        runs = session.call('runs')['runs']
        assert len(runs) == 4 and set(ids) <= {r['id'] for r in runs}
        assert len({r['id'] for r in runs if r['scratch']}) == 2
        assert not git('status', '--porcelain')
        assert not receipt['final'] and session.resume(receipt)['plan']['counts']['build'] == 0
        print('Rebuilt', [row['run'] for row in receipt['runs'].values()], flush=True)


def browser_check(page, folder, shots):
    """Only for the trusted disposable 20b8163 checkout prepared by exercise()."""
    assert folder == Path(os.environ['D'], 'work/project')
    assert subprocess.check_output(['git', 'rev-parse', '--short=7', 'HEAD~1'], cwd=folder).strip() == b'3c37ebb'
    assert (folder.parent / 'digits.py').read_bytes() == subprocess.check_output(
        ['git', 'show', '20b8163:digits.py'], cwd=folder)
    with v1.Project(folder) as client:
        rows = client.call('runs')['runs']
        assert len(rows) == 2 and all(r['scratch'] for r in rows)
        ids = {r['reference']: r['id'] for r in rows}
    selected, control = ids['steps/validation'], ids['steps/baseline']
    page.set_default_timeout(15000)
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/')[-1]))
    aside = page.locator('#aside')
    table = page.get_by_role('table', name='Paired predictions')

    def press(name, root=page):
        root.get_by_role('button', name=name, exact=True).press('Enter')

    def act(op, name, root=page):
        with page.expect_response(lambda r: r.url.endswith('/api/project/' + op)) as response:
            press(name, root)
        assert response.value.ok, response.value.text()[:300]
        return response.value.json()

    def same_case():
        page.get_by_text('1–1 of 1', exact=True).first.wait_for()
        assert table.locator('tbody td').all_inner_texts() == ['1279', '8', '8', '1', 'regressed']

    page.get_by_role('link', name='Train', exact=True).click()
    page.locator('button.row.run[data-run="'+selected+'"]').click()
    press('Inspect CSV · cases')
    for label, value in [('Baseline output', 'steps/baseline · cases · ' + control[:8]), ('Case ID', 'case'),
                         ('Reference', 'label'), ('Selected prediction', 'five'), ('Baseline prediction', 'centroid')]:
        page.get_by_label(label, exact=True).select_option(label=value)
    press('Compare predictions')
    table.wait_for()
    search = page.get_by_label('Exact case ID')
    search.fill('1279')
    search.press('Enter')
    same_case()
    assert 'check_trials' not in calls
    held = []
    pattern = '**/api/project/check_trials'
    page.route(pattern, lambda route: held.append((route, route.fetch())))
    press('Check comparison against Git')
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(100)
    (route, response), = held
    page.go_back()
    same_case()
    route.fulfill(response=response)
    page.unroute(pattern)
    page.wait_for_function('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
    same_case()
    pending = act('check_trials', 'Check comparison against Git')
    assert pending['state'] == 'needs-build' and pending['plan']['counts']['build'] == 2
    assert all(t['variables'] == ['DATA'] for t in pending['trials'])
    press('Review trial rebuild')
    aside.locator('.plan-view').wait_for()
    request = act('request_build', 'Save for approval', aside)
    assert request['targets'] == pending['validation'] and not request['scratch']
    press('Decline', aside)
    aside.get_by_label('Reason (optional)').fill('Check the local archive first.')
    declined = act('decline_build', 'Confirm', aside)
    assert declined['state'] == 'declined'
    again = act('check_trials', 'Return to case and check evidence', aside)
    assert again['plan']['review'] == pending['plan']['review']
    with v1.Project(folder) as client:
        assert len(client.call('runs')['runs']) == 2
    command = [sys.executable, '-B', '-m', 'tuldok_project', 'check-trials', str(folder), selected, '--control', control]
    done = subprocess.run([*command, '--build', '--env', 'DATA=' + os.environ['DATA']], input='y\n',
                          text=True, capture_output=True, timeout=180)
    assert done.returncode == 0, done.stderr[-400:]
    matched = act('check_trials', 'Check trials again')
    assert matched['state'] == 'matched' and len(matched['files']) == 4
    assert json.loads(subprocess.check_output([*command, '--json']))['receipt'] == matched['receipt']
    panel = page.get_by_role('region', name='Trial comparison')
    panel.get_by_text('All named files match the original runs.').wait_for()
    assert panel.locator('.trial-file').count() == 4
    page.get_by_text('4 runs on this machine', exact=True).wait_for(timeout=30000)
    assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
    page.locator('#main').evaluate('el=>el.scrollTop=0')
    page.screenshot(path=shots / 'trial-match.png', animations='disabled')
    disclosure = panel.get_by_text('File evidence', exact=True)
    disclosure.press('Enter')
    for file in matched['files']:
        assert file['original']['run'] in panel.inner_text() and file['run'] in panel.inner_text()
        assert file['sha256'] in panel.inner_text() and file['commit'] in panel.inner_text()
        assert file['path'] not in panel.inner_text() and file['original']['path'] not in panel.inner_text()
    assert 'File bytes' in panel.inner_text()
    assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
    page.set_viewport_size({'width': 480, 'height': 780})
    assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
    page.set_viewport_size({'width': 1366, 'height': 768})
    disclosure.scroll_into_view_if_needed()
    page.screenshot(path=shots / 'file-evidence.png', animations='disabled')
    disclosure.press('Enter')
    press('Inspect committed predictions')
    same_case()
    page.get_by_role('button', name='Preview validation note').wait_for()
    for entry in matched['receipt']['runs'].values():
        assert entry['run'][:8] in page.locator('#main').inner_text()
    assert not errors, errors
    assert calls.count('check_trials') == 4
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=folder)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for these checks.')
    exercise(*sys.argv[1:])
