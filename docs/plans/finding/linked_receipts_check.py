"""Exercise both local receipt sources on the signed-in merged Lab Overview."""
import json
import subprocess


def check(page, folder, shots):
    root = folder.parent.parent
    original = root / 'HANDOFF.md'
    linked = root / 'docs/quarter-step-validation.md'
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req.url.split('/api/project/')[-1]))
    page.set_default_timeout(15000)
    page.reload()
    card = page.get_by_role('region', name='Git handoff')
    card.wait_for()
    page.locator('.ov-row').first.wait_for()
    assert 'frozen final declared' in card.inner_text()
    choose = card.get_by_role('button', name='Check another receipt')
    assert choose.count() == 1
    chooser = card.get_by_label('Separate receipt file')
    primary = card.get_by_role('group', name='HANDOFF.md', exact=True)
    secondary = card.get_by_role('group', name='Local receipt', exact=True)
    first = card.get_by_role('region', name='HANDOFF.md check')
    second = card.get_by_role('region', name='Local receipt check')
    expand = card.get_by_role('button', name='Read full handoff')
    collapse = card.get_by_role('button', name='Show summary')

    def select():
        with page.expect_file_chooser() as dialog:
            choose.press('Enter')
        dialog.value.set_files(linked)

    def inspect(source, output, file, rows, final):
        args = ['tu', 'resume', folder, file, '--json']
        if final:
            args.append('--include-final')
        expected = json.loads(subprocess.check_output(args))
        action = 'Check validation and final' if final else 'Check validation'
        button = source.get_by_role('button', name=action, exact=True)
        with page.expect_response('**/api/project/resume') as response:
            if final:
                button.press('Enter')
            else:
                assert button.evaluate('''b => {
                    b.click();
                    b.click();
                    return b.disabled && b.closest('.receipt-controls').querySelector('input').disabled;
                }''')
                expand.press('Space')
        answer = response.value.json()
        for key in ('state', 'coverage', 'receipt_check', 'files', 'assessments'):
            assert answer[key] == expected[key], key
        assert answer['plan']['counts'] == expected['plan']['counts']
        assert answer['plan']['counts']['build'] == 0 and answer['receipt_check']['all_files_matched']
        assert answer['receipt_check']['matched_observation_rows'] == rows
        label = file.name if final else 'Selected file · ' + file.name
        output.get_by_text(label, exact=True).wait_for()
        assert str(rows) + ' observation rows' in output.inner_text()
        assert ('Final matched' if final else 'Final undeclared') in output.inner_text()

    expand.press('Enter')
    assert 'docs/' + linked.name in card.inner_text()
    assert not card.locator('a[href], img[src]').count()
    select()
    collapse.press('Space')
    assert calls.count('resume') == 0 and second.inner_text() == ''
    inspect(primary, first, original, 360, True)
    assert calls.count('resume') == 1
    saved = first.inner_text()
    inspect(secondary, second, linked, 72, False)
    collapse.press('Enter')
    assert 'only covers validation' in second.inner_text()
    assert first.inner_text() == saved
    for width, height in [(1366, 768), (480, 852)]:
        page.set_viewport_size({'width': width, 'height': height})
        primary.evaluate('el => el.scrollIntoView()')
        assert card.evaluate('node => node.scrollWidth <= node.clientWidth')
        page.screenshot(path=shots / f'linked-{width}.png')
    for data, message in [(b'\xff', 'UTF-8'), (bytes(256 * 1024 + 1), '256 KiB')]:
        chooser.set_input_files(dict(name='test.md', mimeType='text/markdown', buffer=data))
        assert '72 observation rows' not in second.inner_text()
        if len(data) == 1:
            secondary.get_by_role('button', name='Check validation', exact=True).press('Space')
        else:
            assert not secondary.is_visible()
        second.locator('.failure').wait_for()
        assert message in second.inner_text(), second.inner_text()
        assert first.inner_text() == saved
    assert calls.count('resume') == 2
    assert not set(calls).intersection(('request_build', 'approve_build', 'save', 'assess'))
    assert not errors, errors
