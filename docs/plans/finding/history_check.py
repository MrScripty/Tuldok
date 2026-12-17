"""Exercise the saved study from a signed-in Lab Overview after build, change and rollback."""
import json
import subprocess


def check(page, folder, shots):
    def command(*args):
        result = subprocess.run(['tu', 'saved-case', folder, *args], check=True, stdout=subprocess.PIPE)
        return json.loads(result.stdout)

    page.set_default_timeout(20000)
    key = command()['study']['checksum']
    listing = command('--check', key, '--history')
    current, other, earlier = listing['history']
    assert current['commit'] == earlier['commit'] != other['commit']
    assert current['runs'][0]['current'] and not earlier['runs'][0]['current']
    assert current['runs'][0]['producer'] == 'cited-run'
    assert earlier['runs'][0]['producer'] == 'different-run'
    verified = command('--check', key, '--from-plan', earlier['plan_id'])
    result = verified['study']['comparison']
    assert result['state'] == 'matched' and 'review' not in result['plan']
    assert result['files'][0]['run'] == earlier['runs'][0]['run']
    endpoint = '**/api/project/saved_case'
    page.get_by_role('link', name='Train', exact=True).press('Enter')
    page.get_by_role('button', name='Open study or receipt', exact=True).wait_for()
    seen = []
    page.on('request', lambda r: seen.append(r.post_data_json) if r.url.endswith('/saved_case') else None)
    page.set_viewport_size(dict(width=1280, height=720))
    page.get_by_role('link', name='Overview', exact=True).press('Enter')
    toggle = page.get_by_text('Browse local builds', exact=True)
    toggle.wait_for()
    assert seen == [{}], seen
    with page.expect_response(endpoint) as records:
        toggle.press('Enter')
    assert records.value.json() == listing
    panel = page.locator('.study-history')
    verify = panel.get_by_role('button', name='Verify selected builds')
    verify.wait_for()
    assert verify.is_disabled()
    cited = panel.get_by_role('checkbox', name='plan ' + current['plan_id'][:8])
    assert 'Cited run' in cited.locator('..').inner_text()
    assert current['runs'][0]['run'] in panel.inner_text()
    bad = panel.get_by_role('checkbox', name='plan ' + other['plan_id'][:8])
    good = panel.get_by_role('checkbox', name='plan ' + earlier['plan_id'][:8])
    assert 'Different run' in good.locator('..').inner_text()
    bad.press('Space')
    assert not any('from_plans' in args for args in seen)
    with page.expect_response(endpoint) as refusal:
        verify.press('Enter')
    assert not refusal.value.ok
    panel.locator('.failure').wait_for()
    assert 'shear_transfer.py' in panel.locator('.failure').inner_text()
    print('Refused', panel.locator('.failure').inner_text())
    assert bad.is_checked()
    bad.press('Space')
    assert not panel.locator('.failure').count()
    good.press('Space')
    panel.screenshot(path=shots / 'plans.png', animations='disabled')
    assert panel.evaluate('p => p.scrollWidth <= p.clientWidth')
    with page.expect_response(endpoint) as match:
        verify.press('Enter')
    assert match.value.json() == verified
    panel.get_by_text('The local outputs match the receipt.', exact=True).wait_for()
    panel.get_by_text('Different run · A file match alone', exact=False).wait_for()
    shared = panel.get_by_role('region', name='Input history')
    shared.get_by_text('Shared input runs', exact=True).wait_for()
    row, = result['input_history']
    assert row['state'] == 'shared'
    assert row['run'] == earlier['runs'][0]['run'] and row['cited_run'] == current['runs'][0]['run']
    assert [(i['reference'], i['selected_depth'], i['cited_depth']) for i in row['shared']] == [
        ('datasets/shear-wave-v2-train', 1, 1), ('steps/shear-wave-v2-recorder', 2, 2)]
    for item in row['shared']:
        shared.get_by_text(item['run'], exact=True).wait_for()
    page.set_viewport_size(dict(width=480, height=780))
    assert panel.evaluate('p => p.scrollWidth <= p.clientWidth')
    shared.screenshot(path=shots / 'shared-compact.png', animations='disabled')
    page.set_viewport_size(dict(width=1680, height=1050))
    panel.get_by_text('Sources and runs', exact=True).press('Enter')
    assert earlier['runs'][0]['run'] in panel.inner_text()
    assert panel.evaluate('p => p.scrollWidth <= p.clientWidth')
    assert not panel.locator('.linked-report button').count()
    panel.screenshot(path=shots / 'selected.png', animations='disabled')
    toggle.press('Enter')
    toggle.press('Enter')
    assert good.is_checked()
    assert [a['from_plans'] for a in seen if 'from_plans' in a] == [[other['plan_id']], [earlier['plan_id']]]
    assert sum(a.get('history', False) for a in seen) == 1
    good.press('Space')
    cited.press('Space')
    verify.press('Enter')
    panel.get_by_text('Cited run · A file match alone', exact=False).wait_for()
    assert not panel.get_by_text('Different run · A file match alone', exact=False).count()
    assert not shared.count()

    compared = command('--check', key, '--from-plan', current['plan_id'], '--against-plan', earlier['plan_id'])
    pair = compared['study']['pair']
    assert pair['agree'] and pair['first']['state'] == pair['second']['state'] == 'matched'
    assert [entry['run'] for entry in pair['inputs'][0]['shared']] == [entry['run'] for entry in row['shared']]
    panel.get_by_role('button', name='Compare two selections').press('Enter')
    compare = panel.get_by_role('button', name='Compare selections', exact=True)
    compare.wait_for()
    assert compare.is_disabled()
    second = panel.get_by_role('group', name='Second selection')
    second.get_by_role('checkbox', name='plan ' + earlier['plan_id'][:8]).press('Space')
    assert not any('against_plans' in args for args in seen)
    with page.expect_response(endpoint) as response:
        compare.press('Enter')
    assert response.value.json() == compared
    report = panel.get_by_role('region', name='Validation build comparison')
    report.get_by_text('Selections agree', exact=True).wait_for()
    for key in ('first', 'second'):
        assert pair['files'][0][key]['run'] in report.inner_text()
    assert 'No scientific objective was assessed.' in report.inner_text()
    report.get_by_text('Shared input runs', exact=True).wait_for()
    for width in (1280, 480):
        page.set_viewport_size(dict(width=width, height=1200 if width == 480 else 800))
        report.evaluate("node => node.scrollIntoView({block: 'center'})")
        assert panel.evaluate('p => p.scrollWidth <= p.clientWidth')
        report.screenshot(path=shots / f'pair-{width}.png', animations='disabled')
    report.get_by_text('Plan IDs and SHA-256 digests').press('Enter')
    assert pair['files'][0]['expected'] in report.inner_text()
    assert panel.evaluate('p => p.scrollWidth <= p.clientWidth')
    second.get_by_role('checkbox', name='plan ' + earlier['plan_id'][:8]).press('Space')
    assert not report.count() and compare.is_disabled()
    panel.get_by_role('button', name='Return to one selection').press('Enter')
    verify.wait_for()
    assert cited.is_checked()
    assert sum('against_plans' in args for args in seen) == 1


