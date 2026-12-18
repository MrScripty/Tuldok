"""Use a paired result and its explanation without copying either study's producing IDs."""
import json
import subprocess
import sys

from tuldok_project import v1

PROSE = dict(reasoning='Keep uniform voting. Case 1242 lost a correct tie under weighting.',
             limitation='One post-selected mistake on one validation split.',
             next_experiment='Prespecify matched development splits and count overturned correct ties.')


def check(page, folder, shots):
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]) if '/api/project/' in req.url else None)
    page.set_default_timeout(7000)

    def button(label):
        return page.get_by_role('button', name=label, exact=True)

    def choose(label):
        return page.get_by_role('checkbox', name=label, exact=True)

    def open_decision(path):
        with page.expect_file_chooser() as picker:
            button('Choose file').press('Enter')
        picker.value.set_files(path)
        button('Check validation').press('Enter')
        page.get_by_text(PROSE['reasoning'], exact=True).wait_for()

    with v1.Project(folder) as client:
        before = client.call('runs')
        entries = [n for n in v1.read_experiment_notes(folder)['notes'] if n.get('study')]
        pair, = [n for n in entries if 'compare' in n['study']['view']]
        diag, = [n for n in entries if n != pair]
        pins = [dict(note=n['path'].split('/')[-1], check=n['study']['checksum']) for n in entries]
        page.locator('.ov-row').first.wait_for()
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        button('Open report').press('Enter')
        button(diag['study']['question']).press('Enter')
        button('Check validation study and show rows').press('Enter')
        button('Open report · ' + pair['study']['question']).press('Enter')
        button('Check validation study and show rows').press('Enter')
        page.get_by_label('Exact case ID').fill('1242')
        page.get_by_label('Exact case ID').press('Enter')
        for key, value in zip(['Decision and reasoning', 'Limitation', 'Next experiment'], PROSE.values()):
            page.get_by_label(key, exact=True).fill(value)
        checks = [choose('Cite study · ' + n['study']['question']) for n in entries]
        checks[0].wait_for()
        assert all(not box.is_checked() for box in checks)
        assert calls.count('experiment_notes') == 1 and calls.count('resume') == 2
        assert 'saved_case' not in calls[calls.index('experiment_notes'):]
        for box in checks:
            box.press('Space')
        assert all(box.is_checked() for box in checks)
        assert 'case_note' not in calls
        page.set_viewport_size({'width': 480, 'height': 852})
        assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
        page.set_viewport_size({'width': 1280, 'height': 1024})
        page.locator('.case-note').filter(has=button('Preview validation note')).screenshot(
            path=shots / 'cite-studies.png', animations='disabled')
        preview = page.get_by_label('Markdown preview')
        with page.expect_response('**/api/project/case_note') as response:
            button('Preview validation note').press('Enter')
        args = response.value.request.post_data_json
        assert args['studies'] == pins
        text = client.case_note(**args)
        assert preview.input_value() == text
        checks[1].press('Space')
        assert not preview.count() and not button('Download case note').count()
        checks[1].press('Space')
        button('Preview validation note').press('Enter')
        with page.expect_download() as draft:
            button('Download case note').press('Enter')
        path = shots / 'validation-case.md'
        draft.value.save_as(path)
        assert path.read_text() == text
        case = client.open_case_note(text)
        assert case['observation'] == dict(paired=360, unpaired=0, baseline_errors=11, selected_errors=12,
                                            outcome='regressed')
        assert case['page']['rows'] == [['1242', '1', '1', '2', 'regressed']]
        raw = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'open-case-note', folder, path])
        assert json.loads(raw) == case
        button('Back to study').press('Enter')
        calls.clear()
        open_decision(path)
        assert calls.count('resume') == 1 and 'saved_case' not in calls
        for ref, entry in zip(case['selection']['studies'], entries, strict=True):
            with page.expect_response('**/api/project/saved_case') as response:
                button('Check study · ' + ref['note']).press('Enter')
            assert response.value.request.post_data_json == ref
            expected = client.saved_case(**ref)
            assert response.value.json() == expected
            result = expected['study']['comparison']
            assert result['state'] == 'matched' and result['coverage']['final'] == 'undeclared'
            assert len(result['files']) == (2 if entry == pair else 5)
            page.get_by_role('region', name='Saved CSV view').wait_for()
            button('Back to decision').press('Enter')
            page.get_by_text(PROSE['reasoning'], exact=True).wait_for()
        assert calls.count('saved_case') == 2 and calls.count('resume') == 1

        def replace_checksum(route):
            args = dict(route.request.post_data_json, check='0' * 64)
            route.fulfill(response=route.fetch(post_data=args))

        page.route('**/api/project/saved_case', replace_checksum, times=1)
        button('Check study · ' + pins[1]['note']).press('Enter')
        page.get_by_text('The saved decision changed.', exact=False).wait_for()
        button('Back to decision').press('Enter')
        page.get_by_text(PROSE['reasoning'], exact=True).wait_for()
        assert calls.count('saved_case') == 3 and calls.count('resume') == 1
        assert not set(calls).intersection(('output_figure', 'output_table', 'approve_build', 'request_build', 'save'))
        assert client.call('runs') == before and not errors, errors
