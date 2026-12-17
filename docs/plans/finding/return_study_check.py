"""Return the Digits study at 47755c8 to its case without starting a job."""
import subprocess
import sys

from tuldok_project import v1


def check(page, folder, shots):
    files = {p: p.read_bytes() for p in (folder / 'notes').glob('*.md')}
    case = folder / 'notes/validation-case.md'
    study, = case.parent.glob('exp_repeated*.md')
    record = v1.read_decision(folder, note=study.name)['study']
    args = dict(from_study=study.name, check=record['checksum'])
    expected = v1.followup_from_study(folder, case.read_text(), **args)
    assert expected == subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'case-followup',
                                               folder, case, '--from-study', study.name, '--check', args['check']],
                                              text=True)
    errors, calls = [], []
    page.set_default_timeout(7500)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda r: calls.append(r.url.rsplit('/', 1)[-1]) if '/api/project/' in r.url else None)

    def button(label):
        return page.get_by_role('button', name=label, exact=True)

    with v1.Project(folder) as client:
        runs = client.call('runs')
        button('Check local evidence').press('Enter')
        page.get_by_text('Record a follow-up', exact=True).press('Enter')
        manual = page.get_by_label('What happened', exact=True)
        manual.fill('Private draft')
        assert 'experiment_notes' not in calls
        button('Choose a completed study').press('Enter')
        choose = button(record['question'])
        choose.press('Enter')
        assert not manual.is_visible()
        preview = page.get_by_label('Markdown preview', exact=True)
        with page.expect_response('**/api/project/case_followup') as reply:
            button('Preview follow-up').press('Enter')
        assert reply.value.request.post_data_json == dict(receipt=case.read_text(), **args)
        assert reply.value.json()['markdown'] == expected
        assert preview.input_value() == expected
        page.set_viewport_size({'width': 480, 'height': 850})
        assert page.locator('#main').evaluate('el => el.scrollWidth <= el.clientWidth')
        page.set_viewport_size({'width': 1366, 'height': 850})
        page.locator('.case-followup[open]').screenshot(path=shots / 'return-study.png', animations='disabled')
        button('Write my own report').press('Enter')
        assert manual.input_value() == 'Private draft'
        assert not preview.count() and not button('Download case note').count()
        button('Choose a completed study').press('Enter')
        choose.press('Enter')
        assert calls.count('experiment_notes') == 1

        def stale(route):
            payload = dict(route.request.post_data_json, check='0' * 64)
            route.fulfill(response=route.fetch(post_data=payload))

        page.route('**/api/project/case_followup', stale, times=1)
        button('Preview follow-up').press('Enter')
        page.get_by_text('The saved decision changed.', exact=False).wait_for()
        assert not preview.count() and not button('Download case note').count()
        button('Preview follow-up').press('Enter')
        with page.expect_download() as download:
            button('Download case note').press('Enter')
        dest = shots / 'returned.md'
        download.value.save_as(dest)
        assert dest.read_text() == expected
        linked = client.resume(dest.read_text(), followup=1)
        assert linked.pop('citation')['path'] == study.relative_to(folder.parent).as_posix()
        assert linked == client.resume(study.read_text())
        assert linked['plan']['prerequisites'] == {'DATA': 'file'}
        assert linked['state'] == 'needs-build' and linked['plan']['counts']['build'] == 1
        assert calls.count('case_followup') == 3
        assert not set(calls).intersection(('resume', 'request_build', 'approve_build', 'save', 'output_table'))
        assert all(p.read_bytes() == raw for p, raw in files.items())
        assert client.call('runs') == runs and not errors, errors
