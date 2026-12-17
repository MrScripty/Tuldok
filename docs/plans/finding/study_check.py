"""Inspect a saved study in an isolated desktop without approving any work."""
from tuldok_project import v1


def check(page, folder, shots):
    page.set_default_timeout(12000)
    with v1.Project(folder) as client:
        before = client.call('runs')
        study = client.saved_case()['study']
        assert study['state'] == 'unchecked' and 'comparison' not in study
        alternate = folder / 'notes/correction.md'
        if study.get('view') or alternate.is_file():
            check_view(page, client, study, alternate, shots)
            assert client.call('runs') == before
            return
        card = page.get_by_role('region', name='Saved validation decision')
        review = card.get_by_role('button', name='Check validation study')
        review.wait_for()
        for key in ('question', 'outcome', 'limitation', 'evidence', 'next_experiment'):
            assert study[key] in card.inner_text()
        page.screenshot(path=shots / 'study.png', animations='disabled')
        calls = []
        page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]))
        page.set_viewport_size(dict(width=480, height=780))
        assert card.evaluate('el=>el.scrollWidth <= el.clientWidth')
        page.set_viewport_size(dict(width=1366, height=768))
        with page.expect_response(lambda res: res.url.endswith('/api/project/saved_case')) as reply:
            review.press('Enter')
        answer = reply.value.json()['study']
        assert answer['state'] == 'unchecked'
        comparison = answer['comparison']
        direct = client.saved_case(check=study['checksum'])['study']['comparison']
        assert comparison['files'] == direct['files']
        panel = page.get_by_role('region', name='Validation study comparison')
        panel.get_by_text(study['question'], exact=True).wait_for()
        assert 'interpretation unchecked' in panel.inner_text()
        assert comparison['plan']['targets'] == study['validation']
        panel.get_by_text('Sources and runs', exact=True).press('Enter')
        for original in comparison['runs'].values():
            assert original['run'] in panel.inner_text()
        for item in comparison['files']:
            assert item['run'] in panel.inner_text() and item['sha256'] in panel.inner_text()
        page.set_viewport_size(dict(width=480, height=780))
        assert panel.evaluate('el=>el.scrollWidth <= el.clientWidth')
        page.set_viewport_size(dict(width=1366, height=768))
        panel.get_by_text('Sources and runs', exact=True).press('Enter')
        page.screenshot(path=shots / 'comparison.png', animations='disabled')
        if comparison['state'] == 'needs-build':
            panel.get_by_role('button', name='Review validation rebuild').press('Enter')
            page.locator('#aside .plan-view').wait_for()
        else:
            assert comparison['state'] == 'matched'
            assert 'outputs match' in panel.inner_text()
            csv = next((row for row in comparison['files'] if row['csv']), None)
            if csv:
                label = 'Inspect CSV · ' + csv['target'] + ' · ' + csv['name']
                panel.get_by_role('button', name=label).press('Enter')
                page.get_by_role('button', name='Back to study').press('Enter')
                panel.wait_for()
        assert calls.count('saved_case') == 1 and not {'resume', 'plan', 'request_build'}.intersection(calls)
        assert client.call('runs') == before


def check_view(page, client, study, alternate, shots):
    calls = []
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    panel = page.get_by_role('region', name='Validation study comparison')
    if alternate.is_file():
        page.get_by_role('link', name='Train', exact=True).click()
        control = page.get_by_role('button', name='Open study view', exact=True)
        control.wait_for()
        expected = client.resume(alternate.read_text(), table={'saved': True})
        operation = 'resume'
    else:
        control = page.get_by_role('button', name='Check validation study and show rows')
        control.wait_for()
        expected = client.saved_case(check=study['checksum'], view=True)['study']['comparison']
        operation = 'saved_case'
    page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]))
    with page.expect_response(lambda r: r.url.endswith('/api/project/' + operation)) as reply:
        if alternate.is_file():
            with page.expect_file_chooser() as chooser:
                control.press('Enter')
            chooser.value.set_files(alternate)
        else:
            control.press('Enter')
    result = reply.value.json()
    if operation == 'saved_case':
        result = result['study']['comparison']
    assert result['files'] == expected['files'] and result['table'] == expected['table']
    panel.wait_for()
    if result['state'] == 'needs-build':
        assert result['table'] is None
        panel.get_by_role('button', name='Review validation rebuild').press('Enter')
        page.locator('#aside .plan-view').wait_for()
    else:
        table = result['table']
        assert result['state'] == 'matched'
        visible = panel.get_by_role('region', name='Saved CSV view')
        visible.wait_for()
        for row in table.get('display', table)['rows']:
            assert all(value.replace('_', ' ') in visible.inner_text() or value in visible.inner_text() for value in row)
        visible.scroll_into_view_if_needed()
        visible.screenshot(path=shots / 'rows.png', animations='disabled')
        if alternate.is_file():
            assert '0.0260%' in visible.inner_text() and '0.2625%' in visible.inner_text()
            visible.get_by_text('Raw CSV values', exact=True).press('Enter')
            assert '0.0002604697536028567' in visible.inner_text()
        else:
            assert '360 paired cases' in visible.inner_text()
            assert '1279' in visible.inner_text() and '1409' in visible.inner_text()
        page.set_viewport_size(dict(width=480, height=780))
        assert panel.evaluate('el=>el.scrollWidth <= el.clientWidth')
    assert calls.count(operation) == 1, calls
    assert not {'plan', 'request_build', 'output_table'}.intersection(calls), calls
    assert not errors, errors
