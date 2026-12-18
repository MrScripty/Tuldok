"""Exercise a signed-in owner on one of the three Git-only Lab deliveries."""
from tuldok_project import v1


def check(page, folder, shots):
    expected = v1.read_decision(folder, include_handoff=True)['handoff']
    operations = []
    errors = []

    def observe(request):
        if '/api/project/' in request.url:
            operations.append(request.url.split('/api/project/')[-1])

    page.on('request', observe)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(30000)
    page.reload()
    page.locator('[data-tab="overview"][aria-current]').wait_for()
    card = page.get_by_role('region', name='Git handoff')
    card.wait_for()
    page.wait_for_selector('#needs-btn:enabled')
    page.wait_for_function("() => !document.querySelector('#main[aria-busy]') && !!document.querySelector('.ov-row')")
    text = card.inner_text()
    assert expected['commit'][:10] in text and 'unchecked' in text
    assert ('frozen final' in text) == bool(expected.get('final'))
    assert 'narrowed' in text and card.locator('table').count() == 0
    page.screenshot(path=shots / 'overview.png')
    card.get_by_role('button', name='Read full handoff').press('Enter')
    assert card.locator('table').count() and not card.locator('a,img,script,iframe').count()
    page.screenshot(path=shots / 'full.png')
    page.set_viewport_size({'width': 480, 'height': 852})
    assert card.evaluate('e => e.clientWidth >= e.scrollWidth')
    page.locator('#main').evaluate('el => el.scrollTop = 0')
    page.screenshot(path=shots / 'narrow.png')
    card.get_by_role('button', name='Show summary').press('Space')
    assert not card.locator('table').count()
    assert operations.count('saved_case') == 1
    assert not set(operations).intersection(('resume', 'request_build', 'approve_build'))

    # Exercise the same renderer with synthetic author text after the real read.
    card.evaluate('''(region, handoff) => {
        const savedDecision = {owner: true, read: Promise.resolve(), value: {handoff}};
        region.replaceWith(window.LabScreens.savedDecision({ui: {savedDecision}}, {}));
    }''', {'commit': expected['commit'], 'text': (
        '# Untrusted report\n\n<script>window.badHandoff=true</script> '
        '[run](javascript:alert(1)) ![image](/do-not-fetch)')})
    card.get_by_text('Untrusted report', exact=True).wait_for()
    assert not card.locator('a,img,script,iframe').count()
    assert not page.evaluate("() => window.badHandoff || performance.getEntriesByType('resource')"
                             ".some(row => row.name.endsWith('/do-not-fetch'))")
    assert not errors, errors
