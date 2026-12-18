"""Exercise both report selections on the returned Lab study in a signed-in desktop."""
from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.set_default_timeout(12000)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]) if '/api/project/' in req.url else None)
    expected = v1.read_experiment_notes(folder)
    study, = [n for n in expected['notes'] if n.get('study')]
    readme, = [n for n in expected['notes'] if not n.get('study') and n['targets'] == study['targets']]
    question = study['study']['question']
    notes = page.get_by_role('region', name='Experiment notes', exact=True)
    entry = notes.get_by_role('button', name=question, exact=True)
    detail = notes.locator('details').filter(has_text=readme['targets'][0])
    direct = detail.get_by_role('button', name='Open report · ' + question, exact=True)

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def fits():
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')

    def focused(item):
        assert item.evaluate('e => e === document.activeElement')

    def read():
        notes.get_by_text(study['study']['outcome'], exact=True).wait_for()
        focused(notes.get_by_role('heading', name=question, exact=True))
        assert 'Author report · unchecked' in notes.inner_text()
        assert not entry.count() and not button('Refresh notes').count()
        assert not {'resume', 'output_table', 'output_figure'}.intersection(calls)

    with v1.Project(folder) as client:
        before = client.call('runs')
        comparison = client.resume(study['text'], report=True)
        assert comparison['state'] == 'matched' and not comparison['plan']['counts']['build']
        assert comparison['coverage'] == dict(validation='matched', final='undeclared')
        assert comparison['receipt_check']['matched_observation_rows'] == 144
        assert sorted(o['passed'] for o in comparison['assessments'][0]['objectives']) == [5, 8, 8, 8]
        page.locator('.ov-row').first.wait_for()
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        button('Open report').wait_for()
        assert 'experiment_notes' not in calls
        with page.expect_response('**/api/project/experiment_notes') as reply:
            button('Open report').press('Enter')
        assert reply.value.json() == expected
        entry.press('Enter')
        read()
        button('Back to reports').press('Enter')
        focused(entry)
        detail.locator('summary').press('Enter')
        detail.get_by_text(readme['path'], exact=True).wait_for()
        assert not detail.locator('a, img, iframe').count()
        assert direct.count() == 1
        page.set_viewport_size({'width': 1366, 'height': 768})
        detail.evaluate("e => e.scrollIntoView({block:'start'})")
        page.screenshot(path=shots / 'continuum-link.png', animations='disabled')
        page.set_viewport_size({'width': 480, 'height': 852})
        fits()
        direct.press('Enter')
        read()
        fits()
        button('Back to reports').press('Enter')
        focused(direct)
        assert detail.evaluate('e => e.open')
        stale = direct.element_handle()
        with page.expect_response('**/api/project/experiment_notes'):
            button('Refresh notes').press('Enter')
        entry.wait_for()
        stale.evaluate('e => e.click()')
        assert entry.is_visible() and not button('Check validation study').count()
        detail.locator('summary').press('Enter')
        direct.press('Enter')
        read()
        assert calls.count('experiment_notes') == 2
        with page.expect_response('**/api/project/resume') as checked:
            button('Check validation study').press('Enter')
        assert checked.value.request.post_data_json == dict(receipt=study['text'], report=True, include_final=False)
        result = checked.value.json()
        for key in ('files', 'assessments', 'count_checks', 'coverage'):
            assert result[key] == comparison[key]
        evidence = page.get_by_role('region', name='Validation study comparison')
        evidence.get_by_text('The local outputs match the receipt.', exact=True).wait_for()
        assert 'Spatial fit within 1% of direct stencil' in evidence.inner_text()
        fits()
        page.set_viewport_size({'width': 1366, 'height': 768})
        evidence.evaluate("e => e.scrollIntoView({block:'start'})")
        page.screenshot(path=shots / 'continuum-check.png', animations='disabled')
        # The ranked values must come from the producer checked above, at local precision.
        name, = [target.split('/')[1] for target in study['targets']]
        time, = [file for file in result['files'] if file['subject'] == 'time']
        button('Inspect ' + name).press('Enter')
        with page.expect_response('**/api/project/inspect_cases') as inspected:
            button('Shear grid time').press('Enter')
        data = inspected.value.json()
        assert data['lineage'][0]['run'] == time['run']
        assert inspected.value.request.post_data_json['metric'] == 'continuum_abs_l2'
        panel = page.locator('.case-inspection')
        panel.locator('.trace-detail h4').wait_for()
        assert 'Same local run as the study checked in Train' in panel.inner_text()
        assert time['run'] in panel.inner_text()
        ranked = panel.locator('.trace-list')
        for steps, expected_error in [(128, 0.21358427005809447), (256, 0.28589538376320217)]:
            case = 'n34-m2-a11-oblique-' + str(steps)
            row, = [item for item in data['rows'] if item['case'] == case]
            assert row['value'] == expected_error
            item = ranked.get_by_text(case, exact=True)
            assert str(expected_error) in item.locator('..').inner_text()
            assert 'id=' + case not in ranked.inner_text()
        assert calls.count('inspect_cases') == 1
        panel.evaluate("e => e.scrollIntoView({block:'center'})")
        page.screenshot(path=shots / 'continuum-cases.png', animations='disabled')
        with page.expect_response('**/api/project/inspect_cases') as selected:
            item.click()
        args = selected.value.request.post_data_json
        assert (args['case'], args['case_group']) == (case, 'id=' + case)
        panel.locator('.trace-detail h4').get_by_text(case, exact=False).wait_for()
        assert str(expected_error) in panel.locator('.trace-detail h4').inner_text()
        page.set_viewport_size({'width': 480, 'height': 852})
        panel.locator('.trace-detail h4').wait_for()
        assert ranked.evaluate('e => e.scrollWidth <= e.clientWidth')
        assert page.locator('#main').bounding_box()['height'] > 150
        assert page.locator('#main').evaluate(
            "e => e.getBoundingClientRect().bottom <= document.getElementById('drawer').getBoundingClientRect().top")
        ranked.evaluate("e => e.scrollIntoView({block:'center'})")
        page.screenshot(path=shots / 'continuum-narrow.png', animations='disabled')
        assert panel.evaluate('e => e.scrollWidth <= e.clientWidth')

        # A replacement producer can have identical values. Do not transfer the check.
        def replacement_run(route):
            response = route.fetch()
            changed = response.json()
            changed['lineage'][0]['run'] = 'a' * 32
            route.fulfill(response=response, json=changed)

        page.route('**/api/project/inspect_cases', replacement_run, times=1)
        ranked.get_by_text('n34-m2-a11-oblique-128', exact=True).click()
        panel.get_by_text('Different local run', exact=False).wait_for()
        assert 'Same local run' not in panel.inner_text()
        assert 'a' * 32 in panel.inner_text()
        page.set_viewport_size({'width': 1366, 'height': 768})
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        evidence.get_by_text('The local outputs match the receipt.', exact=True).wait_for()
        assert time['run'][:8] in evidence.text_content()
        # Inject only the negative note cases after exercising both real documents.
        button('Open report').press('Enter')

        def preview(replacement):
            def simulate(route):
                response = route.fetch()
                data = response.json()
                data['notes'] = replacement
                route.fulfill(response=response, json=data)

            page.route('**/api/project/experiment_notes', simulate, times=1)
            with page.expect_response('**/api/project/experiment_notes'):
                button('Refresh notes').press('Enter')
            detail.locator('summary').wait_for()
            if not detail.evaluate('e => e.open'):
                detail.locator('summary').press('Enter')
            detail.get_by_text(readme['path'], exact=True).wait_for()
            assert not detail.locator('button, a, img, iframe').count()

        path = '../' + study['path']
        preview([dict(readme, text=f'''# Other references

![picture]({path}) [elsewhere](https://example.invalid/{study['path']})
[wrong directory](../{path}) [unknown](missing.md) [fragment]({path}#section)
`[literal]({path})`
'''), study])
        assert entry.is_visible()
        preview([readme])
        assert not entry.count()
        assert calls.count('resume') == 1
        assert not set(calls).intersection(('request_build', 'save', 'approve_build'))
        assert before == client.call('runs')
    assert not errors, errors
