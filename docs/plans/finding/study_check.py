"""Inspect a saved study in an isolated desktop without approving any work."""
from tuldok_project import v1


def check(page, folder, shots):
    page.set_default_timeout(12000)
    with v1.Project(folder) as client:
        before = client.call('runs')
        study = client.saved_case()['study']
        assert study['state'] == 'unchecked' and 'comparison' not in study
        if study.get('prerequisites'):
            card = page.get_by_role('region', name='Saved validation decision')
            for hint in study['input_advice']:
                card.get_by_text(hint, exact=True).wait_for()
            assert 'For a fresh build' in card.inner_text()
            card.locator('.decision-grid').screenshot(path=shots / 'requirements.png', animations='disabled')
            page.set_viewport_size(dict(width=480, height=780))
            assert card.evaluate('el=>el.scrollWidth <= el.clientWidth')
            page.set_viewport_size(dict(width=1366, height=768))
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


def check_input_sources(panel, plan, shots):
    step_pins = [(step['reference'], name, pin) for step in plan['steps']
                 for name, pin in step.get('local_inputs', {}).items()]
    hints = [name for name, kind in plan.get('prerequisites', {}).items() if kind == 'author']
    control = panel.get_by_text('Expected local inputs', exact=True)
    if not step_pins and not hints:
        assert not control.count()
        return
    control.press('Enter')
    sources = control.locator('..')
    content = sources.inner_text()
    assert 'does not read the local data' in content
    assert sources.locator('.mono').count() == len(step_pins)
    for ref, name, pin in step_pins:
        group = sources.get_by_text(ref + '.json', exact=True).locator('..')
        assert name + ' · definition expects ' + pin in group.inner_text()
    for name in hints:
        assert name + ' · the author supplied this name' in content
    sources.screenshot(path=shots / 'input-sources.png', animations='disabled')
    panel.page.set_viewport_size(dict(width=480, height=780))
    assert sources.evaluate('el=>el.scrollWidth <= el.clientWidth')
    panel.page.set_viewport_size(dict(width=1366, height=768))


def check_view(page, client, study, alternate, shots):
    calls = []
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    panel = page.get_by_role('region', name='Validation study comparison')
    if alternate.is_file():
        page.get_by_role('link', name='Train', exact=True).click()
        control = page.get_by_role('button', name='Open study or receipt', exact=True)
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
            page.get_by_role('button', name='Check validation', exact=True).press('Enter')
        else:
            control.press('Enter')
    result = reply.value.json()
    if operation == 'saved_case':
        result = result['study']['comparison']
    assert result['files'] == expected['files'] and result['table'] == expected['table']
    panel.wait_for()
    check_input_sources(panel, expected['plan'], shots)
    if result['state'] == 'needs-build':
        assert result['table'] is None
        panel.get_by_role('button', name='Review validation rebuild').press('Enter')
        plan = page.locator('#aside .plan-view')
        plan.wait_for()
        for hint in study.get('input_advice', []):
            assert hint in plan.inner_text()
        for step in expected['plan']['steps']:
            if step['action'] != 'build':
                continue
            row = plan.locator(f'[data-step="{step["reference"]}"]')
            limits = step['limits']
            assert f'{limits["wall_seconds"]:g} seconds' in row.inner_text(), row.inner_text()
            assert f'{limits["disk_bytes"]:,} bytes' in row.inner_text()
            if step['resources']['disk_gb'] is None:
                assert 'bytes (default)' in row.inner_text()
            if step['resources']['cpu_threads'] == 1:
                assert '1 CPU thread' in row.inner_text()
        page.set_viewport_size(dict(width=480, height=780))
        assert plan.evaluate('el=>el.scrollWidth <= el.clientWidth')
        page.set_viewport_size(dict(width=1366, height=768))
        plan.locator('.todo').first.screenshot(path=shots / 'limits.png', animations='disabled')
    else:
        table = result['table']
        assert result['state'] == 'matched'
        visible = panel.get_by_role('region', name='Saved CSV view')
        visible.wait_for()
        for row in table.get('display', table)['rows']:
            assert all(value.replace('_', ' ') in visible.inner_text() or value in visible.inner_text() for value in row)
        if 'controls' in table:
            controls = visible.get_by_role('region', name='Controls before filtering')
            assert controls.locator('p').all_inner_texts() == [item['description'] for item in table['controls']]
            assert controls.locator('.exception').count() == sum(bool(item['exceptions']) for item in table['controls'])
        visible.scroll_into_view_if_needed()
        visible.screenshot(path=shots / 'rows.png', animations='disabled')
        if table['source']['reference'] == 'steps/changed':
            case = 'sample-21' if table['counts'] else 'sample-22'
            assert '1 exception in 23' in visible.inner_text() and case in visible.inner_text()
            assert case not in [row[0] for row in table['rows']]
        elif alternate.is_file():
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
    if result['state'] == 'matched' and table['next'] is not None:
        saved_path = alternate.with_name('validation-case.md')
        check_pages(page, visible, calls, operation, table, shots)
        with page.expect_file_chooser() as chooser:
            page.get_by_role('button', name='Open study or receipt', exact=True).press('Enter')
        with page.expect_response('**/api/project/resume') as reply:
            chooser.value.set_files(saved_path)
            page.get_by_role('button', name='Check validation', exact=True).press('Enter')
        assert reply.value.json()['table'] == table
        check_pages(page, visible, calls, 'resume', table, shots)
        assert calls.count('output_table') == 2, calls
        assert not {'plan', 'request_build'}.intersection(calls), calls
    assert not errors, errors


