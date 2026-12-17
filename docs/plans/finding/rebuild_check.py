"""Exercise real validation recovery on a disposable digits-diagnostics clone."""
import json
import subprocess


def check(page, folder, shots, cpu, *, phase='approve'):
    from tuldok_project import v1

    def clean():
        assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=folder)

    clean()
    page.set_default_timeout(20000)
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda r: calls.append((r.url.split('/')[-1], r.post_data_json))
            if '/api/project/' in r.url else None)
    aside = page.locator('#aside')
    pop = page.locator('#drawer.open')

    def press(label, root=page):
        root.get_by_role('button', name=label, exact=True).press('Enter')

    def act(name, label, root=page):
        with page.expect_response('**/api/project/' + name) as response:
            press(label, root)
        assert response.value.ok, response.value.text()[:300]
        return response.value.json()

    if phase == 'switch':
        held = []
        pattern = '**/api/project/saved_case'

        def hold(route):
            held.append((route, route.fetch()))

        def choose(file):
            with page.expect_file_chooser() as chooser:
                press('Choose file')
            chooser.value.set_files(file)
            page.get_by_role('button', name='Check validation', exact=True).press('Enter')

        damaged = {'name': 'damaged.md', 'mimeType': 'text/markdown', 'buffer': b'{}'}
        failure = page.locator('.case-note .failure')
        page.route(pattern, hold)
        press('Check local evidence')
        page.get_by_text('Checking the note and local evidence…', exact=True).wait_for()
        for _ in range(100):
            if held:
                break
            page.wait_for_timeout(75)
        assert len(held) == 1
        choose(damaged)
        failure.wait_for()
        route, reply = held[0]
        assert reply.ok
        with page.expect_request_finished(lambda req: req.url.endswith('/project/saved_case')):
            route.fulfill(response=reply)
        page.unroute(pattern, hold)
        page.wait_for_timeout(300)
        assert failure.is_visible(), 'An old reply replaced the current note'
        assert not page.get_by_role('button', name='Review validation rebuild').count()
        choose(folder / 'notes/validation-case.md')
        press('Review validation rebuild')
        aside.locator('.plan-view').wait_for()
        choose(damaged)
        failure.wait_for()
        pop.wait_for(state='detached')
        page.go_back()
        pop.wait_for()
        aside.locator('.failure').wait_for()
        for label in ('Save for approval', 'Request build'):
            assert not aside.get_by_role('button', name=label).count()
        assert not any(name == 'request_build' for name, _ in calls)
        clean()
        assert not errors, errors
        return

    with v1.Project(folder) as project:
        path = folder / 'notes/validation-case.md'
        text = path.read_text()
        targets = ['steps/validation', 'steps/baseline']
        before = project.call('build_requests')['requests']
        assert not project.call('runs')['runs']
        decision = act('saved_case', 'Check local evidence')['decision']
        assert decision['state'] == 'needs-build'

        def review(decision):
            plan = decision['rebuild']
            assert plan['recover'] and not plan['every']
            assert set(plan['targets']) == set(targets)
            assert plan['counts']['build'] == plan['disk_unknown'] == 3
            assert plan['review'] == project.resume(text)['plan']['review']
            pop.get_by_text('Committed rebuild of ' + ', '.join(plan['targets']), exact=True).wait_for()
            assert not aside.get_by_role('checkbox').count()
            rows = aside.locator('ol.steps > li')
            assert rows.evaluate_all('els=>els.map(e=>e.dataset.step)') == [s['reference'] for s in plan['steps']]
            assert len(plan['steps']) == 4
            assert 'No step declares disk requirements.' in aside.inner_text()
            assert 'Time declared for 3 of 3 steps · 3 min.' in aside.inner_text()
            assert not page.get_by_role('group', name='Kind of change').count()
            for step in plan['steps']:
                if step['action'] == 'build':
                    assert json.dumps(step['command'], separators=(',', ':')) in aside.inner_text()
                    assert step['resources']['cpu_threads'] == 1
                    assert step['resources']['wall_hours'] * 3600 == 60
            assert 'Nothing is planned' not in page.locator('#main').inner_text()
            assert not any(name in ('served', 'plan') for name, _ in calls)
            assert aside.evaluate('e=>e.scrollWidth <= e.clientWidth')

        press('Review validation rebuild')
        review(decision)
        assert len([1 for name, _ in calls if name in ('open_case_note', 'saved_case')]) == 1
        press('← Back', aside)
        pop.wait_for(state='detached')
        assert project.call('build_requests')['requests'] == before and not project.call('runs')['runs']
        press('Review validation rebuild')
        review(decision)
        if phase == 'preview':
            assert decision['rebuild']['counts']['set-up'] == 1
            page.screenshot(animations='disabled', path=shots / 'case-setup.png')
            assert not errors, errors
            return
        if decision['rebuild']['counts']['set-up']:
            press('Connect runtime', aside)
            aside.get_by_label('Interpreter (absolute path)', exact=True).fill(cpu)
            result = act('connect_environment', 'Connect', aside)
            assert result['ok']
            aside.get_by_text('Connect another interpreter', exact=True).wait_for()
            decision = act('saved_case', 'Review updated plan', aside)['decision']
            review(decision)
        assert decision['rebuild']['counts']['ready'] == 1
        assert decision['rebuild']['counts']['set-up'] == 0
        page.screenshot(animations='disabled', path=shots / 'case-rebuild.png')
        if phase == 'connect':
            assert not errors, errors
            return

        def save(reviewed):
            request = act('request_build', 'Save for approval', aside)
            assert request['state'] == 'awaiting-approval'
            assert request['covers']['recover'] and request['targets'] == reviewed['rebuild']['targets']
            assert not request['every'] and not request['scratch']
            body = [args for name, args in calls if name == 'request_build'][-1]
            assert body == dict(targets=request['targets'], review=reviewed['rebuild']['review'],
                                defer=True, every=False, scratch=False, recover=True)
            aside.get_by_role('button', name='Approve', exact=True).wait_for()
            assert not project.call('runs')['runs']
            return request['id']

        def check_again():
            return act('saved_case', 'Return to case and check evidence', aside)['decision']

        first = save(decision)
        press('Decline', aside)
        aside.get_by_label('Reason (optional)').fill('Review the supplied archive first.')
        refused = act('decline_build', 'Confirm', aside)
        assert refused['state'] == 'declined' and refused['id'] == first
        decision = check_again()
        assert decision['state'] == 'needs-build'
        assert not project.call('runs')['runs'] and not project.call('products')['products']
        assert project.status(first)['problem'] == 'Review the supplied archive first.'
        assert path.read_text() == text
        press('Review validation rebuild')
        review(decision)
        if phase == 'decline':
            assert not errors, errors
            return
        assert phase == 'approve'
        second = save(decision)
        assert first != second
        approved = act('approve_build', 'Approve', aside)
        assert approved['state'] == 'queued' and approved['id'] == second
        status = project.wait(second, seconds=60)
        assert status['ended'], status
        done = project.status(second)
        assert done['state'] == 'succeeded', done.get('problem')
        runs = done['runs']
        assert len(runs) == len(project.call('runs')['runs']) == 3
        assert {r['reference'] for r in runs} == {*targets, 'steps/data'}
        assert all(r['state'] == 'succeeded' for r in runs)
        assert len(project.call('build_requests')['requests']) == len(before) + 2
        result = check_again()
        assert result['state'] == 'matched' and result['rebuild'] is None
        assert result['page']['rows'] == [['1279', '8', '8', '1', 'regressed']]
        assert result['page']['source']['run'] in {r['id'] for r in runs}
        assert result['page']['baseline']['run'] in {r['id'] for r in runs}
        cells = page.get_by_role('table', name='Paired predictions').locator('tbody td')
        cells.first.wait_for()
        assert cells.all_inner_texts() == result['page']['rows'][0]
        assert not page.get_by_role('button', name='Review validation rebuild').count()
        assert project.resume(text)['plan']['counts']['build'] == 0
        assert path.read_text() == text and not errors, errors
        clean()
        print('Declined', first, 'approved', second)
        print('Runs', [(r['reference'], r['id']) for r in runs])
        page.screenshot(animations='disabled', path=shots / 'recovered-case.png')
