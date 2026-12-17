"""Scripted validation handoff, using public operations and a signed-in private desktop."""
import json
import subprocess
import sys

import table_check

PROSE = dict(reasoning='Keep the centroid control. Both new misses confuse an eight with a one despite fewer errors overall.',
             limitation='Two regressions on one validation split cannot establish the cause.',
             next_experiment='Inspect the five neighbours of both cases before changing the distance metric.')
LABELS = ['Decision and reasoning', 'Limitation', 'Next experiment']


def author(page, folder, shots, path):
    result = table_check.check(folder)
    table_check.browser_check(page, result, shots)
    for label, content in zip(LABELS, PROSE.values(), strict=True):
        page.get_by_label(label, exact=True).fill(content)
    # Force a redraw before the reply arrives, for both success and refusal.
    held = []
    pattern = '**/api/project/case_note'

    def hold(route):
        held.append((route, route.fetch()))

    page.route(pattern, hold)
    page.get_by_role('button', name='Preview validation note').press('Enter')
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(100)
    (route, reply), = held
    page.get_by_role('button', name='Back to run').press('Enter')
    page.get_by_role('button', name='Inspect CSV · cases').wait_for()
    page.go_back()
    page.get_by_text('Checking committed validation evidence…', exact=True).wait_for()
    route.fulfill(response=reply)
    page.unroute(pattern, hold)
    if result['source']['adopted']:
        page.get_by_text('Select current validation runs', exact=False).first.wait_for()
        assert not page.get_by_role('button', name='Download case note').count()
        return
    preview = page.get_by_label('Markdown preview')
    preview.wait_for()
    text = preview.input_value()
    assert '1279' in text and '1409' not in text and str(folder) not in text
    assert result['source']['run'] in text and result['baseline']['run'] in text
    assert '8,8,1' not in text and 'majority' not in text
    page.screenshot(path=shots / 'decision.png')
    with page.expect_download() as download:
        page.get_by_role('button', name='Download case note').press('Enter')
    assert download.value.suggested_filename == 'validation-case.md'
    download.value.save_as(path)
    assert path.read_text() == text
    page.get_by_label('Limitation', exact=True).fill('Revised')
    assert not preview.count() and not page.get_by_role('button', name='Download case note').count()


def recipient(page, folder, shots, path, expected):
    from tuldok_project import v1

    page.set_default_timeout(15000)
    text = path.read_text()
    with v1.Project(folder) as client:
        before = client.call('runs')
        opened = client.open_case_note(text)
        assert opened == client.call('open_case_note', receipt=text)
        raw = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'open-case-note', folder, path])
        assert json.loads(raw) == opened
        assert opened['state'] == expected, opened['state']
        assert all(opened['selection'][k] == value for k, value in PROSE.items())
        assert opened['observation'] == dict(baseline_errors=27, selected_errors=11, paired=360, unpaired=0,
                                             outcome='regressed')
        page.get_by_role('link', name='Train', exact=True).click()
        calls = []
        page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]) if '/api/project/' in req.url else None)
        with page.expect_file_chooser() as chooser:
            page.get_by_role('button', name='Open report').press('Enter')
        chooser.value.set_files(path)
        preview = page.get_by_text('Read selected file', exact=True)
        preview.press('Enter')
        page.locator('.selected-report').get_by_text('Validation decision', exact=True).wait_for()
        preview.press('Enter')
        assert not set(calls).intersection(('open_case_note', 'resume'))
        with page.expect_response('**/api/project/resume') as reply:
            page.get_by_role('button', name='Check validation', exact=True).press('Enter')
        assert reply.value.json()['decision'] == opened
        for value in PROSE.values():
            page.get_by_text(value, exact=True).wait_for()
        table = page.get_by_role('table', name='Paired predictions')
        if expected == 'needs-build':
            assert opened['page'] is None and not before['runs'] and not table.count()
            page.get_by_text('No matching evidence here yet', exact=False).wait_for()
        else:
            data = opened['page']
            assert all(data[k]['run'] not in text for k in ('source', 'baseline'))
            assert data['rows'] == [['1279', '8', '8', '1', 'regressed']]
            assert table.locator('tbody td').all_inner_texts() == data['rows'][0]
            assert client.resume(text)['plan']['counts']['build'] == 0
        assert page.locator('#main').evaluate('e=>e.scrollWidth <= e.clientWidth')
        page.screenshot(path=shots / ('decision-' + expected + '.png'))
        if opened['page']:
            page.get_by_role('button', name='Explore comparison').press('Enter')
            page.get_by_text('1–1 of 1', exact=True).wait_for()
            assert page.get_by_label('Exact case ID').input_value() == '1279'
            assert table.locator('tbody td').all_inner_texts() == data['rows'][0]
            page.go_back()
            page.get_by_text(PROSE['reasoning'], exact=True).wait_for()
        assert calls.count('resume') == 1 and 'open_case_note' not in calls
        assert not set(calls).intersection(('request_build', 'approve_build', 'save'))
        assert client.call('runs') == before