def check_pages(page, visible, calls, operation, first, shots):
    before = calls.count(operation)
    for label, offset in [('Next rows', 20), ('Previous rows', 0)]:
        with page.expect_response('**/api/project/' + operation) as reply:
            visible.get_by_role('button', name=label, exact=True).press('Enter', timeout=3500)
        result = reply.value.json()
        if operation == 'saved_case':
            result = result['study']['comparison']
        table = result['table']
        assert table['offset'] == offset and table['controls'] == first['controls']
        assert table['source'] == first['source']
        status = visible.get_by_role('status')
        status.get_by_text('21–23 of 23 rows' if offset else '1–20 of 23 rows', exact=True).wait_for()
        assert status.evaluate('el => el.contains(document.activeElement)')
        assert visible.evaluate('el=>el.scrollWidth <= el.clientWidth')
        if offset:
            assert 'sample-22' in visible.locator('tbody').first.inner_text()
            visible.screenshot(path=shots / 'page-two.png', animations='disabled')
            page.get_by_role('button', name='Inspect CSV · steps/changed · rows', exact=True).press('Enter')
            page.get_by_role('button', name='Back to study', exact=True).press('Enter')
            status.get_by_text('21–23 of 23 rows', exact=True).wait_for()
            assert calls.count(operation) == before + 1, calls
            with page.expect_response('**/api/project/' + operation) as refreshed:
                page.get_by_role('button', name='Check study again', exact=True).press('Enter')
            checked = refreshed.value.json()
            if operation == 'saved_case':
                checked = checked['study']['comparison']
            assert checked['table'] == table
            status.get_by_text('21–23 of 23 rows', exact=True).wait_for()
        else:
            assert table == first
    assert calls.count(operation) == before + 3, calls


def pending(page, folder, shots):
    """Save one deferred Digits request, inspect by ID and decline only that request."""
    page.set_default_timeout(12000)
    calls = []
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]))
    aside = page.locator('#aside')

    def press(label):
        aside.get_by_role('button', name=label, exact=True).press('Enter')

    with v1.Project(folder) as client:
        assert not client.call('runs')['runs']
        page.evaluate("location.hash = '#train/plan%3Asteps%2Fbaseline'")
        with page.expect_response('**/api/project/request_build') as saved:
            press('Save for approval')
        request = saved.value.json()
        assert request['state'] == 'awaiting-approval'
        aside.get_by_text('build request ' + request['id'], exact=True).wait_for()
        calls.clear()
        with page.expect_response('**/api/project/build_request') as answer:
            press('Review commands and limits')
        preview = answer.value.json()['preview']
        expected = client.status(request['id'], preview=True)['preview']
        assert preview['steps'] == expected['steps']
        panel = aside.get_by_role('region', name='Pending plan')
        panel.wait_for()
        assert '60 seconds' in panel.inner_text() and 'local_archive.py' in panel.inner_text()
        assert not panel.get_by_role('button').count()
        assert calls.count('build_request') == 1 and not set(calls) & {'plan', 'approve_build', 'request_build'}
        page.set_viewport_size(dict(width=1366, height=1100))
        panel.screenshot(path=shots / 'pending.png', animations='disabled')
        page.set_viewport_size(dict(width=480, height=780))
        assert panel.evaluate('el=>el.scrollWidth <= el.clientWidth')
        press('Hide review')
        assert not panel.is_visible()
        press('Decline')
        with page.expect_response('**/api/project/decline_build') as decision:
            press('Confirm')
        declined = decision.value.json()
        assert declined['state'] == 'declined' and declined['id'] == request['id']
        assert not client.call('runs')['runs'] and not client.call('products')['products']
        assert not errors, errors
