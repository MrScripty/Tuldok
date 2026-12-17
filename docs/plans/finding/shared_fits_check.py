"""Check the local training history against the Lab run listing independently of the receipt traversal."""
import json
import subprocess

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.set_default_timeout(15000)
    root = folder.parent.parent
    card = page.get_by_role('region', name='Git handoff')
    card.wait_for()
    page.locator('.ov-row').first.wait_for()
    with v1.Project(folder) as client:
        before = client.call('runs')
        runs = {r['id']: r for r in before['runs']}
        assert len(runs) == 19
        for final, panels, rows, label, path in (
                (True, 3, 360, 'HANDOFF.md', root / 'HANDOFF.md'),
                (False, 2, 72, 'Local receipt', root / 'docs/quarter-step-validation.md')):
            args = ['tu', 'resume', folder, path] + (['--include-final'] if final else [])
            result = json.loads(subprocess.check_output([*args, '--json']))
            inputs = result['shared_inputs']
            assert client.resume(path.read_text(), include_final=final)['shared_inputs'] == inputs
            assert result['receipt_check']['matched_observation_rows'] == rows
            assert result['plan']['counts']['build'] == 0 and result['receipt_check']['all_files_matched']
            expected = {}
            controls = set()
            for file in result['files']:
                producer = file['run']
                row = runs[producer]
                assert row['reference'] == file['target'] and row['subject'] == file['subject']
                if row['subject'] == 'discrete':
                    assert not row['inputs']
                    controls.add(producer)
                    continue
                fit = row['inputs']['{recipe}']['run_id']
                bank = runs[fit]['inputs']['data']['run_id']
                recorder = runs[bank]['inputs']['solver']['run_id']
                for depth, source in enumerate((fit, bank, recorder), 1):
                    expected.setdefault(source, {})[producer] = depth
            assert len(controls) == panels and set(inputs['without_inputs']) == controls
            assert sorted(map(len, expected.values())) == [panels, panels, panels * 2, panels * 2]
            assert inputs['state'] == 'shared' and len(inputs['shared']) == 4
            assert {s['run']: {c['run']: c['depth'] for c in s['consumers']} for s in inputs['shared']} == expected
            text = subprocess.check_output(args, text=True)
            if not final:
                with page.expect_file_chooser() as dialog:
                    card.get_by_role('button', name='Check another receipt').press('Enter')
                dialog.value.set_files(path)
            source = card.get_by_role('group', name=label, exact=True)
            action = 'Check validation and final' if final else 'Check validation'
            with page.expect_response('**/api/project/resume') as response:
                source.get_by_role('button', name=action, exact=True).press('Enter')
            assert response.value.json()['shared_inputs'] == inputs
            output = card.get_by_role('region', name=label + ' check')
            open_inputs = output.get_by_text('Inspect 4 shared input runs', exact=True)
            open_inputs.press('Enter')
            body = output.locator('.shared-runs')
            for entry in inputs['shared']:
                key = entry['run']
                assert entry['reference'] == runs[key]['reference'] and key in text
                group = body.locator('section').filter(has_text=key).inner_text()
                assert entry['reference'] in group
                for producer, depth in expected[key].items():
                    row = runs[producer]
                    distance = 'Direct input' if depth == 1 else f'{depth} steps upstream'
                    assert ' · '.join((row['reference'], row['subject'], distance)) in group
            empty = body.locator('section').filter(has_text='No recorded input runs').inner_text()
            assert empty.count(' · discrete') == panels
            if not final:
                for width, height in [(1366, 768), (480, 852)]:
                    page.set_viewport_size({'width': width, 'height': height})
                    body.evaluate("el => el.scrollIntoView({block:'start'})")
                    assert card.evaluate('n => n.scrollWidth <= n.clientWidth')
                    page.screenshot(path=shots / f'inputs-{width}.png', animations='disabled')
            open_inputs.press('Space')
            assert not body.locator('section').first.is_visible()
            print(label, rows, sorted(expected))
        assert before == client.call('runs')
    assert calls.count('resume') == 2
    assert not set(calls).intersection(('inspect_cases', 'assess', 'save', 'request_build', 'approve_build'))
    assert not errors, errors
