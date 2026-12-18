"""Exercise keyboard study selection and the return to checked evidence in a signed-in Lab workspace."""
from tuldok_project import v1


def check(page, folder, shots):
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.set_default_timeout(12000)
    card = page.get_by_role('region', name='Git handoff')
    note = folder.parent.parent / 'docs/quarter-step-validation.md'
    choose = card.get_by_role('button', name='Check another receipt')
    summary = card.get_by_text('Inspect 4 shared input runs', exact=True)
    local = card.get_by_role('group', name='Local receipt', exact=True)
    target = 'exp_equal_duration_quarter_91db0cba712c65b4'

    def inspect():
        with page.expect_file_chooser() as dialog:
            choose.press('Enter')
        dialog.value.set_files(note)
        with page.expect_response('**/api/project/resume'):
            local.get_by_role('button', name='Check validation', exact=True).press('Enter')
        summary.press('Enter')

    def tab(name):
        page.locator(f'[data-tab="{name}"]').press('Enter')
        page.locator(f'[data-tab="{name}"][aria-current]').wait_for()

    with v1.Project(folder) as client:
        before = client.call('runs')
        card.wait_for()
        page.locator('.ov-row').first.wait_for()
        inspect()
        answer = card.get_by_role('region', name='Local receipt check')
        original = answer.inner_text()
        assert '72 observation rows' in original and 'recipes/shear-grid-time' in original
        tab('benchmarks')
        options = page.get_by_role('combobox', name='Benchmark', exact=True)
        options.wait_for()
        index, current = options.evaluate('(s, v) => [Array.from(s.options).findIndex(o => o.value === v), s.selectedIndex]', target)
        assert index >= 0 and current >= 0
        print('Keyboard selection', current, 'to', index)
        # Move to the target by native keyboard navigation, with no synthetic change events.
        options.press('Alt+ArrowDown')
        page.keyboard.press('Home')
        for _ in range(index):
            page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        page.wait_for_function('v => document.querySelector("select[data-key=benchmark]")?.value === v', arg=target)
        page.get_by_role('heading', name='Equal-duration endpoints · quarter validation', exact=True).first.wait_for()
        print('Opened', options.input_value())
        tab('overview')
        card.wait_for()
        page.locator('.ov-row').first.wait_for()
        print('Returned', calls.count('resume'), 'checks,', calls.count('saved_case'), 'note reads, retained', bool(summary.count()))
        assert client.call('runs') == before
        assert calls.count('resume') == 1 and summary.count() == 1 and original == answer.inner_text()
        assert 'Last file check' in original
        tab('benchmarks')
        # Exercise the session replacement event while the owner card is detached.
        page.evaluate("window.dispatchEvent(new CustomEvent('tuldok-session'))")
        tab('overview')
        choose.wait_for()
        assert summary.count() == 0
        inspect()
        tab('benchmarks')

        def changed_revision(route):
            reply = route.fetch()
            data = reply.json()
            data['handoff']['commit'] = '0' * 40
            route.fulfill(response=reply, json=data)

        page.route('**/api/project/saved_case', changed_revision, times=1)
        tab('overview')
        choose.wait_for()
        assert 'Git 0000000000' in card.inner_text()
        assert summary.count() == 0 and calls.count('resume') == 2
        assert before == client.call('runs')
        assert not set(calls).intersection(('save', 'request_build', 'approve_build'))
        assert not errors, errors
