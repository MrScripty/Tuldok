"""Exercise a private desktop clone of digits-diagnostics, digits-followup or digits-overlap."""
import json
import subprocess
import sys


def check(page, folder, shots, *, matched=False, reports=0):
    from tuldok_project import v1
    page.set_default_timeout(15000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def press(label):
        page.get_by_role('button', name=label, exact=True).press('Enter')

    def cli(*args):
        return json.loads(subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project',
                                                   'saved-case', folder, *args]))

    with v1.Project(folder) as project:
        recorded = project.saved_case()
        assert recorded == cli()
        note = recorded['decision']
        key = note['checksum']
        assert note['state'] == 'unchecked'
        assert note['validation'] == ['steps/validation', 'steps/baseline']

        def history():
            return [project.call(name) for name in ('runs', 'build_requests', 'definitions', 'status')]

        before = history()
        assert len(before[0]['runs']) == (3 if matched else 0)
        assert not before[1]['requests'] and not before[-1]['unsaved']
        calls = []
        page.on('request', lambda r: calls.append((r.url.split('/')[-1], r.post_data_json))
                if '/api/project/' in r.url else None)
        held = []
        pattern = '**/api/project/summary'
        page.route(pattern, lambda route: held.append(route))
        page.reload(wait_until='domcontentloaded')
        panel = page.get_by_role('region', name='Saved validation decision')
        panel.get_by_text('Case 1279 · regressed · exploratory').wait_for()
        assert len(held) == 1 and calls.count(('saved_case', {})) == 1
        assert 'Reading the project…' in page.locator('#main').inner_text()
        assert 'Local evidence unchecked' in panel.inner_text()
        if reports:
            assert len(note['followups']) == reports
            diagnostic, report = note['followups'][0], note['followups'][-1]
            assert 'Original proposal' in panel.inner_text()
            assert 'Latest follow-up' in panel.inner_text()
            assert 'two of their five' in diagnostic['outcome'] and 'labeled 1' in diagnostic['outcome']
            assert 'cannot establish' in diagnostic['limitation']
            assert 'correctly classified eights' in diagnostic['next_experiment']
            assert '78e4124' in diagnostic['evidence']
            if reports == 2:
                assert 'prediction failed' in report['outcome'] and '44 of 300' in report['outcome']
                assert 'wrong-label votes' in report['next_experiment']
                assert 'bf07c87f' in report['evidence']
            for field in ('outcome', 'limitation', 'next_experiment'):
                assert report[field] in panel.inner_text()
            assert 'check the cited evidence separately' in panel.inner_text()
        else:
            assert 'Proposed next experiment' in panel.inner_text()
        for field in ('reasoning', 'limitation', 'next_experiment'):
            assert note['selection'][field] in panel.inner_text()
        assert '360 paired cases · 0 unpaired' in panel.inner_text()
        assert panel.locator('dt').all_inner_texts() == ['Control · centroid\nsteps/baseline', 'Selected · five\nsteps/validation']
        assert panel.locator('dd').all_inner_texts() == ['27', '11']
        assert not page.get_by_role('button', name='Propose a variant').count()
        held[0].continue_()
        page.unroute(pattern)
        page.wait_for_selector('#needs-btn:enabled')
        page.locator('#main[aria-busy]').wait_for(state='detached')
        with page.expect_response('**/api/project/workspace_refresh'):
            page.evaluate("window.dispatchEvent(new Event('focus'))")
        assert calls.count(('saved_case', {})) == 1
        page.get_by_text('Review your script steps', exact=True).wait_for()
        assert '0 models' not in page.locator('body').inner_text()
        if reports:
            citation = panel.get_by_text('Evidence and run references', exact=True)
            citation.press('Enter')
            assert report['evidence'] in panel.inner_text()
            if reports == 2:
                history_toggle = panel.get_by_text('Earlier reports (1)', exact=True)
                history_toggle.press('Enter')
                assert diagnostic['outcome'] in panel.inner_text()
                panel.get_by_text('Evidence for follow-up 1', exact=True).press('Enter')
                assert diagnostic['evidence'] in panel.inner_text()
                history_toggle.press('Enter')
            assert not panel.locator('a').count()
        for width, height in ((1366, 768), (1920, 1080), (420, 840)):
            page.set_viewport_size(dict(width=width, height=height))
            assert panel.evaluate('e=>e.scrollWidth <= e.clientWidth')
            if width == 1366:
                name = 'case-followup.png' if reports else 'saved-decision.png'
                if reports:
                    panel.evaluate("e=>e.scrollIntoView({block: 'start'})")
                page.screenshot(path=shots / name, animations='disabled')
        page.set_viewport_size(dict(width=1366, height=768))
        with page.expect_response('**/api/project/saved_case') as response:
            press('Check local evidence')
        checked = response.value.json()
        assert checked == project.saved_case(check=key) == cli('--check', key)
        assert calls.count(('saved_case', {'check': key})) == 1
        result = checked['decision']
        if matched:
            assert result['state'] == 'matched'
            rows = page.get_by_role('table', name='Paired predictions').locator('tbody td')
            rows.first.wait_for()
            assert rows.all_inner_texts() == result['page']['rows'][0] == ['1279', '8', '8', '1', 'regressed']
            if reports:
                page.screenshot(path=shots / 'case-followup-match.png', animations='disabled')
            press('Propose a variant')
            page.get_by_label('New step ID', exact=True).fill('review-case')
            page.get_by_label('Question and prediction', exact=True).fill('Does the same vote hold?')
            page.get_by_label('Argument 6', exact=True).fill('1279')
            press('Review variant')
            page.get_by_text('Review steps/review-case', exact=True).wait_for()
            press('Discard proposal')
            assert rows.all_inner_texts() == result['page']['rows'][0]
        else:
            assert result['state'] == 'needs-build'
            page.get_by_text('No matching evidence here yet.', exact=False).wait_for()
            assert not page.get_by_role('button', name='Propose a variant').count()
        if reports:
            assert result['followups'] == note['followups']
            card = page.locator('.decision-card')
            assert report['outcome'] in card.inner_text() and 'check the cited evidence separately' in card.inner_text()
            _draft(page, project, result)
        page.go_back()
        panel.get_by_text('Case 1279 · regressed · exploratory').wait_for()
        assert calls.count(('saved_case', {})) == 2
        assert history() == before and not errors, errors


