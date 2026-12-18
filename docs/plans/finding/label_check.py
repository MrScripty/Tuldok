"""Use the signed-in Overview after both receipts in digits-labels.bundle have been reproduced."""
import json
import subprocess
import sys


def check(page, folder, shots, cpu, *, phase='matched'):
    from tuldok_project import v1
    assert phase == 'matched'
    page.set_viewport_size({'width': 1440, 'height': 960})
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    region = page.get_by_role('region', name='Research assessment')
    with v1.Project(folder) as project:
        runs = project.call('runs')['runs']
        assert len(runs) == 6 and all(r['state'] == 'succeeded' for r in runs)
        for name, receipt, expected, passed in [
                ('label-controls', 'labels-replay.json', 'met', 1),
                ('overlap-audit', 'audit-replay.json', 'missed', 0)]:
            title = json.loads((folder / 'benchmarks' / (name + '.json')).read_bytes())['title']
            with page.expect_response('**/api/project/assess') as response:
                page.get_by_role('button', name=title, exact=True).press('Enter')
            assert response.value.ok
            desktop = response.value.json()
            path = folder.parent / receipt
            result = project.resume(path.read_text())
            assert result['state'] == 'matched' and result['plan']['counts']['build'] == 0
            assert result['files'][0]['run'] == next(r['id'] for r in runs if r['reference'] == 'benchmarks/' + name)
            cli = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'resume', folder, path, '--json'])
            assert json.loads(cli)['assessments'] == result['assessments'] == [desktop]
            assert desktop == project.call('assess', benchmark=name)
            assert desktop['reproduction'] == 'matched'
            rule, = desktop['objectives']
            assert rule['status'] == expected and rule['passed'] == passed
            region.get_by_text(f'{passed}/1 · {expected}', exact=True).wait_for()
            region.get_by_text('Local measurements match the published statistics', exact=True).wait_for()
            table = page.locator('.bench-all')
            table.get_by_text('Correctly classified eights', exact=True).wait_for()
            print(name, result['files'][0]['run'], expected, table.inner_text())
            if passed:
                row = table.get_by_role('row').filter(has_text='Correctly classified eights')
                cells = row.inner_text().split('\t')
                assert cells[-5:] == ['0', '29', '0', '1', 'held here'], cells
                page.locator('#main').evaluate('el=>el.scrollTop=0')
                page.screenshot(path=shots / 'label-controls.png', animations='disabled')
            page.get_by_role('link', name='Overview', exact=True).press('Enter')
            page.locator('.studies').wait_for()
        assert project.call('runs')['runs'] == runs and not errors, errors
