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
        # Inject only the negative cases after exercising both real documents.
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