def _draft(page, project, result):
    """Preview and download a disposable second report. Never write it into the project."""
    page.get_by_text('Record a follow-up', exact=True).press('Enter')
    editor = page.locator('.case-followup')
    fields = dict(outcome='Fixture only <svg onload=alert(1)>', evidence='REPORT.md',
                  limitation='No new observations.', next_experiment='Review the comparison rule.')
    for name, label in zip(fields, ['What happened', 'Evidence and run references', 'Limitation', 'Next question']):
        editor.get_by_label(label, exact=True).fill(fields[name])
    preview = editor.get_by_label('Markdown preview', exact=True)
    button = editor.get_by_role('button', name='Preview follow-up')
    button.press('Enter')
    preview.wait_for()
    assert preview.input_value() == project.case_followup(result['receipt'], **fields)
    fields['limitation'] = 'Fixture only.'
    editor.get_by_label('Limitation', exact=True).fill(fields['limitation'])
    assert not preview.count()
    button.press('Enter')
    with page.expect_download() as exported:
        editor.get_by_role('button', name='Download case note').press('Enter')
    file = exported.value
    assert file.suggested_filename == 'validation-case.md'
    assert file.path().read_text() == project.case_followup(result['receipt'], **fields)
    with page.expect_file_chooser() as chooser:
        page.get_by_role('button', name='Choose file').press('Enter')
    chooser.value.set_files(file.path())
    page.get_by_role('button', name='Check validation', exact=True).press('Enter')
    page.get_by_text(fields['outcome'], exact=True).wait_for()
    assert not page.locator('.decision-card svg').count()
    count = len(result['followups'])
    page.get_by_text(f'Earlier reports ({count})', exact=True).press('Enter')
    page.get_by_text(result['followups'][0]['outcome'], exact=True).wait_for()
