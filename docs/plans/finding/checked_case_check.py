"""Exercise both signed-in case entry points against the retained equal-duration files."""
import json
import subprocess

from tuldok_project import v1

from coverage_check import check as check_assessment
from overview_replay_check import check as check_receipt


def check(page, folder, shots):
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    check_receipt(page, folder, shots)
    receipt = folder.parent.parent / 'equal-duration-replay.json'
    result = json.loads(subprocess.check_output(['tu', 'resume', folder, receipt, '--include-final', '--json']))
    case = 'n26-m2-a13-64-axial'
    rule = next(o for o in result['assessments'][0]['objectives'] if o['rule']['title'] == 'Time fit within 1%')
    example = next(e for e in rule['examples'] if e['case'] == case)
    query = example['selection']
    file = next(f for f in result['files'] if f['subject'] == 'time' and f['name'] == 'trace')
    assert file['run'] == query['run']
    with open(file['path'], 'rb') as stream:
        source, = [item for item in json.load(stream) if item['case'] == case]
    expected = json.loads(subprocess.check_output(['tu', 'inspect-case', folder, '-', '--json'],
                                                  input=json.dumps(query).encode()))
    with v1.Project(folder) as client:
        assert expected == client.inspect_case(query)
    trace, = expected['trace']
    assert trace == dict(step=64, target=source['target'], prediction=source['prediction'], value=example['value'])
    assert trace['value'] == source[query['metric']] and example['target'] == 0.01
    assert expected['lineage'][0]['commit'] == file['commit']
    print(case, file['run'], trace)

    for number, title in enumerate(('Local receipt check', 'Research assessment')):
        page.set_viewport_size({'width': 1366, 'height': 768})
        if number:
            check_assessment(page, folder, shots)
        card = page.get_by_role('region', name=title)
        misses = card.get_by_text('Inspect 10 of 12 misses', exact=True)
        misses.press('Enter')
        button = misses.locator('..').get_by_role('button', name=case)
        assert calls.count('inspect_cases') == number
        before = {op: calls.count(op) for op in ('resume', 'assess', 'approve_build', 'request_build', 'save')}
        with page.expect_response('**/api/project/inspect_cases') as response:
            button.press('Enter')
        assert response.value.ok and response.value.json() == expected
        detail = card.locator('.checked-case:visible')
        detail.get_by_text('Prediction', exact=True).wait_for()
        assert file['run'] in detail.inner_text() and str(example['value']) in detail.inner_text()
        for key in ('target', 'prediction', 'value'):
            assert detail.locator('td[title="' + str(trace[key]) + '"]').count() == 1
        summary = detail.locator('.trace-source summary')
        summary.press('Enter')
        assert file['commit'] in detail.inner_text()
        summary.press('Space')
        for width, height in ((1366, 768), (480, 852)):
            page.set_viewport_size({'width': width, 'height': height})
            button.evaluate("node => node.scrollIntoView({block:'center'})")
            assert card.evaluate('node => node.scrollWidth <= node.clientWidth')
            page.screenshot(path=shots / f'case-{number}-{width}.png', animations='disabled')
        button.press('Space')
        assert button.evaluate('node => node === document.activeElement')
        assert button.get_attribute('aria-expanded') == 'false' and detail.count() == 0
        button.press('Enter')
        assert detail.is_visible() and calls.count('inspect_cases') == number + 1
        assert all(calls.count(op) == count for op, count in before.items())
        button.press('Enter')
    assert not errors, errors
