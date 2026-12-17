"""Exercise a local file preview on the signed-in merged Lab Overview."""
import json


def check(page, folder, shots):
    linked = folder.parent.parent / 'docs/quarter-step-validation.md'
    calls, errors = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: calls.append(req))
    page.set_default_timeout(12000)
    card = page.get_by_role('region', name='Git handoff')
    card.wait_for()
    page.locator('.ov-row').first.wait_for()
    choose = card.get_by_label('Separate receipt file')
    preview = card.get_by_text('Read selected file', exact=True)
    page.evaluate('''() => {
        const read = File.prototype.arrayBuffer;
        window.reads = [];
        File.prototype.arrayBuffer = async function () {
            reads.push(this.name);
            if (this.name === 'slow.md') await new Promise(resolve => window.release = resolve);
            return read.call(this);
        };
    }''')
    assert not preview.is_visible()
    choose.set_input_files(linked)
    assert page.evaluate('reads') == []
    assert preview.is_visible()
    area = card.locator('.selected-report')
    start = len(calls)
    preview.press('Enter')
    area.get_by_text('Two implementations of the quarter-step validation').wait_for()
    assert 'They do not double the sample size.' in area.inner_text()
    assert 'unchecked' in area.inner_text() and 'fresh validation' in area.inner_text()
    assert not area.locator('img, a, script, iframe').count()
    for width, height in [(1366, 768), (480, 852)]:
        page.set_viewport_size({'width': width, 'height': height})
        preview.evaluate('node => node.scrollIntoView()')
        assert card.evaluate('node => node.scrollWidth <= node.clientWidth')
        page.screenshot(path=shots / f'report-{width}.png')
    preview.press('Space')
    preview.press('Enter')
    assert page.evaluate('reads') == [linked.name]
    assert not [r.url for r in calls[start:] if '/api/project/' in r.url]
    preview.press('Space')
    local = card.get_by_role('group', name='Local receipt', exact=True)
    action = local.get_by_role('button', name='Check validation', exact=True)

    def compare():
        with page.expect_response('**/api/project/resume') as response:
            action.press('Enter')
        assert response.value.request.post_data_json == dict(
            receipt=linked.read_text(), include_final=False, table={'saved': 'if-present', 'offset': 0})
        result = response.value.json()
        assert result['receipt_check']['matched_observation_rows'] == 72
        assert result['coverage'] == {'validation': 'matched', 'final': 'undeclared'}
        assert result['plan']['counts']['build'] == 0
        card.get_by_text('Final undeclared', exact=True).wait_for()

    compare()
    compare()
    assert page.evaluate('reads') == [linked.name]
    choose.set_input_files([])
    assert not preview.is_visible() and 'Final undeclared' not in card.inner_text()
    choose.set_input_files(linked)
    compare()
    preview.press('Enter')
    area.get_by_text('Two implementations of the quarter-step validation').wait_for()
    assert page.evaluate('reads') == [linked.name] * 2

    def select(name, data):
        choose.set_input_files(dict(name=name, mimeType='text/plain', buffer=data))

    select('slow.md', b'# stale preview')
    preview.press('Enter')
    area.get_by_text('Reading file…', exact=True).wait_for()
    literal = json.dumps(dict(note='**plain** <img src="bogus">'))
    select('test.json', literal.encode())
    preview.press('Enter')
    area.locator('pre').wait_for()
    page.evaluate('release()')
    assert area.locator('pre').text_content() == literal
    assert 'stale preview' not in card.inner_text()
    select('external.md', b'[text](https://example.invalid) ![image](image.png)')
    preview.press('Enter')
    area.locator('.card-md').wait_for()
    assert not area.locator('a, img, script, iframe').count()
    select('big.md', b'# large' + b'x' * 32768)
    preview.press('Enter')
    area.locator('pre').wait_for()
    select('invalid.md', b'\xff')
    preview.press('Enter')
    area.locator('.failure').wait_for()
    assert 'UTF-8' in area.inner_text()
    select('oversized.md', bytes(256 * 1024 + 1))
    assert not preview.is_visible() and not action.is_visible()
    assert '256 KiB' in card.inner_text()
    assert page.evaluate('reads') == [linked.name] * 2 + [
        'slow.md', 'test.json', 'external.md', 'big.md', 'invalid.md']
    assert len([r for r in calls if r.url.endswith('/api/project/resume')]) == 3
    page.get_by_role('link', name='Train', exact=True).click()
    page.get_by_role('button', name='Open study or receipt', exact=True).wait_for()
    for label, data, message in [('Validation note file', b'\xff', 'UTF-8'),
                                 ('Study or receipt file', bytes(256 * 1024 + 1), '256 KiB')]:
        page.get_by_label(label).set_input_files(dict(name='local.md', mimeType='text/markdown', buffer=data))
        page.locator('.case-note .failure').filter(has_text=message).first.wait_for()
    assert page.evaluate('reads').count('local.md') == 1
    assert not [r for r in calls if r.url.endswith('/api/project/open_case_note')]
    assert len([r for r in calls if r.url.endswith('/api/project/resume')]) == 3
    assert not errors, errors
