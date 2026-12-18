"""Check the same evidence in Train and Overview using only the signed-in browser and public Python calls."""
import json

from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.set_default_timeout(15000)
    page.locator('.ov-row').first.wait_for()
    page.get_by_role('link', name='Train', exact=True).press('Enter')
    open_file = page.get_by_role('button', name='Choose file')
    open_file.wait_for()
    assert page.locator('.case-note input[type=file]').count() == 1
    output = page.get_by_role('region', name='Local receipt check')
    actions = page.get_by_role('group', name='Local receipt', exact=True)
    saved = folder / 'notes/validation-case.md'

    def select(path):
        with page.expect_file_chooser() as dialog:
            open_file.press('Enter')
        dialog.value.set_files(path)

    def inspect(client, path, final=False):
        start = calls.count('resume')
        table = None if final else {'saved': 'if-present', 'offset': 0}
        expected = client.resume(path.read_text(), include_final=final, table=table)
        select(path)
        actions.wait_for(timeout=3000)
        assert calls.count('resume') == start
        action = actions.get_by_role('button', name='Check validation and final' if final else 'Check validation', exact=True)
        with page.expect_response('**/api/project/resume') as response:
            if path.name == 'quarter-step-validation.md':
                held = []
                page.route('**/api/project/resume', lambda route: held.append(route), times=1)
                with page.expect_request('**/api/project/resume'):
                    assert action.evaluate('b => { b.click(); b.click(); return b.disabled; }')
                preview = page.get_by_text('Read selected file', exact=True)
                preview.press('Enter')
                page.get_by_text('Two implementations of the quarter-step validation', exact=True).wait_for()
                assert len(held) == 1 and 'Checking local files' in output.inner_text()
                preview.press('Space')
                held.pop().continue_()
            else:
                action.press('Enter')
        assert response.value.ok, response.value.text()[:256]
        data = response.value.json()
        assert response.value.request.post_data_json == dict(receipt=path.read_text(), include_final=final, report=True)
        for key in ('files', 'shared_inputs', 'assessments', 'count_checks', 'receipt_check', 'coverage', 'table', 'study'):
            assert data.get(key) == expected.get(key), key
        assert calls.count('resume') == start + 1
        return data

    with v1.Project(folder) as client:
        before = client.call('runs')
        if saved.exists():
            result = inspect(client, saved)
            panel = page.get_by_role('region', name='Validation study comparison')
            panel.wait_for()
            if before['runs']:
                assert result['state'] == 'matched'
                rows = panel.get_by_role('region', name='Saved CSV view')
                rows.get_by_text('18 improved · 2 regressed', exact=False).wait_for()
                assert 'Controls before filtering' in rows.inner_text()
                assert '1279' in rows.inner_text() and '1409' in rows.inner_text()
                rows.screenshot(path=shots / 'digits.png')
                selected, baseline = (result['table'][side] for side in ('source', 'baseline'))
                checked = next(f for f in result['files'] if f['run'] == selected['run'] and f['name'] == selected['output'])
                label = 'Inspect CSV · ' + checked['target'] + ' · ' + checked['name']
                pair = panel.get_by_role('group', name='Compare validation predictions')
                change = selected['reference'] + ' · ' + selected['output'] + ' · ' + selected['run'][:8]
                control = baseline['reference'] + ' · ' + baseline['output'] + ' · ' + baseline['run'][:8]
                pair.get_by_label('Changed output', exact=True).select_option(label=change)
                pair.get_by_label('Baseline output', exact=True).select_option(label=control)
                pair.get_by_role('button', name='Choose columns').press('Enter')
                page.get_by_role('table', name='Output preview').wait_for()
                page.get_by_label('Case ID', exact=True).wait_for()
                page.get_by_role('button', name='Back to study', exact=True).press('Enter')
                rows.get_by_text('18 improved · 2 regressed', exact=False).wait_for()
                assert pair.get_by_label('Changed output').evaluate('s => s.selectedOptions[0].text') == change
                assert pair.get_by_label('Baseline output').evaluate('s => s.selectedOptions[0].text') == control
                assert calls.count('resume') == 1 and calls.count('output_table') == 1
                # A late response for a previous selection cannot restore its study or rows.
                held = []
                page.route('**/api/project/resume', lambda route: held.append(route), times=1)
                select(saved)
                with page.expect_request('**/api/project/resume'):
                    actions.get_by_role('button', name='Check validation', exact=True).press('Enter')
                select(folder.parent / 'HANDOFF.md')
                actions.get_by_text('HANDOFF.md', exact=True).wait_for()
                with page.expect_response('**/api/project/resume'):
                    held.pop().continue_()
                assert not rows.count() and not panel.count()
                assert 'HANDOFF.md' in actions.inner_text()
                # Also exercise a side file from Overview. Simulate a checkout that has
                # only a Git handoff, retaining the real saved file and verification.
                def handoff_only(route):
                    route.fulfill(json={'decision': None, 'handoff': {
                        'commit': '1' * 40, 'text': '# Study with a separate receipt'}})

                page.route('**/api/project/saved_case', handoff_only)
                page.get_by_role('link', name='Overview', exact=True).press('Enter')
                card = page.get_by_role('region', name='Git handoff')
                card.get_by_label('Separate receipt file').set_input_files(saved)
                assert calls.count('resume') == 2
                with page.expect_response('**/api/project/resume') as checked:
                    card.get_by_role('button', name='Check validation', exact=True).press('Enter')
                assert checked.value.json()['table'] == result['table']
                card.get_by_role('region', name='Saved CSV view').get_by_text(
                    '18 improved · 2 regressed', exact=False).wait_for()
                assert calls.count('resume') == 3
                card.get_by_role('button', name=label, exact=True).press('Enter')
                page.get_by_role('table', name='Output preview').wait_for()
                page.get_by_role('button', name='Back to study', exact=True).press('Enter')
                card.get_by_role('region', name='Saved CSV view').wait_for()
                assert calls.count('resume') == 3 and calls.count('output_table') == 2
            else:
                assert result['state'] == 'needs-build' and result['table'] is None
                assert not page.get_by_role('button', name='Inspect CSV', exact=False).count()
                panel.get_by_role('button', name='Review validation rebuild').press('Enter')
                page.locator('#aside .plan-view').wait_for()
                assert calls.count('resume') == 1
        else:
            root = folder.parent.parent
            linked, handoff = root / 'docs/quarter-step-validation.md', root / 'HANDOFF.md'
            page.evaluate("""() => {
                const read = File.prototype.arrayBuffer;
                window.reads = [];
                File.prototype.arrayBuffer = function() {
                    reads.push(this.name);
                    return read.call(this);
                };
            }""")
            result = inspect(client, linked)
            output.get_by_text('Final undeclared', exact=True).wait_for()
            assert '72 observation rows' in output.inner_text() and linked.name in output.inner_text()
            assert len(result['count_checks']) == 6
            assert output.inner_text().count('3/4 passed') == output.inner_text().count('2/4 passed') == 2
            assert not actions.get_by_role('button', name='Check validation and final').is_visible()
            expand = output.get_by_text('Inspect 4 shared input runs', exact=True)
            expand.press('Enter')
            assert all(s['run'] in output.inner_text() for s in result['shared_inputs']['shared'])
            for width, height in ((1366, 768), (480, 852)):
                page.set_viewport_size({'width': width, 'height': height})
                open_file.evaluate("el => el.scrollIntoView({block:'start'})")
                assert output.evaluate('el => el.scrollWidth <= el.clientWidth')
                page.screenshot(path=shots / f'train-{width}.png', animations='disabled')
            page.set_viewport_size({'width': 1366, 'height': 768})
            initial = output.inner_text()
            initial_node = output.element_handle()
            full = inspect(client, handoff, True)
            output.get_by_text('Final matched', exact=True).wait_for()
            assert full['receipt_check']['all_files_matched'] and '360 observation rows' in output.inner_text()
            def previous(name):
                page.get_by_role('button', name='Previous check · ' + name, exact=True).press('Enter', timeout=2500)

            output.get_by_text('Inspect 4 shared input runs', exact=True).press('Enter')
            original = output.inner_text()
            start = len(calls)
            previous(linked.name)
            assert output.evaluate('(node, first) => node === first', initial_node)
            assert output.inner_text() == initial and expand.evaluate('e => e.parentElement.open')
            previous(handoff.name)
            assert output.inner_text() == original
            page.set_viewport_size({'width': 480, 'height': 852})
            assert page.locator('.case-note .filters').first.evaluate('e => e.scrollWidth <= e.clientWidth')
            page.set_viewport_size({'width': 1366, 'height': 768})
            assert page.evaluate('reads') == [linked.name, handoff.name]
            assert not set(calls[start:]).intersection(('resume', 'products', 'open_case_note', 'output_table'))
            page.screenshot(path=shots / 'return-report.png')
            select(handoff)
            page.get_by_text('Read selected file', exact=True).press('Enter')
            assert calls.count('resume') == 2 and '360 observation rows' not in output.inner_text()
            first = inspect(client, handoff)
            output.get_by_text('Final omitted', exact=True).wait_for()
            assert not first['receipt_check']['all_files_matched'] and linked.name not in output.inner_text()
            assert calls.count('resume') == 3
            validation_only = output.inner_text()
            # Identical names must never substitute one scope or file for another.
            previous(handoff.name)
            assert 'Final matched' in output.inner_text()
            previous(handoff.name)
            assert 'Final omitted' in output.inner_text()
            # A plain JSON receipt from the same selected targets has no study decision.
            receipt = client.evidence(result['validation'])
            with page.expect_response('**/api/project/resume') as reply:
                page.get_by_label('Report file').set_input_files(
                    dict(name='local.json', mimeType='application/json', buffer=json.dumps(receipt).encode()))
                actions.get_by_role('button', name='Check validation', exact=True).press('Enter')
            assert reply.value.ok
            output.get_by_text('Selected file · local.json', exact=True).wait_for()
            assert '72 observation rows' in output.inner_text() and calls.count('resume') == 4
            previous(handoff.name)
            assert 'Final omitted' in output.inner_text()
            previous('local.json')
            assert '72 observation rows' in output.inner_text()
            with page.expect_response('**/api/project/resume') as recheck:
                actions.get_by_role('button', name='Check validation', exact=True).press('Enter')
            assert recheck.value.ok and calls.count('resume') == 5
            output.get_by_text('Final undeclared', exact=True).wait_for()
            # A recheck in flight cannot be restored or replace the next selection.
            held = []
            page.route('**/api/project/resume', lambda route: held.append(route), times=1)
            with page.expect_request('**/api/project/resume'):
                actions.get_by_role('button', name='Check validation', exact=True).press('Enter')
            select(linked)
            actions.get_by_text(linked.name, exact=True).wait_for()
            with page.expect_response('**/api/project/resume'):
                held.pop().continue_()
            previous(handoff.name)
            assert output.inner_text() == validation_only
            assert not page.get_by_role('button', name='Previous check', exact=False).count()
            # A refused document cannot take the place of the earlier result either.
            page.get_by_label('Report file').set_input_files(
                dict(name='invalid.json', mimeType='application/json', buffer=b'{}'))
            with page.expect_response('**/api/project/resume') as invalid:
                actions.get_by_role('button', name='Check validation', exact=True).press('Enter')
            assert invalid.value.status == 400
            output.locator('.failure').wait_for()
            select(linked)
            page.get_by_role('button', name='Previous check · HANDOFF.md', exact=True).wait_for()
            page.evaluate("window.dispatchEvent(new CustomEvent('tuldok-session'))")
            output.wait_for(state='detached')
            assert not page.get_by_text('Read selected file', exact=True).count()
            assert not page.get_by_role('button', name='Previous check', exact=False).count()
            assert calls.count('resume') == 7
        assert before == client.call('runs')
    assert calls.count('output_table') == (2 if saved.exists() and before['runs'] else 0)
    assert not set(calls).intersection(('request_build', 'approve_build', 'save', 'open_case_note'))
    assert not errors, errors
