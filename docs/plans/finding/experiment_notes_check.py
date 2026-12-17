"""Open the committed Digits or Lab notes in a signed-in owner workspace."""
import json
import subprocess
import sys

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.set_default_timeout(12000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]) if '/api/project/' in req.url else None)
    expected = json.loads(subprocess.check_output(
        [sys.executable, '-B', '-m', 'tuldok_project', 'experiment-notes', folder, '--json']))
    digits = folder.name == 'project'
    assert len(expected['notes']) == (1 if digits else 2)
    assert expected['state'] == 'unchecked' and expected['omitted'] == 0

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def visit(name):
        page.get_by_role('link', name=name, exact=True).press('Enter')

    def load(name):
        with page.expect_response('**/api/project/experiment_notes') as reply:
            button(name).press('Enter')
        assert reply.value.json() == expected
        notes.get_by_text('Author reports · unchecked', exact=True).wait_for()

    notes = page.get_by_role('region', name='Experiment notes', exact=True)
    report = page.get_by_role('region', name='Local receipt check')
    with v1.Project(folder) as client:
        before = client.call('runs')
        page.locator('.ov-row').first.wait_for()
        visit('Train')
        button('Open report').wait_for()
        if digits:
            with page.expect_file_chooser() as chooser:
                button('Open report').press('Enter')
            chooser.value.set_files(folder.parent / 'study.json')
            button('Check validation').press('Enter')
            report.get_by_text('Validation matched', exact=True).wait_for()
            report.get_by_text('Final omitted', exact=True).wait_for()
            original = report.inner_text()
        assert 'experiment_notes' not in calls
        calls.clear()
        page.set_viewport_size({'width': 1366, 'height': 768})
        load('Experiment notes')
        for i, note in enumerate(expected['notes']):
            item = notes.locator('details').nth(i)
            if not item.evaluate('d => d.open'):
                item.locator('summary').press('Enter')
            item.get_by_text(note['path'], exact=False).first.wait_for()
            assert all(target in item.inner_text() for target in note['targets'])
            assert not item.locator('a, img, iframe').count()
        if digits:
            assert all(word in notes.inner_text() for word in
                       ['348/360', '1279', '1409', '1242', 'fe47c80b', '347fe932'])
        notes.evaluate("e => e.scrollIntoView({block:'start'})")
        page.screenshot(path=shots / 'experiment-notes.png', animations='disabled')
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        button('Experiment notes').press('Enter')
        assert not button('Refresh notes').is_visible()
        visit('Overview')
        page.locator('.ov-row').first.wait_for()
        button('Experiment notes').press('Enter')
        button('Refresh notes').wait_for()
        assert notes.locator('details[open]').count() == len(expected['notes'])
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        assert calls.count('experiment_notes') == 1
        load('Refresh notes')
        visit('Train')
        button('Refresh notes').wait_for()
        if digits:
            report.get_by_text('Validation matched', exact=True).wait_for()
            assert report.inner_text() == original
        page.evaluate("window.dispatchEvent(new CustomEvent('tuldok-session'))")
        page.locator('button[aria-expanded=false]').filter(has_text='Experiment notes').wait_for()
        assert not button('Refresh notes').is_visible()
        assert calls.count('experiment_notes') == 2
        assert not set(calls).intersection(('request_build', 'save', 'approve_build', 'resume', 'output_table'))
        assert before == client.call('runs')
    assert not errors, errors