def check_predictions(page, folder, shots, *, empty):
    """Open the paired digit view with either both producers or a clean store."""
    from tuldok_project import v1
    page.set_default_timeout(20000)
    with v1.Project(folder) as client:
        before = client.call('runs')
        key = client.saved_case()['study']['checksum']
        plans = client.saved_case(check=key, history=True)['history']
        panel = page.locator('.study-history')
        toggle = panel.locator('summary').first
        toggle.press('Enter')
        if empty:
            assert not plans
            panel.get_by_text('No successful committed builds', exact=False).wait_for()
            assert not panel.get_by_role('checkbox').count()
        else:
            plan, = plans
            option = panel.get_by_role('checkbox')
            option.press('Space')
            with page.expect_response('**/api/project/saved_case') as reply:
                panel.get_by_role('button', name='Verify selected builds').press('Enter')
            expected = client.saved_case(check=key, from_plans=[plan['plan_id']], view=True)
            assert reply.value.json() == expected
            inputs = expected['study']['comparison']['shared_inputs']
            assert inputs['state'] == 'shared'
            shared, = inputs['shared']
            assert shared['reference'] == 'steps/data'
            toggle_inputs = panel.get_by_text('Inspect 1 shared input run', exact=True)
            toggle_inputs.press('Enter')
            assert shared['run'] in panel.locator('.shared-runs').inner_text()
            toggle_inputs.press('Space')
            rows = panel.get_by_role('region', name='Saved CSV view')
            rows.get_by_text('18 improved · 2 regressed', exact=False).wait_for()
            assert 'Controls before filtering' in rows.inner_text()
            assert len(expected['study']['comparison']['table']['rows']) == 2
            rows.screenshot(path=shots / 'paired.png', animations='disabled')
            panel.get_by_role('button', name='Refresh build list').press('Enter')
            option.wait_for()
            assert not option.is_checked() and not rows.count()
        assert client.call('runs') == before
