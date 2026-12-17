"""Compare both quarter-step control maxima with matched rows, the CLI and the signed-in desktop."""
import json
import subprocess

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.set_default_timeout(15000)
    note = folder.parent.parent / 'docs/quarter-step-validation.md'
    args = ['tu', 'resume', folder, note]
    result = json.loads(subprocess.check_output(args + ['--observations', '--json']))
    assert result['receipt_check']['all_files_matched'] and result['plan']['counts']['build'] == 0
    text = subprocess.check_output(args, text=True)
    card = page.get_by_role('region', name='Git handoff')
    card.wait_for()
    page.locator('.ov-row').first.wait_for()
    with page.expect_file_chooser() as dialog:
        card.get_by_role('button', name='Check another receipt').press('Enter')
    dialog.value.set_files(note)
    local = card.get_by_role('group', name='Local receipt', exact=True)
    with page.expect_response('**/api/project/resume') as response:
        local.get_by_role('button', name='Check validation', exact=True).press('Enter')
    assert response.value.json()['assessments'] == result['assessments']
    output = card.get_by_role('region', name='Local receipt check')
    output.get_by_text('Final undeclared', exact=True).wait_for()
    assert len(result['assessments']) == 2 and calls.count('inspect_cases') == 0
    with v1.Project(folder) as client:
        before = client.call('runs')
        assert client.resume(note.read_text())['assessments'] == result['assessments']
        for index, report in enumerate(result['assessments']):
            name = report['benchmark']
            control, = [r for r in report['objectives'] if r['rule']['subject'] == 'discrete']
            assert control['status'] == 'met' and control['examples'] == [] and control['cases'] == 4
            sample = control['limiting_case']
            query = sample['selection']
            source, = [f for f in result['files'] if f['target'] == 'benchmarks/' + name and f['subject'] == 'discrete']
            rows = [r for r in source['values'] if r['metric'] == 'velocity_rel_l2']
            assert len(rows) == 4
            highest = sorted(rows, key=lambda r: (-r['value'], r['case']))[0]
            case, value = highest['case'], highest['value']
            assert sample['kind'] == 'maximum' and sample['case'] == case and sample['value'] == value
            assert sample['target'] == 1e-10 and query['run'] == source['run']
            assert f'maximum  {case}  measured {value}  limit 1e-10' in text
            expected = json.loads(subprocess.check_output(['tu', 'inspect-case', folder, '-', '--json'],
                                                         input=json.dumps(query).encode()))
            assert client.inspect_case(query) == expected
            assert expected['rows'][0]['value'] == value and expected['lineage'][0]['run'] == source['run']
            button = output.get_by_role('button', name=f'Maximum {value} · limit 1e-10 · {case}', exact=True).nth(index)
            assert calls.count('inspect_cases') == index
            with page.expect_response('**/api/project/inspect_cases') as opened:
                button.press('Enter')
            assert opened.value.json() == expected
            detail = output.locator('.checked-case:visible')
            detail.get_by_text(source['run'], exact=False).first.wait_for()
            assert name in detail.inner_text() and str(value) in detail.inner_text()
            assert 'A prediction trace is optional' in detail.inner_text()
            source_label = detail.get_by_text('Code, settings and inputs · 1 run', exact=True)
            source_label.press('Enter')
            assert source['commit'] in detail.inner_text()
            source_label.press('Space')
            page.set_viewport_size({'width': [1366, 480][index], 'height': [768, 852][index]})
            button.evaluate("node => node.scrollIntoView({block:'center'})")
            assert card.evaluate('node => node.scrollWidth <= node.clientWidth')
            page.screenshot(path=shots / f'control-{index}.png', animations='disabled')
            button.press('Space')
            assert not detail.count() and button.evaluate('node => node === document.activeElement')
            button.press('Enter')
            assert detail.is_visible() and calls.count('inspect_cases') == index + 1
            button.press('Enter')
            print(name, case, value, source['run'])
        assert before == client.call('runs')
    assert calls.count('resume') == 1
    assert not set(calls).intersection(('assess', 'save', 'request_build', 'approve_build'))
    assert not errors, errors
