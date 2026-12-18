"""Check the separate-receipt Lab delivery with no published summaries, after full replay."""
import json
import subprocess


def check(page, folder, shots):
    receipt = folder.parent.parent / 'equal-duration-replay.json'
    runs = ['tu', 'runs', folder, '--json']
    before = subprocess.check_output(runs)
    command = ['tu', 'resume', folder, receipt, '--include-final']
    expected = json.loads(subprocess.check_output([*command, '--json']))
    assert len(expected['files']) == 9 and expected['receipt_check']['all_files_matched']
    assert expected['plan']['counts']['build'] == 0
    assert len(expected['assessments']) == 3
    assert all(row['reproduction'] == 'unavailable' and not row['objectives'] for row in expected['assessments'])
    text = subprocess.check_output(command, text=True)
    assert 'All declared files matched' in text
    assert expected['receipt_check']['matched_observation_rows'] == 360
    assert '360 observation rows matched' in text
    assert text.count('Git summary comparison unavailable') == 3
    requests, errors = [], []
    page.on('request', lambda req: requests.append(req.url.split('/api/project/')[-1]))
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    card = page.get_by_role('region', name='Git handoff')
    card.get_by_label('Separate receipt file').set_input_files(receipt)
    with page.expect_response('**/api/project/resume') as checked:
        card.get_by_role('button', name='Check validation and final', exact=True).press('Enter')
    actual = checked.value.json()
    for key in ('assessments', 'files', 'receipt_check', 'coverage'):
        assert actual[key] == expected[key], key
    output = card.get_by_role('region', name='Local receipt check')
    output.get_by_text('Final matched', exact=True).wait_for()
    assert 'All declared files matched' in output.inner_text()
    assert '360 observation rows matched' in output.inner_text()
    assert output.inner_text().count('Git summary comparison unavailable') == 3
    assert output.inner_text().count('No summary is committed for this benchmark.') == 3
    for width in (1366, 480):
        page.set_viewport_size({'width': width, 'height': 852})
        output.evaluate("node => node.scrollIntoView({block:'center'})")
        assert card.evaluate('node => node.scrollWidth <= node.clientWidth')
        page.screenshot(path=shots / f'summary-{width}.png')
    assert requests.count('resume') == 1 and 'assess' not in requests
    page.set_viewport_size({'width': 1366, 'height': 768})
    page.get_by_label('Find a study').fill('equal-duration-final')
    study = page.get_by_role('button', name='Equal duration · final', exact=True)
    page.get_by_role('article').filter(has=study).get_by_text('Unsaved local summary', exact=False).wait_for()
    study.press('Enter')
    section = page.get_by_role('region', name='Research assessment')
    section.get_by_text('Git summary comparison unavailable', exact=True).wait_for()
    assert 'No summary is committed for this benchmark.' in section.inner_text()
    assert requests.count('assess') == 1
    assert not set(requests).intersection(('request_build', 'approve_build', 'save'))
    assert not errors, errors
    assert subprocess.check_output(runs) == before
