"""Check private clones of digits-labels, digits-links and digits-pair through the desktop."""
import json
import subprocess
import sys


def check(page, folder, shots, cpu, *, phase='matched'):
    from tuldok_project import v1
    note = folder / 'notes/validation-case.md'
    text = note.read_text()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    aside = page.locator('#aside')
    panel = page.get_by_role('region', name='Follow-up comparison')

    def press(label, root=page):
        root.get_by_role('button', name=label, exact=True).press('Enter')

    def act(operation, label, root=page):
        def requested(reply):
            if not reply.url.endswith('/api/project/' + operation):
                return False
            if operation != 'saved_case':
                return True
            return 'check' in reply.request.post_data_json

        with page.expect_response(requested) as response:
            press(label, root)
        assert response.value.ok, response.value.text()[:300]
        return response.value.json()

    def screenshot(name):
        page.locator('#main').evaluate('el=>el.scrollTop=0')
        page.screenshot(path=shots / (name + '.png'), animations='disabled')

    def clean():
        assert not errors, errors
        assert note.read_text() == text
        assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=folder)

    pair = phase in ('pair-preview', 'pair-approve', 'pair-matched')
    latest = 5 if phase == 'reader-review' else 4 if pair else 3
    jobs = 2 if pair else 5
    with v1.Project(folder) as project:
        recorded = project.saved_case()['decision']
        assert recorded['state'] == 'unchecked' and len(recorded['followups']) == latest
        if phase == 'pair-draft':
            # The author placed the reviewed CLI draft beside the private shots directory.
            expected = (shots.parent / 'combined.md').read_text()
            report = json.loads(expected.split('```tuldok-followup-v1')[-1].split('```')[0])
            before = project.call('runs')['runs']
            act('saved_case', 'Check local evidence')
            page.get_by_text('Record a follow-up', exact=True).press('Enter')
            for name in ('outcome', 'evidence', 'limitation', 'next_experiment'):
                page.locator(f'[data-key="decision-{name}"]').fill(report[name])
            field = page.get_by_label('Validation receipt path from the code root (optional)')
            field.fill('pair-replay.json')
            linked = act('case_followup', 'Preview follow-up')
            assert linked['markdown'] == expected and linked['validation'] == ['benchmarks/shared-votes']
            assert page.get_by_label('Markdown preview').input_value() == expected
            field.fill('')
            assert not page.get_by_label('Markdown preview').count()
            plain = act('case_followup', 'Preview follow-up')
            assert 'validation' not in plain and expected.startswith(plain['markdown'])
            assert project.call('runs')['runs'] == before
            clean()
            return
        if phase == 'author':
            assert not project.call('runs')['runs']
            original = act('saved_case', 'Check local evidence')['decision']
            assert original['state'] == 'needs-build'
            page.get_by_text('Link a comparison to a report', exact=True).press('Enter')
            selector = page.get_by_label('Report to link')
            assert selector.input_value() == '3'
            path = page.get_by_label('Receipt path from the code root')
            path.fill('labels-replay.json')
            draft = act('case_link', 'Preview link')
            assert draft == project.case_link(text, 3, 'labels-replay.json')
            assert draft['validation'] == ['benchmarks/label-controls']
            preview = page.get_by_label('Markdown preview')
            assert preview.input_value() == draft['markdown']
            selector.select_option('2')
            assert not preview.count()
            path.fill('audit-replay.json')
            assert act('case_link', 'Preview link') == project.case_link(text, 2, 'audit-replay.json')
            assert not project.call('runs')['runs'] and not project.call('build_requests')['requests']
            clean()
            return

        calls = []
        page.on('request', lambda r: calls.append(r.url.split('/')[-1]) if '/api/project/' in r.url else None)

        if phase == 'report':
            before = project.call('runs')
            # Simulate discovery without a default local note. All checks use real files and services.
            page.route('**/api/project/saved_case', lambda route: route.fulfill(json={
                'decision': None, 'handoff': {'commit': '1' * 40, 'text': '# Separate decision'}}))
            page.get_by_role('link', name='Train', exact=True).press('Enter')
            page.get_by_role('button', name='Choose file', exact=True).wait_for()
            page.get_by_role('link', name='Overview', exact=True).press('Enter')
            card = page.get_by_role('region', name='Git handoff')
            card.get_by_label('Separate receipt file').set_input_files(note)
            report = act('resume', 'Check validation', card)
            assert report['decision'] == project.open_case_note(text)
            check = act('resume', 'Check follow-up 3', card)
            assert check == project.resume(text, followup=3)
            press('Back to case history', panel)
            card.get_by_role('button', name='Check follow-up 3', exact=True).wait_for()
            assert calls.count('resume') == 2 and 'open_case_note' not in calls
            assert not set(calls).intersection(('request_build', 'approve_build', 'save'))
            assert project.call('runs') == before
            clean()
            return

        def choose(number):
            if number < latest:
                page.get_by_text(f'Earlier reports ({latest - 1})', exact=True).press('Enter')
            result = act('saved_case', 'Check follow-up ' + str(number))['decision']
            assert result['state'] == 'unchecked' and 'page' not in result
            linked = result['comparison']
            assert linked['citation']['followup'] == number
            panel.get_by_text(f"Follow-up {number} · {linked['citation']['path']}", exact=True).wait_for()
            assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
            return linked

        def review(linked, jobs):
            plan = linked['plan']
            if pair:
                assert linked['validation'] == ['benchmarks/shared-votes']
                assert [s['reference'] for s in plan['steps'] if s['action'] == 'build'] == [
                    'steps/data', 'benchmarks/shared-votes']
            assert plan['counts']['build'] == plan['disk_unknown'] == jobs
            assert plan['recover'] and not plan['every']
            assert linked['state'] == 'needs-build' and not linked['final']
            assert linked['assessments'][0]['objectives'][0]['status'] == 'pending'
            press('Review follow-up rebuild')
            aside.locator('.plan-view').wait_for()
            assert not aside.get_by_role('checkbox').count()
            assert not set(calls).intersection(('resume', 'assess', 'plan', 'open_case_note'))
            for step in plan['steps']:
                if step['action'] == 'build':
                    assert json.dumps(step['command'], separators=(',', ':')) in aside.inner_text()
                    assert step['resources']['cpu_threads'] == 1
                    assert step['resources']['wall_hours'] * 3600 == 60
            assert plan['review'] == project.resume(text, followup=linked['citation']['followup'])['plan']['review']

        def submit(linked):
            request = act('request_build', 'Save for approval', aside)
            assert request['state'] == 'awaiting-approval' and request['covers']['recover']
            assert request['targets'] == linked['validation'] and not request['scratch']
            aside.get_by_role('button', name='Approve', exact=True).wait_for()
            return request['id']

        def approve(linked):
            request = submit(linked)
            response = act('approve_build', 'Approve', aside)
            assert response['state'] == 'queued' and response['id'] == request
            assert project.wait(request, seconds=60)['ended']
            assert project.status(request)['state'] == 'succeeded'
            print('Approved', request)
            return act('saved_case', 'Return to case and check evidence', aside)['decision']['comparison']

        def match(linked, number):
            cli = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'resume', folder,
                                           note, '--followup', str(number), '--json'])
            assert linked == json.loads(cli) == project.resume(text, followup=number)
            assert linked['state'] == 'matched' and linked['plan']['counts']['build'] == 0
            path = folder.parent / linked['citation']['path']
            direct = project.resume(path.read_text())
            assert {k: v for k, v in linked.items() if k != 'citation'} == direct
            assert linked['citation']['runs'] == json.loads(path.read_text())['runs']
            status = '0/1 · missed' if number == 2 else '1/1 · met'
            panel.get_by_text(status, exact=True).wait_for()
            panel.get_by_text('Local measurements match the published statistics', exact=True).wait_for()
            assert not panel.get_by_role('button', name='Write summary for Git').count()
            if number == 4:
                assert 'regression-pair · measured 2 · limit 1' in panel.inner_text()
                assessment = linked['assessments'][0]
                assert assessment['statistics'] == ['mean']
                assert {m['metric']: (m['comparisons'], m['mismatches']) for m in assessment['metrics']} == {
                    'ones': (1, 0), 'eights': (1, 0), 'shared': (1, 0)}
                table = panel.get_by_role('table', name='Compared values')
                for name, value in [('Shared votes for 1', '2'), ('Shared votes for 8', '0'),
                                    ('Shared training examples', '2')]:
                    row = table.get_by_role('row').filter(has_text=name)
                    assert row.get_by_role('cell').all_text_contents() == [value, value]
                log = project.call('progress', run=linked['files'][0]['run'])
                assert log['ended'] and not log['stdout']['size'] and not log['stderr']['size']
                page.set_viewport_size({'width': 480, 'height': 780})
                assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
                assert table.evaluate('e=>e.scrollWidth <= e.parentElement.clientWidth')
                page.set_viewport_size({'width': 1366, 'height': 768})
            else:
                table = panel.get_by_role('table', name='Compared values')
                if number == 3:
                    row = table.get_by_role('row').filter(has_text='Pairs sharing exactly two neighbors')
                    assert row.get_by_role('cell').all_text_contents() == ['29', '29']
                else:
                    assert table.get_by_role('cell').all_text_contents() == [str(100 * 44 / 300)] * 2
                measured = '0' if number == 3 else '14.7'
                assert f'validation-eights · measured {measured} · limit 5' in panel.inner_text()
            print(number, linked['files'][0]['run'], status)
            screenshot('linked-' + str(number))
            panel.get_by_text('Sources and runs', exact=True).press('Enter')
            for file in linked['files']:
                assert file['run'] in panel.inner_text() and file['original']['run'] in panel.inner_text()
                assert file['commit'] in panel.inner_text() and file['sha256'] in panel.inner_text()
                assert file['path'] not in panel.inner_text()
            assert 'Normalized observations' in panel.inner_text()
            page.set_viewport_size({'width': 480, 'height': 780})
            assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
            page.set_viewport_size({'width': 1366, 'height': 768})
            assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
            press('Back to case history', panel)

        if phase == 'switch':
            held = []
            pattern = '**/api/project/saved_case'
            page.get_by_role('button', name='Check follow-up 3').wait_for()
            page.route(pattern, lambda route: held.append((route, route.fetch())))
            press('Check follow-up 3')
            page.get_by_text('Checking the note and local evidence…', exact=True).wait_for()
            for _ in range(100):
                if held:
                    break
                page.wait_for_timeout(50)
            assert len(held) == 1
            with page.expect_file_chooser() as chooser:
                press('Choose file')
            chooser.value.set_files(note)
            page.get_by_role('button', name='Check validation', exact=True).press('Enter')
            page.get_by_role('button', name='Review validation rebuild').wait_for()
            route, reply = held[0]
            assert reply.ok
            with page.expect_request_finished(lambda req: req.url.endswith('/project/saved_case')):
                route.fulfill(response=reply)
            page.unroute(pattern)
            press('Review validation rebuild')
            aside.get_by_text('Committed rebuild of steps/validation, steps/baseline', exact=True).wait_for()
            assert not panel.count() and not project.call('runs')['runs']
            clean()
            return

        if phase == 'reader-review':
            before = project.call('runs')['runs']
            assert len(before) == 6
            linked = choose(5)
            assert linked['state'] == 'matched' and not linked['plan']['counts']['build']
            assert 'table' not in linked and 'output_table' not in calls
            assert [report['objectives'][0]['status'] for report in linked['assessments']] == ['met', 'missed']
            panel.get_by_text('1/1 · met', exact=True).wait_for()
            panel.get_by_text('0/1 · missed', exact=True).wait_for()
            page.set_viewport_size({'width': 1640, 'height': 1080})
            screenshot('reader-review')
            selected = dict(target='steps/overlap', output='counts')
            checked = project.resume(text, followup=5, table=selected)
            preview = checked.pop('table')
            assert linked == checked
            expected = [['25', '300', '182', '74', '29', '13', '1', '1', '44', '0']]
            assert preview['rows'] == expected
            assert preview['columns'][-2:] == ['at_least_two', 'prediction_met']
            cli = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'resume', folder,
                                           note, '--followup', '5', '--table', 'steps/overlap', 'counts', '--json'])
            assert json.loads(cli)['table'] == preview
            page.set_viewport_size({'width': 1366, 'height': 768})
            result = act('output_table', 'Inspect CSV · steps/overlap · counts', panel)
            assert result == preview
            table = page.get_by_role('table', name='Output preview')
            table.wait_for()
            assert table.locator('tbody td').all_text_contents() == expected[0]
            assert page.locator('#main').evaluate('e=>e.scrollWidth <= e.clientWidth')
            assert 'products' not in calls
            screenshot('reader-counts')
            press('Compare classification predictions')
            page.get_by_label('Baseline output', exact=True).wait_for()
            assert 'products' not in calls
            press('Back to follow-up')
            panel.get_by_text('0/1 · missed', exact=True).wait_for()
            assert calls.count('saved_case') == 1 and calls.count('output_table') == 1
            assert before == project.call('runs')['runs']
            clean()
            return

        count = len(project.call('runs')['runs'])
        if phase in ('preview', 'approve', 'pair-preview', 'pair-approve'):
            assert count == 0
            linked = choose(latest)
            assert calls.count('saved_case') == 1
            review(linked, jobs)
            screenshot('pair-review' if pair else 'linked-review')
            if phase in ('preview', 'pair-preview'):
                clean()
                return
            if linked['plan']['counts']['set-up']:
                press('Connect runtime', aside)
                aside.get_by_label('Interpreter (absolute path)', exact=True).fill(cpu)
                assert act('connect_environment', 'Connect', aside)['ok']
                aside.get_by_text('Connect another interpreter', exact=True).wait_for()
                linked = act('saved_case', 'Review updated plan', aside)['decision']['comparison']
                aside.locator('.plan-view').wait_for()
            assert linked['plan']['counts']['ready'] == 1
            first = submit(linked)
            press('Decline', aside)
            aside.get_by_label('Reason (optional)').fill('Inspect the local archive first.')
            declined = act('decline_build', 'Confirm', aside)
            assert declined['state'] == 'declined' and declined['id'] == first
            print('Declined', first)
            linked = act('saved_case', 'Return to case and check evidence', aside)['decision']['comparison']
            assert not project.call('runs')['runs'] and not project.call('products')['products']
            review(linked, jobs)
            linked = approve(linked)
        else:
            assert phase in ('second', 'matched', 'pair-matched')
            linked = choose(latest)
        match(linked, latest)
        if pair:
            page.set_viewport_size({'width': 480, 'height': 780})
            original = choose(1)
            assert original['plan']['counts']['build'] == 4 and not original['assessments']
            assert 'No scientific objective' in panel.inner_text()
            for n in (2, 3):
                assert project.resume(text, followup=n)['plan']['counts']['build'] == 4
            assert len(project.call('runs')['runs']) == jobs
            assert 'assess' not in calls and 'plan' not in calls
            clean()
            return
        second = choose(2)
        if phase != 'matched':
            assert len(project.call('runs')['runs']) == 5
            review(second, 1)
            second = approve(second)
        match(second, 2)
        page.set_viewport_size({'width': 480, 'height': 780})
        first = choose(1)
        assert first['plan']['counts']['build'] == 2 and not first['assessments']
        assert 'No scientific objective' in panel.inner_text()
        press('Back to case history', panel)
        page.set_viewport_size({'width': 1366, 'height': 768})
        original = act('saved_case', 'Check local evidence')['decision']
        assert original['state'] == 'matched', original['state']
        assert original['page']['rows'] == [['1279', '8', '8', '1', 'regressed']]
        page.get_by_role('button', name='Explore comparison').wait_for()
        assert act('resume', 'Check follow-up 3')['state'] == 'matched'
        panel.get_by_text('1/1 · met', exact=True).wait_for()
        before = calls.count('saved_case')
        press('Back to case history', panel)
        page.get_by_role('button', name='Explore comparison').wait_for()
        assert calls.count('saved_case') == before
        assert len(project.call('runs')['runs']) == 6
        assert 'assess' not in calls and 'plan' not in calls
        clean()
