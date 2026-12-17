"""Inspect the single pending request in the isolated, populated proposal fixture."""
from tuldok_project import v1


def check(page, folder, shots, *, decline=None):
    errors, calls = [], []
    page.set_default_timeout(15000)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.rsplit('/', 1)[-1]))
    aside = page.locator('#aside')

    def press(label):
        aside.get_by_role('button', name=label, exact=True).press('Enter')

    with v1.Project(folder) as client:
        before = client.call('runs')
        pending, = client.call('build_requests', state='awaiting-approval')['requests']
        request = pending['id']
        assert not decline or decline == request
        expected = v1.review_request(folder, request)
        pack = expected['experiment']
        assert len(before['runs']) == 7 and len(expected['covers']['products']) == 4
        assert expected['preview']['counts']['build'] == 1 and not expected['runs']
        page.locator('.ov-row').first.wait_for()
        page.get_by_role('link', name='Train', exact=True).press('Enter')
        row = page.locator(f'[data-key="open-request:{request}"]')
        row.press('Enter')
        aside.get_by_text('build request ' + request, exact=True).wait_for()
        assert not aside.get_by_text('Evaluator code', exact=True).count()
        calls.clear()
        with page.expect_response('**/api/project/build_request') as reply:
            press('Review commands and limits')
        assert reply.value.json()['experiment'] == pack
        section = aside.get_by_role('region', name='Committed experiment')
        section.wait_for()
        assert pack['commit'] in section.inner_text()
        aside.get_by_text('Reused runs · 4', exact=True).press('Enter')
        for run in expected['covers']['products'].values():
            aside.get_by_text(run, exact=True).wait_for()
        for kind, label in [('note', 'Experiment note'), ('definition', 'Definition'), ('model', 'Evaluator code')]:
            summary = section.get_by_text(label, exact=True)
            summary.press('Enter')
            source = section.get_by_label(label + ' at the requested revision')
            assert source.text_content() == pack['files'][kind]['text']
            assert not source.locator('*').count()
            if kind == 'model':
                for width in (1366, 480):
                    page.set_viewport_size(dict(width=width, height=920))
                    source.focus()
                    summary.evaluate("e => e.scrollIntoView({block:'center'})")
                    assert section.evaluate('e => e.scrollWidth <= e.clientWidth')
                    page.screenshot(path=shots / f'proposal-{width}.png', animations='disabled')
            summary.press('Enter')
        assert calls.count('build_request') == 1
        assert not set(calls).intersection(('plan', 'approve_build', 'request_build', 'experiment_notes'))
        press('Hide review')
        assert not section.count()
        if decline:
            press('Decline')
            reason = 'Defer execution pending independent review of the evaluator and controls.'
            aside.get_by_label('Reason (optional)').fill(reason)
            with page.expect_response('**/api/project/decline_build') as reply:
                press('Confirm')
            decision = reply.value.json()
            assert decision['state'] == 'declined' and decision['problem'] == reason and decision['id'] == request
            assert client.status(request)['state'] == 'declined'
        assert client.call('runs') == before and not errors, errors
