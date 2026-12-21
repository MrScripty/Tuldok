"""Check a trusted digits-audit bundle on a fresh private desktop with the pinned local archive."""
import json
import subprocess
import sys


def check(page, folder, shots, cpu, *, phase='approve'):
    from tuldok_project import v1
    name = 'overlap-audit'
    ref = 'benchmarks/' + name
    title = 'Do at most 5% of control pairs share two or more neighbors?'
    jobs = ['steps/data', 'steps/baseline', 'steps/validation', 'steps/overlap', ref]
    receipt = folder.parent / 'audit-replay.json'
    page.set_default_timeout(20000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    aside = page.locator('#aside')
    assessment = page.get_by_role('region', name='Research assessment')

    def cli(command, *args, code=0):
        result = subprocess.run([sys.executable, '-B', '-m', 'tuldok_project', command, folder, *args, '--json'],
                                text=True, capture_output=True)
        assert result.returncode == code, (result.stdout[:300], result.stderr[:300])
        return json.loads(result.stdout)

    def press(label, root=page):
        root.get_by_role('button', name=label, exact=True).press('Enter')

    def act(operation, label, root=aside):
        with page.expect_response('**/api/project/' + operation) as response:
            press(label, root)
        assert response.value.ok, response.value.text()[:300]
        return response.value.json()

    def overview():
        page.get_by_role('link', name='Overview', exact=True).press('Enter')
        page.locator('.studies').wait_for()

    def screenshot(name):
        page.screenshot(path=shots / (name + '.png'), animations='disabled')

    def review(plan):
        aside.locator('.plan-view').wait_for()
        assert plan['targets'] == [ref] and plan['review'] == project.plan(ref)['review']
        assert plan['counts']['build'] == plan['disk_unknown'] == 5
        steps = plan['steps']
        assert [s['reference'] for s in steps] == ['environments/cpu', *jobs]
        assert steps[-1]['inputs'] == dict(archive=dict(reference='steps/data', output='archive'),
                                         counts=dict(reference='steps/overlap', output='counts'))
        text = aside.inner_text()
        assert 'No step declares disk requirements.' in text and 'Time declared for 5 of 5 steps · 5 min.' in text
        for step in steps[1:]:
            assert json.dumps(step['command'], separators=(',', ':')) in text
            assert step['resources']['wall_hours'] * 3600 == 60 and step['resources']['cpu_threads'] == 1
        assert not aside.get_by_role('checkbox').is_checked()

    def save():
        request = act('request_build', 'Save for approval')
        assert request['state'] == 'awaiting-approval' and request['targets'] == [ref]
        assert not request['scratch'] and not request['every']
        aside.get_by_role('button', name='Approve', exact=True).wait_for()
        assert not project.call('runs')['runs']
        return request['id']

    def clean():
        assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=folder)

    clean()
    with v1.Project(folder) as project:
        if phase == 'approve':
            pending = project.resume(receipt.read_text())
            assert pending['state'] == 'needs-build' and pending['plan']['counts']['build'] == 5
            assert not project.call('runs')['runs']
            assert pending['assessments'] == [act('assess', title, page)]
            assessment.get_by_text('Reproduction pending', exact=True).wait_for()
            screenshot('science-pending')
            overview()
            plan = act('plan', 'Review plan for ' + title, page)
            review(plan)
            if plan['counts']['set-up']:
                press('Connect runtime', aside)
                aside.get_by_label('Interpreter (absolute path)', exact=True).fill(cpu)
                assert act('connect_environment', 'Connect')['ok']
                aside.get_by_text('Connect another interpreter', exact=True).wait_for()
                plan = act('plan', 'Review updated plan')
                review(plan)
            assert plan['counts']['ready'] == 1
            screenshot('science-plan')
            first = save()
            press('Decline', aside)
            reason = 'Review the supplied archive first.'
            aside.get_by_label('Reason (optional)').fill(reason)
            declined = act('decline_build', 'Confirm')
            assert declined['id'] == first and declined['state'] == 'declined'
            assert not project.call('runs')['runs'] and not project.call('products')['products']
            assert cli('request', first) == project.status(first)
            assert project.status(first)['problem'] == reason
            print('Declined', first)
            overview()
            review(act('plan', 'Review plan for ' + title, page))
            second = save()
            assert second != first
            approved = act('approve_build', 'Approve')
            assert approved['state'] == 'queued' and approved['id'] == second
            assert project.wait(second, seconds=60)['ended']
            done = project.status(second)
            assert done['state'] == 'succeeded', done.get('problem')
            assert cli('request', second) == done
            print('Approved', second)
            desktop = act('assess', 'Inspect current benchmark')
        else:
            assert phase == 'matched'
            desktop = act('assess', title, page)
        runs = project.call('runs')['runs']
        assert len(runs) == 5 and all(r['state'] == 'succeeded' for r in runs)
        ids = {r['reference']: r['id'] for r in runs}
        assert set(ids) == set(jobs)
        print('Runs', ids)
        result = project.resume(receipt.read_text())
        assert result['state'] == 'matched' and result['plan']['counts']['build'] == 0
        assert result['files'][0]['run'] == ids[ref]
        assert result['assessments'] == [desktop] == cli('resume', receipt)['assessments']
        assert desktop == project.call('assess', benchmark=name) == cli('assess', name)
        assert desktop == cli('assess', name, '--require-objectives', code=1)
        assert desktop['reproduction'] == 'matched'
        objective, = desktop['objectives']
        assert objective['status'] == 'missed' and objective['passed'] == 0 and objective['cases'] == 1
        assert objective['examples'] == [dict(case='validation-eights', value=4400/300, target=5)]
        assessment.get_by_text('Local measurements match the published statistics', exact=True).wait_for()
        assessment.get_by_text('0/1 · missed', exact=True).wait_for()
        assessment.get_by_text('validation-eights · measured', exact=False).wait_for()
        assert 'limit 5' in assessment.inner_text()
        assert desktop['statistics'] == ['mean']
        assert ' · mean · ' in assessment.inner_text()
        statistic = page.get_by_role('combobox', name='Statistic', exact=True)
        assert statistic.input_value() == 'mean'
        assert not page.locator('.bench-iv').count()
        page.locator('#main').evaluate('el=>el.scrollTop=0')
        screenshot('science-result')
        press('Correctly classified eights', page.locator('.bench-all'))
        aside.get_by_text('Mean · ' + title, exact=True).wait_for()
        statistic.select_option('median')
        aside.get_by_text('Median · ' + title, exact=True).wait_for()
        assert ' · mean · ' in assessment.inner_text()
        overview()
        page.locator('.studies').get_by_text('1 objective missed', exact=False).wait_for()
        for saved in (folder / 'notes/validation-case.md', folder.parent / 'overlap-replay.json'):
            previous = project.resume(saved.read_text())
            assert previous['state'] == 'matched' and previous['plan']['counts']['build'] == 0
        other = project.resume((folder.parent / 'diagnostics-replay.json').read_text())
        assert other['plan']['counts']['build'] == 2
        assert len(project.call('runs')['runs']) == 5 and not errors, errors
        clean()
