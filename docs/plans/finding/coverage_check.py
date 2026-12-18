"""Check the prepared Lab comparison from a signed-in local Overview."""
import json
import subprocess


def check(page, folder, shots):
    receipt = folder.parent.parent / 'equal-duration-replay.json'
    checked = subprocess.run(['tu', 'resume', folder, receipt, '--include-final', '--json'],
                             check=True, stdout=subprocess.PIPE)
    result = json.loads(checked.stdout)
    assert result['coverage'] == dict(validation='matched', final='matched')
    assert result['plan']['counts']['build'] == 0
    report, = result['assessments']
    assert report['reproduction'] == 'matched'
    page.set_default_timeout(30000)
    page.get_by_label('Find a study').fill('equal-duration')
    with page.expect_response('**/api/project/assess') as response:
        page.get_by_role('button', name='Equal duration · directional gains', exact=True).press('Enter')
    assert response.value.ok and response.value.json() == report
    section = page.get_by_role('region', name='Research assessment')
    for line in ['3/32 passed · 29 missed', '20/32 passed · 12 missed', '32/32 passed · 0 missed']:
        section.get_by_text(line, exact=True).first.wait_for()
    examples = section.get_by_text('Inspect 10 of 29 misses', exact=True)
    examples.wait_for()
    section.screenshot(path=shots / 'coverage.png', animations='disabled')
    examples.press('Enter')
    assert examples.locator('..').locator('p').count() == 10
