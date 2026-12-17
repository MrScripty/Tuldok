"""Keep one active benchmark case through a view change, including a delayed response."""
from coverage_check import check as open_benchmark


def check(page, folder, shots):
    errors, calls, pending = [], [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.route('**/api/project/inspect_cases', lambda route: pending.append(route))
    open_benchmark(page, folder, shots)
    panel = page.get_by_role('region', name='Research assessment')
    page.locator('.bench-iv').first.wait_for()
    page.set_default_timeout(8000)
    toggle = page.get_by_role('button', name='Table view', exact=True)

    def redraw():
        pressed = toggle.get_attribute('aria-pressed')
        toggle.evaluate('button => button.click()')
        page.locator('[data-key="tables"][aria-pressed="' + ('false' if pressed == 'true' else 'true') + '"]').wait_for()

    misses = panel.get_by_text('Inspect 10 of 12 misses', exact=True)
    misses.press('Enter')
    for index, label in enumerate(['n26-m2-a13-64-axial', 'Maximum ']):
        button = panel.get_by_role('button', name=label).first
        with page.expect_request('**/api/project/inspect_cases'):
            button.press('Enter')
        redraw()
        assert button.is_visible() and button.get_attribute('aria-expanded') == 'true', label
        assert button.evaluate('b => b === document.activeElement')
        with page.expect_response('**/api/project/inspect_cases') as result:
            pending.pop().continue_()
        answer = result.value.json()
        run = answer['lineage'][0]['run']
        detail = panel.locator('.checked-case:visible')
        detail.get_by_text(run, exact=False).first.wait_for()
        redraw()
        assert run in detail.inner_text()
        assert button.evaluate('b => b === document.activeElement')
        button.press('Space')
        button.press('Enter')
        assert run in detail.inner_text()
        assert calls.count('inspect_cases') == index + 1 and calls.count('assess') == 1
        button.press('Enter')
    page.evaluate("window.TuldokProject.forget(['assess'])")
    with page.expect_response('**/api/project/assess'):
        redraw()
    panel.get_by_text('Inspect 10 of 12 misses', exact=True).wait_for()
    assert not panel.locator('.checked-case:visible').count()
    assert not any(panel.locator('.checked-case').all_inner_texts())
    assert not errors, errors
