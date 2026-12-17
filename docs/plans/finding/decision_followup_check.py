"""Verify the current recommendation and separate checks in a rebuilt Digits delivery."""
import json
import subprocess
import sys

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda r: calls.append(r.url.split('/')[-1]) if '/api/project/' in r.url else None)
    page.set_default_timeout(8500)
    cli = [sys.executable, '-B', '-m', 'tuldok_project', 'saved-case', str(folder)]
    summary = subprocess.check_output([*cli, '--summary'], text=True)
    note = v1.read_decision(folder)['decision']
    report, = note['followups']
    original = note['selection']['next_experiment']
    assert 'Next question · ' + json.dumps(report['next_experiment']) in summary
    assert 'Original proposal · ' + json.dumps(original) in summary

    def press(name):
        page.get_by_role('button', name=name, exact=True).press('Enter')

    def inspect(label, **selection):
        with page.expect_response(lambda r: r.url.endswith('/api/project/saved_case')
                                  and 'check' in r.request.post_data_json) as response:
            press(label)
        result = response.value.json()
        assert result == client.saved_case(check=note['checksum'], **selection)
        return result['decision']

    with v1.Project(folder) as client:
        runs = client.call('runs')
        assert len(runs['runs']) == 4
        panel = page.get_by_role('region', name='Saved validation decision')
        panel.get_by_text(report['outcome'], exact=True).wait_for()
        for text in ['Next question', report['next_experiment'], 'Original proposal', original]:
            assert text in panel.inner_text()
        assert panel.get_by_role('button', name='Check study · ').count() == 2
        for width in (480, 1366):
            page.set_viewport_size({'width': width, 'height': 850})
            assert panel.evaluate('e => e.scrollWidth <= e.clientWidth')
        panel.screenshot(path=shots / 'current-question.png', animations='disabled')
        result = inspect('Check follow-up 1', followup=1)
        assert result['state'] == 'unchecked' and 'page' not in result
        comparison = result['comparison']
        assert comparison['state'] == 'matched' and comparison['plan']['counts']['build'] == 0
        assert comparison['coverage']['final'] == 'undeclared'
        assert comparison['citation']['path'] == report['comparison']['path']
        study, = (folder / 'notes').glob('exp_repeated*.md')
        assert comparison['plan']['prerequisites'] == {'DATA': 'file'}
        assert comparison == dict(client.resume(study.read_text()), citation=comparison['citation'])
        file, = comparison['files']
        assert file['run'] != file['original']['run']
        assert result == json.loads(subprocess.check_output(
            [*cli, '--check', note['checksum'], '--followup', '1']))['decision']
        page.get_by_role('region', name='Follow-up comparison').wait_for()
        press('Back to case history')
        result = inspect('Check local evidence')
        assert result['state'] == 'matched' and result['page']['rows'] == [['1242', '1', '1', '2', 'regressed']]
        assert result['selection']['studies'] == note['selection']['studies']
        assert not set(calls).intersection(('request_build', 'approve_build', 'save', 'resume', 'output_table'))
        assert client.call('runs') == runs and not errors, errors
