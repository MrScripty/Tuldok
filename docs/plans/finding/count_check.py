"""Exercise a saved study through the private desktop using the buildable test fixture."""
from unittest.mock import patch

from tuldok_project import replay, v1


def prepare(fixture):
    fixture.build_all()
    # Simulate a miscount by a writer, before the study binds the receipt checksum.
    capture = replay.capture_evidence

    def miscount(*args, **kwargs):
        saved, checked, page = capture(*args, **kwargs)
        assert saved['counts'][1]['count'] == 6
        saved['counts'][1]['count'] = 5
        return saved, checked, page

    study = dict(question='How often did the zero control miss?', outcome='Review the two limits.',
                 evidence='Six validation observations.', limitation='One seed.',
                 next_experiment='Compare a fitted constant.')
    rules = [dict(benchmark='score', subject='zero', metric='error', above=limit) for limit in (.524071, 0)]
    with v1.Project(fixture.folder) as client, patch.object(replay, 'capture_evidence', miscount):
        note = client.handoff(['benchmarks/score'], study=study, count_above=rules)
    path = fixture.folder / 'notes/validation-case.md'
    path.parent.mkdir(exist_ok=True)
    path.write_text(note)
    fixture.commit('Preserve a conflicting count for review.')


def check(page, folder, shots):
    page.set_default_timeout(15000)
    with v1.Project(folder) as client:
        before = client.call('runs')
        key = client.saved_case()['study']['checksum']
        expected = client.saved_case(check=key)['study']['comparison']
        assert expected['state'] == 'matched'
        assert [row['state'] for row in expected['count_checks']] == ['matched', 'different']
        seen = []
        page.on('request', lambda r: seen.append(r.post_data_json) if r.url.endswith('/saved_case') else None)
        with page.expect_response('**/api/project/saved_case') as reply:
            page.get_by_role('button', name='Check validation study').press('Enter')
        assert reply.value.json()['study']['comparison']['count_checks'] == expected['count_checks']
        counts = page.get_by_role('region', name='Case counts', exact=True)
        counts.wait_for()
        assert 'Count matches · score · zero · error > 0.524071 · recorded 1/6 · measured 1/6' in counts.inner_text()
        assert 'Count differs · score · zero · error > 0 · recorded 5/6 · measured 6/6' in counts.inner_text()
        for width in (1366, 480):
            page.set_viewport_size(dict(width=width, height=768))
            assert counts.evaluate('el => el.scrollWidth <= el.clientWidth')
            counts.screenshot(path=shots / f'counts-{width}.png', animations='disabled')
        assert len(seen) == 1 and client.call('runs') == before
