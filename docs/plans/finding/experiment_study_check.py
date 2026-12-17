"""Follow a committed Digits experiment to its study in a clean or rebuilt profile."""
from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.set_default_timeout(9000)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]) if '/api/project/' in req.url else None)
    expected = v1.read_experiment_notes(folder)
    study, = [n for n in expected['notes'] if n.get('study')]

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def visit(screen):
        page.get_by_role('link', name=screen, exact=True).press('Enter')

    with v1.Project(folder) as client:
        before = client.call('runs')
        comparison = client.resume(study['text'], report=True)
        assert comparison['state'] in ('needs-build', 'matched')
        assert comparison['coverage']['final'] == 'undeclared'
        page.locator('.ov-row').first.wait_for()
        visit('Train')
        button('Choose file').wait_for()
        controls = page.locator('#main').inner_text()
        assert controls.index('Open report') < controls.index('Choose file')
        assert 'Browse studies and experiment notes' in controls and 'from this computer' in controls
        assert not {'experiment_notes', 'resume', 'output_figure'}.intersection(calls)
        sources = page.get_by_role('region', name='Experiment notes', exact=True)
        sources.screenshot(path=shots / 'study-sources.png', animations='disabled')
        with page.expect_file_chooser() as picker:
            button('Choose file').press('Enter')
        picker.value.set_files(folder.parent / 'study.json')
        with page.expect_response('**/api/project/resume'):
            button('Check validation').press('Enter')
        report = page.get_by_role('region', name='Local receipt check')
        report.get_by_text('Final omitted', exact=True).wait_for()
        original = report.inner_text()
        if not before['runs']:
            visit('Overview')
            page.locator('.ov-row').first.wait_for()
        assert 'experiment_notes' not in calls
        calls.clear()
        with page.expect_response('**/api/project/experiment_notes') as reply:
            button('Open report' if before['runs'] else 'Experiment notes').press('Enter')
        assert reply.value.json() == expected
        notes = page.get_by_role('region', name='Experiment notes', exact=True)
        entry = notes.get_by_role('button', name=study['study']['question'], exact=True)
        entry.press('Enter')
        notes.get_by_text(study['study']['outcome'], exact=True).wait_for()
        assert 'resume' not in calls and 'output_table' not in calls
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        with page.expect_response('**/api/project/resume') as checked:
            button('Check validation study and show rows').press('Enter')
        request = checked.value.request.post_data_json
        assert request == dict(receipt=study['text'], report=True, include_final=False)
        result = checked.value.json()
        assert result['files'] == comparison['files'] and result['state'] == comparison['state']
        evidence = page.get_by_role('region', name='Validation study comparison')
        evidence.get_by_text(study['study']['question'], exact=True).wait_for()
        if result['state'] == 'needs-build':
            assert result['plan']['counts']['build'] == 2
            button('Review validation rebuild').wait_for()
            assert not evidence.get_by_label('Exact case ID').count()
        else:
            assert all(item['producer'] == 'different-run' for item in result['files'])
            assert result['table'] == comparison['table']
            assert result['table']['counts'] == dict(improved=0, regressed=1, both_correct=348, both_wrong=11,
                                                     unpaired=0)
            table = result['table']
            compare = dict(table['summary']['columns'], run=table['baseline']['run'], output=table['baseline']['output'])
            rows = [client.table(table['source']['run'], table['source']['output'], compare=compare, case=case)['rows'][0]
                    for case in ('1242', '1279', '1409', '1202')]
            assert rows == [['1242', '1', '1', '2', 'regressed'], ['1279', '8', '1', '1', 'both_wrong'],
                            ['1409', '8', '1', '1', 'both_wrong'], ['1202', '3', '5', '8', 'both_wrong']]
            evidence.locator('.saved-rows').wait_for()
            assert '1 regressed' in evidence.inner_text()
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        page.set_viewport_size({'width': 1366, 'height': 768})
        evidence.evaluate("e => e.scrollIntoView({block:'start'})")
        page.screenshot(path=shots / ('study-' + result['state'] + '.png'), animations='disabled')
        if result['state'] == 'matched':
            saved = evidence.get_by_role('region', name='Saved CSV view')
            saved.get_by_role('button', name='Regressed · 1', exact=True).wait_for()
            saved.evaluate("e => e.scrollIntoView({block:'start'})")
            page.screenshot(path=shots / 'study-filters.png', animations='disabled')
            assert calls.count('resume') == 1 and 'output_table' not in calls
            calls.clear()

            def inspect(label, selection, cases, position):
                with page.expect_response('**/api/project/output_table') as reply:
                    if label:
                        saved.get_by_role('button', name=label, exact=True).press('Enter')
                    else:
                        field = saved.get_by_label('Exact case ID')
                        field.fill(selection['case'])
                        field.press('Enter')
                expected = dict(run=table['source']['run'], output='cases', compare=compare, offset=0, **selection)
                assert reply.value.request.post_data_json == expected
                paired = reply.value.json()
                assert paired['counts'] == table['counts']
                assert all(row in paired['rows'] for row in cases)
                shown = page.get_by_role('table', name='Paired predictions')
                shown.wait_for()
                displayed = [row[:-1] + [row[-1].replace('_', ' ')] for row in paired['rows']]
                assert shown.locator('tbody tr').evaluate_all(
                    '(rows)=>rows.map(tr=>[...tr.cells].map(td=>td.innerText))') == displayed
                button('Back to study').press('Enter')
                saved.get_by_text(position, exact=True).wait_for()

            inspect('Regressed · 1', dict(outcome='regressed'), rows[:1], '1–20 of 360 rows')
            inspect('Both wrong · 11', dict(outcome='both_wrong'), rows[1:], '1–20 of 360 rows')
            assert calls.count('output_table') == 2 and 'resume' not in calls
            button('Next rows').press('Enter')
            saved.get_by_text('21–40 of 360 rows', exact=True).wait_for()
            page.set_viewport_size({'width': 480, 'height': 852})
            inspect(None, dict(case='1409'), [rows[2]], '21–40 of 360 rows')
            assert calls.count('output_table') == 3 and calls.count('resume') == 1
            assert not set(calls).intersection(('products', 'experiment_notes', 'request_build', 'save', 'approve_build'))

            # Keep both file choices but break the link to the saved baseline.
            def changed_hash(route):
                response = route.fetch()
                data = response.json()
                data['table']['baseline']['file_sha256'] = '0' * 64
                route.fulfill(response=response, json=data)

            page.route('**/api/project/resume', changed_hash, times=1)
            with page.expect_response('**/api/project/resume'):
                button('Check study again').press('Enter')
            saved.get_by_text('21–40 of 360 rows', exact=True).wait_for()
            saved.get_by_label('Exact case ID').wait_for(state='detached')
            assert not saved.get_by_role('button', name='Regressed · 1').count()
            assert calls.count('output_table') == 3
        else:
            assert calls.count('resume') == calls.count('experiment_notes') == 1
        calls.clear()
        button('Previous check · study.json').press('Enter')
        report.get_by_text('Final omitted', exact=True).wait_for()
        assert report.inner_text() == original
        button('Previous check · ' + study['study']['question']).press('Enter')
        evidence.wait_for()
        if result['state'] == 'matched':
            saved.get_by_text('21–40 of 360 rows', exact=True).wait_for()
        else:
            button('Review validation rebuild').wait_for()
        button('Previous check · study.json').press('Enter')
        report.get_by_text('Final omitted', exact=True).wait_for()
        assert report.inner_text() == original
        assert not set(calls).intersection(('resume', 'experiment_notes', 'request_build', 'save', 'approve_build',
                                            'output_table'))
        # A refused recheck cannot displace the completed file or become a return option.
        previous = button('Previous check · ' + study['study']['question'])
        previous.press('Enter')

        def refuse(route):
            args = dict(route.request.post_data_json, receipt='{}')
            route.fulfill(response=route.fetch(post_data=args))

        page.route('**/api/project/resume', refuse, times=1)
        with page.expect_response('**/api/project/resume') as rejected:
            button('Check study again').press('Enter')
        assert rejected.value.status == 400
        page.locator('#main .failure').first.wait_for()
        button('Previous check · study.json').press('Enter')
        report.get_by_text('Final omitted', exact=True).wait_for()
        assert report.inner_text() == original and not previous.count()
        assert calls.count('resume') == 1
        assert before == client.call('runs')
        assert not errors, errors
