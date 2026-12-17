"""Signed-in keyboard path on Lab with local evidence or an empty recipient store."""
from tuldok_project import v1


def check(page, folder, shots):
    calls, errors = [], []
    page.set_default_timeout(12000)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]) if '/api/project/' in req.url else None)

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    with v1.Project(folder) as client:
        before = client.call('runs')
        page.locator('.ov-row').first.wait_for()
        if not before['runs']:
            saved = client.call('saved_case')['study']
            card = page.locator('.saved-decision')
            card.get_by_text(saved['question'], exact=True).first.wait_for()
            assert saved['next_experiment'] in card.text_content()
            assert 'resume' not in calls and not errors
            author, = [n['study'] for n in v1.read_experiment_notes(folder)['notes']
                       if n.get('study') and n['study']['checksum'] != saved['checksum']]
            page.get_by_role('link', name='Train', exact=True).press('Enter')
            with page.expect_response('**/api/project/experiment_notes'):
                button('Open report').press('Enter')
            page.set_viewport_size({'width': 1366, 'height': 768})
            button(saved['question']).focus()
            assert 'Overview decision' in button(saved['question']).locator('..').inner_text()
            page.screenshot(path=shots / 'redirect-choices.png', animations='disabled')
            button(saved['question']).press('Enter')
            button('Back to reports').press('Enter')
            button(author['question']).press('Enter')
            assert not {'resume', 'handoff', 'inspect_cases'}.intersection(calls)
            with page.expect_response('**/api/project/resume') as checked:
                button('Check validation study').press('Enter')
            pending = checked.value.json()
            assert pending['state'] == 'needs-build' and 'study_review' not in pending
            direct = button('Open report · ' + saved['question'])
            direct.focus()
            page.screenshot(path=shots / 'redirect-direct.png', animations='disabled')
            direct.press('Enter')
            page.get_by_role('heading', name=saved['question'], exact=True).wait_for()
            button('Close report').press('Enter')
            assert direct.evaluate('e => e === document.activeElement')
            assert not page.locator('.study-editor').count()
            assert calls.count('resume') == calls.count('experiment_notes') == 1
            assert not client.call('runs')['runs'] and not errors
            return

        study, = [n for n in v1.read_experiment_notes(folder)['notes'] if n.get('study')]
        comparison = client.resume(study['text'], report=True)
        review = comparison['study_review']
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        button('Open report').press('Enter')
        button(study['study']['question']).press('Enter')
        with page.expect_response('**/api/project/resume') as checked:
            button('Check validation study').press('Enter')
        assert checked.value.json()['study_review'] == review
        editor = page.locator('.study-editor')
        editor.locator('summary').press('Enter')
        filename = editor.get_by_label('Study filename', exact=True)
        assert filename.input_value() == 'validation-case.md'
        inputs = {'Research question': 'Does the cadence effect persist?',
                  'What happened': 'Defer grid refinement. The time fit lost accuracy at the finer cadence.',
                  'Evidence': 'Multiplier 2, oblique wave. Absolute continuum L2 rose from 0.21358 to 0.28590.',
                  'Limitation': 'One grid and two cadences with frozen fits.',
                  'Next experiment': 'Review a phase change before execution. Stop after one panel or a failed check.'}
        for label, value in inputs.items():
            editor.get_by_label(label, exact=True).fill(value)
        assert calls.count('resume') == 1 and not {'handoff', 'output_table', 'inspect_cases'}.intersection(calls)
        for width in (480, 1366):
            page.set_viewport_size({'width': width, 'height': 800})
            assert page.locator('#main').evaluate('e => e.scrollWidth <= e.clientWidth')
            editor.locator('summary').evaluate("e => e.scrollIntoView({block:'start'})")
            page.screenshot(path=shots / f'redirect-{width}.png', animations='disabled')
        with page.expect_response('**/api/project/handoff') as preview:
            button('Preview validation study').press('Enter')
        args = preview.value.request.post_data_json
        assert args['review'] == review and args['note'] == 'validation-case.md'
        text = client.handoff(**args)
        assert editor.get_by_label('Markdown preview').input_value() == text
        assert client.resume(text, report=True)['study_review'] == review
        with page.expect_download() as downloaded:
            button('Download study').press('Enter')
        assert downloaded.value.suggested_filename == args['note']
        assert downloaded.value.path().read_bytes() == text.encode()
        filename.fill('another.md')
        assert not button('Download study').count() and not editor.get_by_label('Markdown preview').count()
        assert calls.count('handoff') == calls.count('resume') == 1
        assert client.call('runs') == before and not errors
