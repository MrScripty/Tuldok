"""Render a saved decoder diagnostic as a self-contained, script-free HTML report."""
import argparse
import hashlib
from html import escape
import json
import math
from pathlib import Path
import re
from statistics import fmean, median

LIMIT = 1 << 20
ARMS = ('full', 'local')


def require(condition):
    if not condition:
        raise ValueError('Inconsistent decoder report. Recreate it with diagnose.py.')


def number(value):
    require(type(value) in (int, float) and math.isfinite(value))
    return value


def identifier(text, length=64):
    require(isinstance(text, str) and re.fullmatch('[a-f0-9]{' + str(length) + '}', text))
    return text


def check_attention(arm, name, position, blocks):
    item = arm[name]
    require(item['query'] == position and item['head'] == 0 and set(item['blocks']) == set(blocks))
    start = max(0, position + 1 - (arm['settings']['window'] or 128))
    for block in item['blocks'].values():
        stats = block['attention']
        weights = stats['weights']
        require(len(weights) == 128 and stats['allowed'] == position + 1 - start)
        require(all(0 <= number(x) <= 1 for x in weights) and abs(math.fsum(weights) - 1) < 1e-10)
        require(not any(weights[:start] + weights[position + 1:]))
        require(0 <= number(block['max_value_error']) <= 2e-5)


