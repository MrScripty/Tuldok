"""Check the two ordinary validation outputs in a private digit replay, without a benchmark reader."""
import csv
import json
from pathlib import Path
import subprocess
import sys


def check(folder):
    from tuldok_project import v1

    with v1.Project(folder) as project:
        before = project.call('runs')
        products = project.call('products')['products']

        def read(target):
            product, = [p for p in products if p['reference'] == target]
            assert product['csv_outputs'] == ['cases']
            path = Path(product['directory']) / product['outputs']['cases']['path']
            with path.open(encoding='utf-8', newline='') as stream:
                rows = list(csv.DictReader(stream))
            lookup = {item['case']: item for item in rows}
            assert len(lookup) == len(rows) == 360
            return product['run_id'], lookup

        current, selected = read('steps/validation')
        baseline, control = read('steps/baseline')
        assert selected.keys() == control.keys()
        assert all(selected[i]['true'] == control[i]['true'] for i in selected)
        new_errors = {i for i, item in selected.items() if item['five'] != item['true']}
        old_errors = {i for i, item in control.items() if item['centroid'] != item['true']}
        assert (len(new_errors), len(old_errors), len(old_errors - new_errors)) == (11, 27, 18)
        assert new_errors - old_errors == {'1279', '1409'}
        compare = dict(run=baseline, output='cases', key='case', truth='true', prediction='five', baseline='centroid')
        result = project.table(current, 'cases', compare=compare, outcome='regressed')
        assert result == project.call('output_table', run=current, output='cases', compare=compare, outcome='regressed')
        cli = subprocess.check_output([sys.executable, '-B', '-m', 'tuldok_project', 'table', folder, current,
                                       'cases', '--compare', baseline, 'cases', 'case', 'true', 'five', 'centroid',
                                       '--outcome', 'regressed'])
        assert json.loads(cli) == result
        assert result['summary']['matched'] == 360
        assert result['summary']['baseline_rate'] == 27/360 and result['summary']['selected_rate'] == 11/360
        assert result['counts'] == dict(regressed=2, improved=18, both_correct=331, both_wrong=9, unpaired=0)
        assert result['rows'] == [[case, selected[case]['true'], control[case]['centroid'], selected[case]['five'],
                                   'regressed'] for case in ('1279', '1409')]
        assert project.call('runs') == before
        assert project.plan('steps/validation', 'steps/baseline')['counts']['build'] == 0
    return result


def browser_check(page, result, shots):
    """Use a signed-in local Playwright page, with the validation runs in the latest hundred."""
    run = result['source']['run']
    baseline = result['baseline']['run']
    page.set_default_timeout(20000)

    def button(name):
        return page.get_by_role('button', name=name, exact=True)

    def choose(label, value):
        page.get_by_label(label, exact=True).select_option(label=value)

    def wait(text):
        page.get_by_text(text, exact=True).first.wait_for()

    page.get_by_role('link', name='Train', exact=True).click()
    page.locator('button.row.run[data-run="'+run+'"]').click()
    button('Inspect CSV · cases').press('Enter')
    page.get_by_role('table', name='Output preview').wait_for()
    button('Next').press('Enter')
    wait('21–40 of 360')
    button('Previous').press('Enter')
    wait('1–20 of 360')
    choose('Baseline output', 'steps/baseline · cases · '+baseline[:8])
    for name, value in [('Case ID', 'case'), ('Reference', 'true'), ('Selected prediction', 'five'),
                        ('Baseline prediction', 'centroid')]:
        choose(name, value)
    button('Compare predictions').press('Enter')
    wait('7.50%')
    wait('3.06%')
    # Hold one real response until a newer filter has already painted.
    held = []
    pattern = '**/api/project/output_table'

    def intercept(route):
        if route.request.post_data_json.get('outcome') == 'improved':
            held.append((route, route.fetch()))
        else:
            route.continue_()

    page.route(pattern, intercept)
    button('Improved · 18').press('Enter')
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(100)
    (route, response), = held
    button('Regressed · 2').press('Enter')
    wait('1–2 of 2')
    route.fulfill(response=response)
    page.wait_for_function('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
    page.unroute(pattern, intercept)
    table = page.get_by_role('table', name='Paired predictions')
    assert table.locator('tbody tr').evaluate_all('(rows)=>rows.map(tr=>[...tr.cells].map(td=>td.innerText))') == result['rows']
    for theme in ('light', 'dark'):
        for _ in range(3):
            if page.locator('html').get_attribute('data-theme') == theme:
                break
            page.locator('#theme').click()
        assert page.locator('html').get_attribute('data-theme') == theme
        assert page.locator('#main').evaluate('e=>e.scrollWidth <= e.clientWidth')
        page.screenshot(path=shots / ('direct-' + theme + '.png'))
    search = page.get_by_label('Exact case ID')
    search.fill('1279')
    search.press('Enter')
    wait('1–1 of 1')
    assert table.locator('tbody td').all_inner_texts() == result['rows'][0]
    suffix = ' · adopted' if result['baseline']['adopted'] else ''
    button('Baseline · steps/baseline · cases · '+baseline[:8]+suffix).press('Enter')
    page.wait_for_function('run=>decodeURIComponent(location.hash).endsWith(run)', arg=baseline)
    page.go_back()
    wait('1–1 of 1')
    assert table.locator('tbody td').all_inner_texts() == result['rows'][0]


if __name__ == '__main__':
    report = check(sys.argv[1])
    print(json.dumps({key: report[key] for key in ('counts', 'summary', 'rows')}))
