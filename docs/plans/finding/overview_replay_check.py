"""Check signed-in Overview against CLI results on the Lab reader copies and retained comparison."""
import json
import subprocess


def check(page, folder, shots):
    root = folder.parent.parent
    receipt = root / 'equal-duration-replay.json'
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.set_default_timeout(30000)
    page.reload()
    card = page.get_by_role('region', name='Git handoff')
    card.wait_for()
    page.locator('.ov-row').first.wait_for()
    validation = card.get_by_role('button', name='Check validation', exact=True)
    full = card.get_by_role('button', name='Check validation and final', exact=True)
    chooser = card.get_by_label('Separate receipt file')
    output = card.get_by_role('region', name='Local receipt check')
    embedded = 'frozen final declared' in card.inner_text()
    card.get_by_role('button', name='Read full handoff').press('Enter')
    collapse = card.get_by_role('button', name='Show summary')
    assert collapse.get_attribute('aria-expanded') == 'true'
    assert calls.count('resume') == 0
    if embedded:
        receipt = root / 'HANDOFF.md'
        assert chooser.count() == 1
        output = card.get_by_role('region', name='HANDOFF.md check')
        assert validation.bounding_box()['y'] < card.locator('table').first.bounding_box()['y']
    else:
        assert chooser.count() == 1 and not full.is_visible()
        choose = card.get_by_role('button', name='Check local files', exact=True)
        assert choose.is_visible()
        assert choose.bounding_box()['y'] < card.locator('table').first.bounding_box()['y']
        if not receipt.exists():
            assert not errors and not validation.is_visible()
            return
        with page.expect_file_chooser() as dialog:
            choose.press('Enter')
        dialog.value.set_files(receipt)
    collapse.press('Space')
    assert calls.count('resume') == 0
    assert full.is_visible() and validation.is_visible()
    count = 0

    def inspect(include_final):
        nonlocal count
        expected = json.loads(subprocess.check_output(
            ['tu', 'resume', folder, receipt, '--json'] + (['--include-final'] if include_final else [])))
        with page.expect_response('**/api/project/resume') as response:
            (full if include_final else validation).press('Enter')
        count += 1
        answer = response.value.json()
        for key in ('state', 'coverage', 'receipt_check', 'files', 'assessments'):
            assert answer[key] == expected[key], key
        assert answer['plan']['counts'] == expected['plan']['counts']
        for panel, status in expected['coverage'].items():
            output.get_by_text(panel.title() + ' ' + status, exact=True).wait_for()
        assert all(target in output.inner_text() for target in expected['plan']['targets'])
        assert calls.count('resume') == count
        return expected

    partial = inspect(False)
    assert partial['coverage']['final'] == 'omitted'
    assert 'Partial' in output.inner_text()
    card.get_by_role('button', name='Read full handoff').press('Space')
    assert 'Partial' in output.inner_text()
    collapse.press('Enter')
    assert calls.count('resume') == count
    complete = inspect(True)
    if complete['state'] == 'needs-build':
        assert complete['coverage'] == {'validation': 'unchecked', 'final': 'unchecked'}
        assert '7 steps' in output.inner_text()
    else:
        assert complete['receipt_check']['all_files_matched'] and complete['plan']['counts']['build'] == 0
        assert len(complete['files']) == 7
        for text in ('3/32 passed · 29 missed', '20/32 passed · 12 missed', '32/32 passed · 0 missed'):
            assert text in output.inner_text()
        output.get_by_text('Inspect 7 files and producing runs', exact=True).press('Enter')
        for row in complete['files']:
            assert row['sha256'] in output.inner_text() and row['run'] in output.inner_text()
        output.get_by_text('Inspect 7 files and producing runs', exact=True).press('Enter')
        misses = output.get_by_text('Inspect 10 of 29 misses', exact=True)
        misses.press('Enter')
        assert len(misses.locator('..').locator('p').all()) == 10
        assert 'measured' in misses.locator('..').inner_text()
        misses.press('Space')
    page.locator('#main').evaluate('node => node.scrollTop = 0')
    page.screenshot(path=shots / 'checked.png')
    page.set_viewport_size({'width': 480, 'height': 852})
    output.evaluate('node => node.scrollIntoView()')
    assert card.evaluate('node => node.scrollWidth <= node.clientWidth')
    page.screenshot(path=shots / 'narrow.png')
    if complete['state'] == 'matched':
        clone = json.loads(receipt.read_bytes())
        clone['runs']['steps/equal-duration-validation']['files']['report'] = '0' * 64

        def select(data):
            chooser.set_input_files(dict(name='test.json', mimeType='application/json', buffer=data))
            assert 'Final matched' not in card.inner_text()

        select(json.dumps(clone).encode())
        assert full.evaluate('button => { button.click(); button.click(); return button.disabled; }')
        output.get_by_text('Validation different', exact=True).wait_for()
        output.get_by_text('Final matched', exact=True).wait_for()
        validation_only = json.loads(receipt.read_bytes())
        validation_only.update(final=[], all_inputs=validation_only['validation_inputs'],
                               runs={ref: validation_only['runs'][ref] for ref in validation_only['validation']})
        select(json.dumps(validation_only).encode())
        full.press('Enter')
        card.get_by_text('Study inputs changed', exact=False).wait_for()
        select(subprocess.check_output(['tu', 'evidence', folder, '--validation', 'steps/equal-duration-validation']))
        full.press('Enter')
        output.get_by_text('Final undeclared', exact=True).wait_for()
        assert 'only covers validation' in output.inner_text()
        select(b'{}')
        full.press('Enter')
        card.locator('.failure').wait_for()
        select(b'x' * (256 * 1024 + 1))
        card.get_by_text('256 KiB', exact=False).first.wait_for()
        assert not full.is_visible()
        count += 4
        chooser.set_input_files(receipt)
        inspect(True)
    assert calls.count('resume') == count
    assert not set(calls).intersection(('request_build', 'approve_build', 'save', 'assess'))
    assert not errors, errors