def validate(doc):
    require(doc['format'] == 'byte_decoder_diagnostics_v1' and set(doc['arms']) == set(ARMS))
    require(type(doc['seed']) is int and len(doc['products']) == 5)
    full, local = [doc['arms'][name] for name in ARMS]
    cfg = full['settings']
    require(cfg['device'] == 'cpu' and cfg['precision'] in ('fp32', 'bf16') and cfg['window'] == 0
            and cfg['seed'] == doc['seed'] and local['settings'] == dict(cfg, window=32))
    step, end = full['step'], full['final_step']
    expected = {(8, 16, 3, 'bf16'): (28, 370176), (24, 48, 16, 'fp32'): (132, 50563072)}
    profile = step, end, cfg['layers'], cfg['precision']
    require(profile in expected and cfg['context'] == 128)
    require(full['data'] == local['data'] and full['checkpoint'] != local['checkpoint'])
    require(full['validation'] != local['validation'] and full['run'] != local['run'])
    blocks = ['blocks.0', f"blocks.{cfg['layers'] - 1}"]
    for run, product in doc['products'].items():
        identifier(run, 32)
        identifier(product['content_sha256'])
        require(len(product['commit']) in (40, 64))
        identifier(product['commit'], len(product['commit']))
    selected = doc['selected']
    q = selected['query']
    require(type(q) is int and 0 <= q < 128)
    for name, arm in doc['arms'].items():
        for key, reference in [('data', 'datasets/python'), ('validation', 'benchmarks/span-validation'),
                               ('run', f"recipes/span-{name}-s{doc['seed']}")]:
            require(doc['products'][arm[key]]['reference'] == reference)
        identifier(arm['checkpoint'])
        identifier(arm['state_sha256'])
        identifier(arm['final_weights_sha256'])
        require(arm['step'] == step == cfg['save_every'] and arm['final_step'] == end == cfg['steps'] + 2)
        require([row['step'] for row in arm['trace']] == list(range(1, end + 1)))
        for field in ['validation_nll', 'final_validation_nll']:
            require(len(arm[field]) == 32 and all(number(x) >= 0 for x in arm[field]))
        check_attention(arm, 'selected', q, blocks)
        check_attention(arm, 'last_query', 127, blocks)
        replay = arm['replay']
        identifier(replay['state_sha256'])
        suffix = replay['suffix']
        require((suffix['final_tensors'], suffix['final_parameters']) == expected[profile])
        require(replay['step'] == step + 1 and replay['suffix']['additional_updates'] == end - step - 1)
        require([r['first'] for r in replay['pairs_seconds']] == ['probes', 'plain'] * 2)
        for key in ('probes', 'plain'):
            times = [number(r[key]) for r in replay['pairs_seconds']]
            require(min(times) > 0 and median(times) == replay['median_seconds'][key])
        times = replay['median_seconds']
        require(abs(times['probes'] / times['plain'] - 1 - number(replay['overhead_fraction'])) < 1e-10)
    cases = doc['cases']
    require(len(cases) == len(set(cases)) == 32 and all(isinstance(c, str) and 0 < len(c) <= 512 for c in cases))
    changes = [right - left for left, right in zip(full['validation_nll'], local['validation_nll'], strict=True)]
    require(len(doc['local_minus_full_nll']) == 32 and all(abs(x - number(y)) < 1e-10
            for x, y in zip(changes, doc['local_minus_full_nll'], strict=True)))
    order = sorted(range(32), key=lambda i: (-changes[i], cases[i]))
    require([r['offsets'] for r in full['trace']] == [r['offsets'] for r in local['trace']])
    require(cases[order[0]] == selected['case'] and selected['regression'] is (changes[order[0]] > 0))
    return order, blocks


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f5f5f1;color:#182635;font:16px/1.48 system-ui,sans-serif}
main{width:min(100% - 36px,1040px);margin:auto;padding:30px 0 60px}header,section,footer{padding:22px 0;border-top:1px solid #bcc7cc}
header{border-top:4px solid #1a364a}h1,h2,h3,p{margin:0 0 12px}h1{font-size:clamp(27px,4.3vw,46px);line-height:1.12;letter-spacing:-.035em}
h1,h2{text-wrap:balance}h2{font-size:22px;letter-spacing:-.02em}h3{font-size:17px}p{max-width:82ch}small,.note,footer{font-size:14px;color:#475966}
code,pre,td,th,.value{font-variant-numeric:tabular-nums}code,pre{overflow-wrap:anywhere;white-space:pre-wrap;font-size:.91em}
.eyebrow{font-size:12px;font-weight:750;letter-spacing:.13em;color:#4a5f68;text-transform:uppercase}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid>*{min-width:0}
article{padding:18px;background:white;border:1px solid #d9deda;border-radius:9px}
.full{color:#006963}.local{color:#a43619}.value{font-size:30px;font-weight:650;letter-spacing:-.02em}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{border-bottom:1px solid #d6dedc;padding:7px 4px;text-align:right}
th:first-child,td:first-child{text-align:left}th{font-weight:600}td:first-child{overflow-wrap:anywhere}tr:last-child td{border:0}
svg{display:block;width:100%;height:auto;margin:6px 0}summary,label{cursor:pointer;font-weight:600}summary{padding:12px 0}
details{margin-top:10px}fieldset{padding:0;border:0;min-width:0;margin:0}legend{padding:0;margin-bottom:10px}
label{display:inline-block;background:#e0e7e6;padding:8px 12px;border-radius:6px;margin:0 3px 12px 0;font-size:14px}
input:checked+label{background:#1a364a;color:white}input:focus-visible+label,summary:focus-visible{outline:3px solid #ae4908;outline-offset:3px}
input{position:absolute;opacity:0;width:1px;height:1px}.panel{display:none}#chosen:checked~.chosen,#last:checked~.last{display:block}
@media(max-width:700px){.grid{grid-template-columns:1fr}article{padding:12px}table{font-size:12px}td,th{padding:7px 2px}
main{padding-top:16px}.eyebrow{letter-spacing:.04em}label{padding:7px 9px}section{padding:18px 0}.value{font-size:26px}}
@media print{.panel{display:block}label{display:none}article{break-inside:avoid}}
"""


def table(headers, rows):
    # Column content is HTML-escaped here, including case names and sample text.
    head = ''.join(f'<th scope="col">{escape(title)}</th>' for title in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{escape(str(cell))}</td>' for cell in row) + '</tr>' for row in rows)
    return f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def validation(doc, order):
    full, local = [doc['arms'][name] for name in ARMS]
    cards, changes = [], []
    for field, step in [('validation_nll', full['step']), ('final_validation_nll', full['final_step'])]:
        a, b = full[field], local[field]
        delta = [right - left for left, right in zip(a, b, strict=True)]
        changes.append(delta)
        i = order[0]
        cards.append(f"""<article><h3>Step {step}</h3><div class="value">{delta[i]:+.4f}</div>
          <p><span class="full">Full {a[i]:.4f}</span> &nbsp; <span class="local">Local {b[i]:.4f}</span></p>
          <small>Across 32 cases the mean change was {fmean(delta):+.4f}.
          Loss rose on {sum(x > 0 for x in delta)} cases.</small></article>""")
    rows = [(doc['cases'][i], *(f'{v[i]:+.5f}' for v in changes)) for i in order]
    results = table(['Validation case', 'At save', 'Final'], rows)
    return f"""<section><h2>Largest signed change at the save</h2>
      <p><code>{escape(doc['selected']['case'])}</code></p><div class="grid">{''.join(cards)}</div>
      <details><summary>All 32 paired changes, ranked at the save</summary>{results}</details></section>"""


def chart(doc):
    arms = doc['arms']
    step, end = arms['full']['step'], arms['full']['final_step']
    losses = {k: [number(row['loss']) for row in arm['trace']] for k, arm in arms.items()}
    low, high = math.floor(min(map(min, losses.values()))), math.ceil(max(map(max, losses.values())))
    require(0 <= low <= high <= 1000)
    high = max(high, low + 1)
    def x(index):
        return 36 + 638 * index / (end - 1)
    marks = ''.join(f'<path stroke="#d6dedc" d="M36 {y}h638"/><text x="4" y="{y + 6}">{v:g}</text>'
                    for v, y in [(high, 14), ((high + low) / 2, 93), (low, 172)])
    marker = x(step - 1)
    for arm in ARMS:
        points = ' '.join(f'{x(i):.1f},{14 + 158 * (high - loss) / (high - low):.1f}' for i, loss in enumerate(losses[arm]))
        marks += f'<polyline class="{arm}" points="{points}" fill="none" stroke="currentColor" stroke-width="2.5"/>'
    return f"""<section><h2>Training loss</h2><article>
      <p><b class="full">Full attention</b> &nbsp; <b class="local">Local window</b></p>
      <svg viewBox="0 0 700 210" role="img" aria-label="Training loss over {end} updates">
      {marks}<path d="M{marker} 8V176" stroke="#1a364a" stroke-dasharray="5 4"/>
      <text x="36" y="200">1</text><text x="{marker}" y="200" text-anchor="middle">Save · {step}</text>
      <text x="674" y="200" text-anchor="end">{end}</text></svg>
      <small>Each point measures the training batch before its update. The save contains weights after that update.</small>
      <details><summary>Loss for every update</summary>{table(['Update', 'Full', 'Local'],
        [(i + 1, *(f'{losses[k][i]:.6f}' for k in ARMS)) for i in range(end)])}</details></article></section>"""


def attention(doc, blocks):
    panels = []
    for key, cls in [('selected', 'chosen'), ('last_query', 'last')]:
        items = {name: arm[key] for name, arm in doc['arms'].items()}
        q = items['full']['query']
        cards = []
        for block in blocks:
            rows = {name: item['blocks'][block]['attention'] for name, item in items.items()}
            peak = max(max(r['weights']) for r in rows.values())
            content = f'<h3>{escape(block)} · head 0</h3>'
            for name in ARMS:
                weights = rows[name]['weights']
                mass = math.fsum(weights[:max(0, q - 31)])
                bars = ''.join(f'M{3 * i + 1} 64v{-62 * y / peak:.3f}' for i, y in enumerate(weights) if y)
                content += f"""<b class="{name}">{name.title()}</b> · {rows[name]['allowed']} keys
                  <svg viewBox="0 0 384 65" role="img" aria-label="Attention by key for {name} at query {q}">
                  <rect width="384" height="65" fill="#f1f3f2"/><rect x="{max(0, q - 31) * 3}" width="{min(q + 1,32)*3}"
                  height="65" fill="#dfe6e4"/><path class="{name}" stroke="currentColor" stroke-width="2" d="{bars}"/></svg>
                  <p class="note">{mass:.2%} of attention falls before the local window.</p>"""
            cards.append(f'<article>{content}<small>Shared peak {peak:.2%}</small></article>')
        panels.append(f"""<div class="panel {cls}"><p>Next-byte loss at query {q} was
          <b class="full">{number(items['full']['nll']):.4f}</b> with full attention and
          <b class="local">{number(items['local']['nll']):.4f}</b> with local attention.</p>
          <div class="grid">{''.join(cards)}</div></div>""")
    return f"""<section><h2>Where the saved models attended</h2>
      <fieldset><legend>Inspect the largest token loss increase or the last prediction on the same case.</legend>
      <input type="radio" name="query" id="chosen" checked><label for="chosen">Largest change</label>
      <input type="radio" name="query" id="last"><label for="last">Last query</label>{''.join(panels)}</fieldset>
      <p class="note">Keys run from 0 to 127. Shading marks the local window. Bars show reconstructed
      probabilities for one head. They cannot establish the cause of a loss change.</p></section>"""


def updates(doc, blocks):
    cards, costs, raw = [], [], []
    for name in ARMS:
        arm = doc['arms'][name]
        replay = arm['replay']
        observed = replay['observation']
        require(observed['optimizer'] == 'AdamW')
        rows = []
        for block in blocks:
            param = observed['parameters'][block + '.output.weight']
            require(param['optimizer']['step'] == replay['step'])
            rows.append([observed['activations'][block]['rms'], param['gradient']['l2'],
                         param['optimizer']['exp_avg']['l2'], param['optimizer']['exp_avg_sq']['l2'],
                         param['delta']['l2']])
        labels = ['Activation RMS', 'Gradient L2', 'First moment L2', 'Second moment L2', 'Update L2']
        cells = [(label, *(f'{number(x):.5g}' for x in values))
                 for label, values in zip(labels, zip(*rows, strict=True), strict=True)]
        suffix = replay['suffix']
        cards.append(f"""<article><h3 class="{name}">{name.title()} attention</h3>
          {table(['Measure', *blocks], cells)}
          <p class="note">Replay matched {escape(str(suffix['final_tensors']))} final tensors.</p></article>""")
        medians = replay['median_seconds']
        plain, measured = medians['plain'], medians['probes']
        costs.append([name.title(), f'{1000*plain:.2f}', f'{1000*measured:.2f}', f'{measured/plain - 1:+.1%}'])
        for pair in replay['pairs_seconds']:
            raw.append([name.title(), pair['first'], f"{1000*pair['plain']:.2f}", f"{1000*pair['probes']:.2f}"])
    step = doc['arms']['full']['step']
    return f"""<section><h2>Replay of update {step + 1}</h2><p>Block outputs and attention output weights.
      Gradients are measured after clipping. AdamW moments are measured after the step.</p>
      <div class="grid">{''.join(cards)}</div></section>
      <section><h2>Probe cost</h2>
      {table(['Attention', 'Plain (ms)', 'Probes (ms)', 'Change'], costs)}
      <p class="note">Medians of four timed update pairs on a shared CPU. Negative changes can reflect timing noise.
      Loading, verification and evaluation are excluded.</p>
      <details><summary>Timing pairs in measurement order</summary>
      {table(['Attention', 'First', 'Plain (ms)', 'Probes (ms)'], raw)}</details></section>"""


def evidence(doc, sha):
    cards = []
    for name in ARMS:
        arm = doc['arms'][name]
        sample = arm['sample']
        require(sample['seed'] == 23 and sample['prompt'] == 'def count(items):\n    ')
        generated = bytes.fromhex(sample['hex'])
        require(len(generated) <= 32)
        cards.append(f"""<article><h3 class="{name}">{name.title()} attention</h3>
          <pre>{escape(repr(generated))}</pre><details><summary>Checkpoint evidence</summary>
          <p>Run<br><code>{arm['run']}</code></p>
          <p>Checkpoint<br><code>{arm['checkpoint']}</code></p>
          <p>Validation run<br><code>{arm['validation']}</code></p>
          <p>Training revision<br><code>{doc['products'][arm['run']]['commit']}</code></p>
          </details></article>""")
    return f"""<section><h2>Samples from the save</h2>
      <p>Seed 23 · Up to 32 raw bytes following <code>def count(items):</code> and an indented newline.</p>
      <div class="grid">{''.join(cards)}</div></section>
      <footer>Offline view of a saved observation. The reader checks report consistency.
      To verify the original products, rerun the diagnostic on the trusted project.
      <p>Report SHA-256<br><code>{sha}</code></p></footer>"""


def render(raw):
    require(0 < len(raw) <= LIMIT)
    try:
        doc = json.loads(raw)
        json.dumps(doc, allow_nan=False)
        order, blocks = validate(doc)
        arm = doc['arms']['full']
        params = arm['replay']['suffix']['final_parameters']
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Decoder checkpoint comparison · Tuldok</title><style>{STYLE}</style></head>
<body><main><header><p class="eyebrow">Tuldok &nbsp; / &nbsp; Decoder diagnostics &nbsp; / &nbsp; Seed&nbsp;{doc['seed']}</p>
<h1>Full attention vs. a 32-token window</h1>
<p>{params:,} parameters · CPU {arm['settings']['precision'].upper()} training · FP32 validation</p>
<p class="note">Changes are local minus full loss in nats per byte. Positive values mean worse predictions with local attention.
This comparison covers one seed on a fixed validation panel.</p></header>
{validation(doc, order)}{chart(doc)}{attention(doc, blocks)}{updates(doc, blocks)}{evidence(doc, hashlib.sha256(raw).hexdigest())}
</main></body></html>
"""
    except (KeyError, TypeError, IndexError, OverflowError, RecursionError, AttributeError) as exc:
        raise ValueError('Incomplete decoder diagnostic.') from exc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    with args.report.open('rb') as src:
        page = render(src.read(LIMIT + 1))
    with args.destination.open('x', encoding='utf-8') as output:
        output.write(page)
