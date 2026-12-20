"""Linux acceptance via the desktop picker and Chromium. Use disposable profiles only.

See docs/researcher-quickstart.md. Measure and feedback save a new benchmark.
The export mode writes new bundles of the entire trusted repository.
The pair-approve mode declines, then approves a validation build on the digits-pair example.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sys
import time
import tkinter as tk
from unittest.mock import patch

from PIL import ImageGrab
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tuldok_project import v1  # noqa: E402
from tuldok_project.desktop import Picker  # noqa: E402

# Declarations in the study clones. Counts exclude descriptive timing.
CHECKS = {'equal-duration': 1782, 'wave-direction': 1350, 'wave-reserved': 918, 'wave-half': 918,
          'shear-transfer': 234, 'shear-resolution-v2': 594, 'strong-routing': 12, 'validation-errors': 18}


class Desktop:
    def __init__(self, manifest, out):
        self.out = out
        self.window = tk.Tk()
        self.picker = Picker(self.window)
        self.window.update()
        self.filename(manifest)
        self.press('open')

    def press(self, name):
        self.picker.buttons[name].invoke()
        self.window.update()

    def modal(self, callback):
        # Tk native file dialogs have Tcl paths rather than Python objects.
        def poll():
            path = self.window.tk.call('grab', 'current', '.')
            if not path or not callback(str(path)):
                self.window.after(100, poll)
        self.window.after(100, poll)

    def filename(self, path):
        def enter(modal):
            call = self.window.tk.call
            name = call('focus', '-lastfor', modal)
            if not str(name).endswith(('.ent', '.entry', '.!entry')):
                return False
            call('focus', '-force', name)
            call(name, 'delete', 0, 'end')
            call(name, 'insert', 0, str(path))
            call('event', 'generate', name, '<Return>')
            return True
        self.modal(enter)

    def close(self):
        def confirm(modal):
            call = self.window.tk.call
            name = call('focus', '-lastfor', modal)
            call('focus', '-force', name)
            call('event', 'generate', name, '<Return>')
            return True
        self.modal(confirm)
        self.press('close')
        self.window.destroy()

    def export(self, mode):
        path = self.out / (mode + '.bundle')
        if path.exists():
            raise FileExistsError(path)

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        def approve(modal):
            dialog = self.window.nametowidget(modal)
            preview = next(w for w in widgets(dialog) if w.winfo_class() == 'Text')
            text = preview.get('1.0', 'end').strip()
            (self.out / (mode + '.txt')).write_text(text)
            print(dialog.title(), text.split('Current revision ·')[0], flush=True)
            x, y = dialog.winfo_rootx(), dialog.winfo_rooty()
            ImageGrab.grab((x, y, x + dialog.winfo_width(), y + dialog.winfo_height()),
                           xdisplay=os.environ['DISPLAY']).save(self.out / (mode + '.png'))
            if 'tuldok.json' not in text or 'private product store' not in text:
                dialog.destroy()
                return True
            self.filename(path)
            next(w for w in widgets(dialog) if w.winfo_class() == 'TButton'
                 and w['text'] == 'Choose destination…').invoke()
            return True
        self.modal(approve)
        self.press(mode)
        print(self.picker.status.get(), path.stat().st_size, flush=True)
        assert 'Git verified' in self.picker.status.get()

    @contextmanager
    def browser(self, width, height, *, studies=True):
        urls = []
        with patch('webbrowser.open', side_effect=lambda url: urls.append(url) or True):
            self.press('browser')
        self.press('login')
        with sync_playwright() as pw:
            chromium = pw.chromium.launch(executable_path=os.environ['BROWSER_BIN'], args=['--disable-gpu'])
            page = chromium.new_page(viewport=dict(width=width, height=height))
            page.set_default_timeout(120000)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(urls[0])
            page.locator('#session-token').fill(self.picker.entry.get())
            page.locator('#session-submit').click()
            page.wait_for_selector('#needs-btn:enabled')
            if studies:
                page.get_by_label('Find a study').wait_for()
            try:
                yield Journey(page, self.out)
                assert not errors, errors
            except Exception:
                page.screenshot(path=self.out / 'failure.png')
                print('Page errors', errors, page.locator('#aside').inner_text()[-1500:])
                raise
            finally:
                chromium.close()


class Journey:
    def __init__(self, page, out):
        self.page, self.out = page, out
        self.aside = page.locator('#aside')
        self.assessment = page.locator('.assessment')
        self.actions = []
        self.timings = []

    def shot(self, name):
        self.page.screenshot(path=self.out / (name + '.png'))

    def tap(self, title, control=None):
        if control is None:
            control = self.page.get_by_text(title, exact=True).first
        control.click()
        self.actions.append(title)

    def key(self, name):
        return self.page.locator(f'[data-key="{name}"]')

    def record(self, name, locator):
        text = locator.inner_text()
        print(name, text[:290], flush=True)
        (self.out / (name + '.txt')).write_text(text + '\n')
        self.shot(name)
        return text

    @contextmanager
    def task(self, name):
        self.actions = []
        start = time.monotonic()
        yield
        item = dict(task=name, seconds=round(time.monotonic() - start, 3), actions=self.actions)
        self.timings.append(item)
        print(item, flush=True)
        (self.out / 'route.json').write_text(json.dumps(self.timings, indent=2) + '\n')
        self.shot(name)

    def find(self, name, query=None):
        if not self.page.get_by_label('Find a study').is_visible():
            self.tap('Overview')
        search = self.page.get_by_label('Find a study')
        search.fill(query or name)
        self.actions.append('Find ' + (query or name))
        target = self.key('open-study:benchmarks/' + name)
        target.wait_for()
        assert self.page.locator('.studies article button').first.get_attribute('data-key') == target.get_attribute('data-key')
        self.tap('Open ' + name, target)
        self.assessment.wait_for()
        assert self.page.get_by_role('combobox', name='Benchmark', exact=True).input_value() == name

    def plan(self, name, label='Review study plan'):
        self.tap(label)
        self.aside.get_by_text('A build of benchmarks/' + name, exact=True).wait_for()
        self.aside.locator('.plan-lead').wait_for()
        return self.aside.locator('.plan-lead').inner_text()

    def connect(self, name):
        self.tap('Connect runtime', self.aside.get_by_text('Connect runtime', exact=True))
        self.aside.get_by_text('python -c "import sys; print(sys.executable)"', exact=True).wait_for()
        self.shot(name + '-runtime')
        self.page.get_by_label('Interpreter (absolute path)').fill(os.environ['CPU'])
        self.actions.append('Enter local CPU interpreter')
        self.tap('Connect')
        lead = self.plan(name, 'Review updated plan')
        assert '0 to set up, 0 blocked' in lead, lead

    def build(self, name, action='Request build', terminal='succeeded'):
        assert 'benchmarks/' + name in self.aside.locator('header').inner_text()
        started = time.monotonic()
        self.tap(action, self.aside.get_by_role('button', name=action, exact=True))
        self.aside.get_by_text(re.compile('^build request ', re.I)).first.wait_for()
        self.shot(name + '-busy')
        self.aside.locator('header').get_by_text(re.compile('^(succeeded|cancelled|failed|declined|expired)$')).wait_for(
            timeout=1800000)
        result = self.record(name + '-request', self.aside)
        print('Request seconds', round(time.monotonic() - started, 3), flush=True)
        assert terminal in self.aside.locator('header').inner_text(), result

    def inspect(self, name):
        self.tap('Inspect current benchmark')
        self.assessment.wait_for()
        heading = self.assessment.locator('h3').inner_text()
        assert 'Local measurements match' in heading, self.assessment.inner_text()
        self.key('tolerances:' + name).click()
        text = self.assessment.inner_text().replace(',', '')
        if 'Write summary for Git' in text:
            assert 'agree within tolerance' in text
        assert f'{CHECKS[name]} statistics compared' in text and '0 differences' in text, text

    def background(self):
        """Hold individual responses on the reproduced digit study."""
        page = self.page
        page.set_default_timeout(12000)
        main = page.locator('#main')
        held = {}
        reads = []

        def hold(route):
            op = route.request.url.rsplit('/', 1)[1]
            reads.append(op)
            assert op not in held, reads
            held[op] = route

        def release(op, refusal=False):
            # Wait for the browser to actually dispatch the request.
            deadline = time.monotonic() + 10
            while op not in held:
                assert time.monotonic() < deadline, (op, reads)
                page.wait_for_timeout(20)
            route = held.pop(op)
            if refusal:
                route.fulfill(status=409, json={'error': 'Evidence changed. Refresh the project.'})
            else:
                route.continue_()

        for operation in ('results', 'assess', 'chart', 'benchmark_axes'):
            page.route('**/api/project/' + operation, hold)
        self.tap('Analysis')
        release('results')
        self.key('ana-bench').wait_for()
        assert reads == ['results'], reads
        self.tap('Overview')
        page.get_by_label('Find a study').wait_for()
        # Start with fresh caches so the first paint cannot use Analysis rows.
        opening = []

        def observe(request):
            if '/api/project/' in request.url:
                opening.append(request.url.rsplit('/', 1)[1])

        page.on('request', observe)
        main.locator('.ov-history').wait_for(state='attached')
        opening.clear()
        page.route('**/api/project/workspace_refresh', hold)
        page.route('**/api/project/results_overview', hold)
        page.reload()
        search = page.get_by_label('Find a study')
        search.wait_for()
        search.fill('validation')
        assert self.key('open-study:benchmarks/validation-errors').is_visible()
        assert 'Reading summary…' in main.inner_text()
        strip = page.locator('#strip')
        assert 'Checking activity…' in strip.inner_text()
        self.shot('questions-before-status')
        for op in ('workspace_refresh', 'results_overview'):
            release(op)
            page.unroute('**/api/project/' + op)
        page.wait_for_load_state('networkidle')
        assert 'Idle' in strip.inner_text()
        print('Opening reads', opening)
        assert opening.count('summary') == opening.count('workspace_refresh') == 1, opening
        assert not {'map', 'definitions', 'status', 'environments', 'runs', 'build_requests'}.intersection(opening)
        assert search.input_value() == 'validation'
        assert search.evaluate('node => document.activeElement === node')
        opening.clear()
        with page.expect_response('**/api/project/workspace_refresh') as refreshed:
            page.evaluate("window.dispatchEvent(new Event('focus'))")
        page.wait_for_load_state('networkidle')
        print('Focus reads', opening)
        assert refreshed.value.request.post_data_json == {'mode': 'inspect', 'workspace': 'overview'}, opening
        assert opening == ['workspace_refresh'], opening
        assert search.evaluate('node => document.activeElement === node')
        self.key('open-study:benchmarks/validation-errors').click()
        preview = main.locator('.study-preview')
        assert 'Validation only' in preview.inner_text()
        assert 'Loading local measurements' in preview.inner_text()
        self.shot('saved-study')
        release('results')
        table = main.locator('.bench-all')
        assert 'Five neighbors' in table.inner_text()
        pending = main.get_by_text('Checking local evidence…', exact=True)
        pending.wait_for()
        assert not self.assessment.count() and 'Write summary for Git' not in main.inner_text()
        assert 'definition' not in opening, opening
        page.remove_listener('request', observe)
        self.shot('checking-table')
        release('chart')
        main.locator('.bench-chart svg').first.wait_for()
        release('benchmark_axes')
        main.locator('.pc').first.wait_for()
        pending.wait_for()
        self.shot('checking-chart')
        self.key('stat').focus()
        release('assess')
        assert 'Local measurements match' in self.assessment.inner_text()
        assert self.key('stat').evaluate('node => node === document.activeElement')
        assert reads.count('assess') == 1
        self.shot('checked')
        for operation in ('results', 'chart', 'benchmark_axes'):
            page.unroute('**/api/project/' + operation)
        page.reload()
        pending.wait_for()
        release('assess', refusal=True)
        main.get_by_text('Evidence changed. Refresh the project.').wait_for()
        assert table.is_visible() and not self.assessment.count()
        assert 'Write summary for Git' not in main.inner_text()
        self.shot('check-refused')
        page.reload()
        pending.wait_for()
        self.tap('Overview')
        page.get_by_label('Find a study').wait_for()
        with page.expect_response('**/api/project/assess') as response:
            release('assess')
        response.value.finished()
        page.wait_for_function("!!window.TuldokProject.peek('assess', {benchmark:'validation-errors'})")
        assert page.get_by_label('Find a study').is_visible() and not self.assessment.count()
        print('Background reads', reads)

    def digit_cases(self, client):
        observed = client.compare('validation-errors', 'five', 'centroid', 'error', case='1279')
        assert observed['comparison']['counts'] == dict(lower=18, higher=2, equal=340, missing=0)
        self.page.get_by_role('button', name='Five neighbors', exact=True).press('Enter')
        self.key('cases:baseline').select_option('centroid')
        self.key('cases:pairs').press('Enter')
        pairs = self.page.locator('.paired')
        assert '18 improved · 2 regressed · 340 equal · 0 unpaired' in pairs.inner_text()
        pairs.get_by_role('button', name='1279', exact=True).press('Enter')
        detail = self.page.locator('.trace-detail')
        detail.locator('h4').filter(has_text='1279').wait_for()
        for label, source, expected in [('Five neighbors', observed, 1),
                                        ('Baseline · Nearest centroid', observed['comparison'], 8)]:
            trace, = source['trace']
            assert trace['target'] == 8 and trace['prediction'] == expected
            table = detail.get_by_role('table', name=label, exact=True)
            assert table.locator('td').all_text_contents() == ['—', '8', str(expected), str(int(expected != 8))]
        detail.scroll_into_view_if_needed()
        self.page.mouse.move(2, 2)
        self.record('validation-errors-pair', detail)
        self.tap('Source', detail.locator('.trace-source summary'))
        assert 'validation_view.py' in detail.inner_text() and 'digits.py' in detail.inner_text()
        self.return_to_source(detail, '1279', detail.locator('.trace-source button').first)
        assert self.key('cases:baseline').input_value() == 'centroid'

    def compare(self, name):
        if name == 'strong-routing':
            recipe, baseline = 'strong-smoothing', 'laplace'
            expected, case = '1 improved · 8 regressed', 'messages.txt__6'
        elif name == 'equal-duration':
            recipe, baseline = 'shear-grid-time', 'spatial'
            expected, case = '32 improved · 0 regressed', 'n26-m2-a13-64-axial'
        elif name.startswith('wave-'):
            recipe, baseline = 'shear-grid-time', 'spatial'
            expected, case = {
                'wave-direction': ('23 improved · 1 regressed', 'n20-m2-a05-axial'),
                'wave-reserved': ('16 improved · 0 regressed', 'n22-m2-a14-oblique'),
                'wave-half': ('15 improved · 1 regressed', 'n22-m2-a04-axial')
            }[name]
        else:
            return
        point = self.page.locator(f'svg [data-id="recipes/{recipe}"]').first
        self.tap('Chart point', point)
        self.key('cases:baseline').select_option(baseline)
        pairs = self.page.locator('.paired')
        pairs.locator('strong').first.wait_for()
        jump = self.key('cases:pairs')
        assert expected in jump.inner_text()
        jump.focus()
        self.page.keyboard.press('Enter')
        pairs.locator('strong:focus').first.wait_for()
        summary = self.record(name + '-pairs', pairs)
        assert expected in summary and '0 unpaired' in summary
        self.tap(case, pairs.get_by_role('button', name=case, exact=True))
        detail = self.page.locator('.trace-detail')
        detail.locator('h4').filter(has_text=case).wait_for()
        self.tap('Source', detail.locator('.trace-source summary'))
        trace = self.record(name + '-source', detail)
        assert 'recipes/' + recipe in trace
        if name == 'strong-routing':
            assert 'delivery' in trace and 'access' in trace and '"smoothing":3' in trace
            # A redraw (also possible when intervals arrive) must not hide the run being read.
            self.tap('Table view', self.key('tables'))
            self.page.locator('[data-key="tables"][aria-pressed=true]').wait_for()
            detail.locator('h4').filter(has_text=case).wait_for()
            assert detail.get_by_text('recipes/' + recipe, exact=True).is_visible()
            self.shot(name + '-table-source')
        else:
            assert '"time_term":1' in trace and 'datasets/shear-wave-v2-train' in trace
        self.return_to_source(detail, case, detail.get_by_text('recipes/' + recipe, exact=True))
        self.shot(name + '-return')
        self.tap('Baseline source', pairs.locator('details[data-side=baseline] summary'))
        self.return_to_source(pairs, case, pairs.locator('details[data-side=baseline] button').first)
        self.shot(name + '-baseline-return')
        pairs.locator('strong').first.wait_for()
        assert case in detail.locator('h4').inner_text()
        assert self.key('cases:baseline').input_value() == baseline
        if name == 'strong-routing':
            self.tap('Close source', pairs.locator('details[data-side=baseline] summary'))
            self.tap('Chart view', self.key('tables'))
            self.page.locator('[data-key="tables"][aria-pressed=false]').wait_for()
            detail.locator('h4').filter(has_text=case).wait_for()
            assert pairs.locator('details[data-side=baseline]').get_attribute('open') is None

    def return_to_source(self, panel, case, run):
        key = run.get_attribute('data-key')
        self.tap('View run', run)
        self.tap('Back to case · ' + case)
        restored = panel.locator('.trace-source[open] button:focus')
        restored.wait_for()
        assert restored.get_attribute('data-key') == key

    def cancel_running(self, name, client):
        self.tap('Request build', self.aside.get_by_role('button', name='Request build', exact=True))
        heading = self.aside.locator('header .kicker').filter(has_text='build request ')
        request = heading.inner_text().split()[-1]
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            row = client.status(request)
            if any(run['state'] == 'running' for run in row['runs']):
                break
            time.sleep(0.2)
        else:
            raise AssertionError('No running job to cancel')
        client.cancel(request)
        self.aside.locator('header').get_by_text('cancelled', exact=True).wait_for(timeout=90000)
        shown = self.record(name + '-cancelled', self.aside)
        row = client.status(request)
        assert row['id'] in shown and row['state'] == 'cancelled'
        assert any(run['state'] == 'cancelled' for run in row['runs']), row['runs']
        self.tap('Review a fresh plan')
        self.aside.locator('.plan-lead').wait_for()

    def replay(self, name, client=None, *, cancel=False):
        self.find(name)
        assert 'Reproduction pending' in self.assessment.inner_text()
        self.record(name + '-before', self.page.locator('#main'))
        lead = self.plan(name)
        if '1 to set up' in lead:
            self.connect(name)
        plan = self.record(name + '-plan', self.aside)
        assert '0 to set up, 0 blocked' in plan and '0 on the GPU' in plan
        assert self.aside.locator('li.todo').last.get_attribute('data-step') == 'benchmarks/' + name
        if cancel:
            self.cancel_running(name, client)
        self.build(name)
        if client:
            request = self.aside.locator('header .kicker').inner_text().split()[-1]
            row = client.status(request)
            assert row['state'] == 'succeeded' and row['runs']
            details = self.aside.locator('details').filter(has_text='Run IDs and local paths')
            assert not details.locator('pre').is_visible()
            details.locator('summary').click()
            detail = details.locator('pre').inner_text()
            assert all(run['id'] in detail and run['state'] == 'succeeded' for run in row['runs'])
            details.locator('summary').click()
            assert client.plan('benchmarks/' + name)['counts']['build'] == 0
        self.inspect(name)
        self.record(name + '-assessment', self.assessment)
        if name == 'validation-errors':
            self.digit_cases(client)
        else:
            self.compare(name)
        if name == 'strong-routing':
            self.key('stat').select_option('mean')
            jump = self.key('all-subjects').filter(has_text='All subjects · mean')
            jump.focus()
            self.page.keyboard.press('Enter')
            table = self.page.locator('.bench-all:focus')
            assert 'mean of each metric' in self.record(name + '-mean', table)
        lead = self.plan(name)
        assert lead.startswith('0 steps to build, 0 to set up, 0 blocked'), lead
        assert not self.aside.get_by_text('Request build', exact=True).count()
        self.record(name + '-repeat', self.aside)

    def measure(self):
        name = 'shear-transfer'
        point = self.page.locator('svg [data-id="recipes/shear-grid-time"]').first
        with self.task('find'):
            self.find(name, '3d diffusion')
            point.wait_for()
            assert 'only 7 met' in self.page.locator('.study-description').inner_text()
        with self.task('plan'):
            assert '4 steps to build, 1 to set up' in self.plan(name)
        with self.task('connect'):
            self.connect(name)
        self.build(name)
        with self.task('trace'):
            self.tap('Inspect current benchmark')
            self.assessment.wait_for()
            assert '234 statistics' in self.assessment.inner_text()
            self.tap('Shear grid time point', point)
            self.page.locator('.trace-detail h4').wait_for()
            assert 'step 4' in self.page.locator('.trace-detail').inner_text()
            self.tap('Code, settings and inputs', self.page.locator('.trace-detail .trace-source summary'))
            src = self.page.locator('.trace-detail').inner_text()
            assert all(s in src for s in ['n16-m2-a12', 'recipes/shear-grid-time', 'datasets/shear-wave-v2-train',
                                          'steps/shear-wave-v2-recorder', '"time_term":1', '8d22ea4a63c9']), src
        (self.out / 'trace.txt').write_text(src)
        with self.task('derive'):
            self.tap('Branch study')
            self.keep_copy()

    def keep_copy(self):
        self.key('variant:name').fill('copy-check')
        self.actions.append('Enter copy-check')
        self.tap('Keep new study')
        scope = self.aside.locator('.save-scope')
        assert 'Save writes all kept edits' in scope.inner_text()
        assert not self.aside.locator('textarea.code').is_visible()
        self.shot('save-scope')
        self.tap('Save', self.aside.get_by_role('button', name='Save', exact=True))
        self.aside.get_by_text('Open study', exact=True).wait_for()
        assert 'benchmarks/copy-check' in self.aside.inner_text()

    def feedback(self):
        # Count reads without retaining request bodies, sign-in codes or service responses.
        name, reads = 'shear-transfer', []

        def observe(request):
            if '/api/project/' in request.url:
                reads.append(request.url.split('/')[-1])

        self.page.on('request', observe)
        self.find(name, '3d diffusion')
        assert 'definitions' not in reads, reads
        assert '1 to set up' in self.plan(name)
        self.connect(name)
        self.tap('Request build', self.aside.get_by_role('button', name='Request build', exact=True))
        self.aside.locator('header').get_by_text('running', exact=True).wait_for()
        self.aside.locator('button.row').filter(has_text='steps/shear-wave-v2-recorder').click()
        self.aside.locator('[data-log=stderr]').filter(has_text='Compiling').wait_for()
        progress = self.aside.locator('.progress-line')
        progress.filter(has_text='on Standard error').wait_for()
        assert 'Completion estimate unavailable' in progress.inner_text()
        assert not progress.get_by_role('progressbar').count()
        self.page.locator('.msg').filter(has_text='on Standard error').wait_for()
        self.record('compilation', self.aside)
        with self.task('overview'):
            self.tap('Overview')
            self.page.get_by_label('Find a study').wait_for()
        reads.clear()
        with self.task('study'):
            self.find(name, '3d diffusion')
            assert 'Reproduction pending' in self.assessment.inner_text()
        print('Study requests', reads, flush=True)
        with self.task('branch'):
            self.tap('Branch study')
            self.key('variant:name').wait_for()
        self.key('variant:name').fill('retained-input')
        self.tap('Train')
        request = self.page.locator('button.request').filter(has_text='benchmarks/' + name).first
        if request.get_attribute('aria-pressed') != 'true':
            request.click()
        self.aside.locator('header').get_by_text('succeeded', exact=True).wait_for(timeout=1200000)
        self.record('finished', self.aside)
        self.inspect(name)
        assert 'Outside the statistical comparison · Speedup' in self.record('agreement', self.assessment)
        pick = self.page.get_by_role('button', name='Inspect cases for Transferred shear fit', exact=True)
        pick.focus()
        self.page.locator('.hit.highlight[data-id="recipes/shear-grid-time"]').wait_for()
        self.shot('named-points')
        reads.clear()
        pick.press('Enter')
        detail = self.page.locator('.trace-detail')
        detail.locator('h4').filter(has_text='n16-m2-a12').wait_for()
        assert self.aside.locator('h2').inner_text() == 'Transferred shear fit'
        assert 'recipe_results' not in reads, reads
        print('Point requests', reads, flush=True)
        self.shot('subject')
        self.tap('Source', detail.locator('.trace-source summary'))
        self.return_to_source(detail, 'n16-m2-a12', detail.get_by_text('recipes/shear-grid-time', exact=True))
        self.shot('return')
        self.tap('Edit study')
        branch = self.aside.get_by_role('button', name='Branch study', exact=True)
        branch.wait_for()
        evidence = self.record('evidence', self.page.locator('.studies'))
        assert 'Registered statistics match' in evidence and 'Unsaved local summary' in evidence
        self.tap('Branch study', branch)
        assert self.key('variant:name').input_value() == 'retained-input'
        self.keep_copy()
        self.shot('saved')


def assert_same_controls(original, copy):
    # These fixtures inherit everything except the new study's title and description.
    # Serialize to distinguish 1.0 from 1 and avoid any browser number conversion.
    def controls(doc):
        return json.dumps({k: v for k, v in doc.items() if k not in ('title', 'description')}, sort_keys=True)

    assert controls(copy) == controls(original), (copy, original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    pair_modes = ('pair-draft', 'pair-preview', 'pair-approve', 'pair-matched', 'reader-review')
    parser.add_argument('mode', choices=('export', 'replay', 'measure', 'feedback', 'background', 'local-data', 'trial-check', 'study-check', 'table-check', 'pending-check', *pair_modes))
    parser.add_argument('manifest', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('targets', nargs='*')
    parser.add_argument('--cancel-first', action='store_true', help='cancel and retry the first long build')
    args = parser.parse_args()
    if not __debug__ or os.getenv('TULDOK_TEST_DESKTOP') != '1' or not os.getenv('TULDOK_DATABASE_URL'):
        parser.error('Use debug assertions, TULDOK_TEST_DESKTOP=1 and a disposable TULDOK_DATABASE_URL.')
    if args.mode == 'replay' and (not args.targets or not set(args.targets) <= CHECKS.keys()):
        parser.error('Specify one or more registered study IDs.')
    if args.mode in pair_modes:
        if args.targets or args.cancel_first:
            parser.error('The pair exercise selects one fixed report and takes no extra targets or cancellation flag.')
        if args.mode == 'pair-approve' and not os.getenv('CPU'):
            parser.error('Supply CPU for the trusted digits-pair validation jobs.')
    args.out.mkdir(parents=True, exist_ok=False)
    desktop = Desktop(args.manifest.resolve(strict=True), args.out.resolve())
    try:
        if args.mode == 'export':
            for mode in ('snapshot', 'export'):
                desktop.export(mode)
        elif args.mode == 'local-data':
            with desktop.browser(1366, 768, studies=False) as app, v1.Project(args.manifest.parent) as project:
                before = project.call('runs')
                assert not before['runs']
                app.page.set_default_timeout(12000)
                app.page.evaluate("location.hash = '#train/plan%3Asteps%2Fbaseline'")
                plan = app.page.locator('#aside .plan-view')
                plan.wait_for()
                shown = plan.inner_text()
                assert '--env DATA' in shown and 'file:09f66e6d' in shown
                assert not plan.get_by_role('button', name='Request build').count()
                assert not plan.get_by_role('button', name='Save for approval').count()
                assert project.plan('steps/baseline')['request_problem'] in shown
                assert plan.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
                assert before == project.call('runs')
                app.page.screenshot(path=desktop.out / 'local-data.png')
            print('Verified', args.mode)
        elif args.mode == 'pending-check':
            from docs.plans.finding import study_check
            with desktop.browser(1366, 768, studies=False) as app:
                study_check.pending(app.page, args.manifest.resolve().parent, desktop.out)
            print('Verified', args.mode)
        elif args.mode == 'table-check':
            from docs.plans.finding import table_check
            report = table_check.check(args.manifest.resolve().parent)
            with desktop.browser(1366, 768, studies=False) as app:
                table_check.browser_check(app.page, report, desktop.out)
            print('Verified', args.mode)
        elif args.mode == 'study-check':
            from docs.plans.finding import study_check
            with desktop.browser(1366, 768, studies=False) as app:
                study_check.check(app.page, args.manifest.resolve().parent, desktop.out)
            print('Verified', args.mode)
        elif args.mode == 'trial-check':
            from docs.plans.finding import trial_check
            with desktop.browser(1366, 768, studies=False) as app:
                trial_check.browser_check(app.page, args.manifest.resolve().parent, desktop.out)
            print('Verified', args.mode)
        elif args.mode in pair_modes:
            from docs.plans.finding import link_check
            with desktop.browser(1366, 768) as app:
                link_check.check(app.page, args.manifest.resolve().parent, desktop.out, os.getenv('CPU'), phase=args.mode)
            print('Verified', args.mode)
        elif args.mode == 'background':
            with desktop.browser(1366, 768) as app:
                app.background()
        elif args.mode in ('measure', 'feedback'):
            source = args.manifest.parent / 'benchmarks/shear-transfer.json'
            original = source.read_bytes()
            with desktop.browser(1366, 768) as app:
                if args.mode == 'feedback':
                    app.feedback()
                else:
                    app.measure()
            assert source.read_bytes() == original
            assert_same_controls(json.loads(original), json.loads(source.with_name('copy-check.json').read_bytes()))
            print('Verified shear-transfer source and all saved copy controls.')
        else:
            with desktop.browser(1640, 980) as app, v1.Project(args.manifest.parent, cancel=args.cancel_first) as client:
                for index, name in enumerate(args.targets):
                    app.replay(name, client, cancel=args.cancel_first and index == 0)
    finally:
        desktop.close()


if __name__ == '__main__':
    main()
