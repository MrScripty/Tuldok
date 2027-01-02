"""Write a private, relocatable file guide beside a verified product copy."""
from collections import defaultdict
from html import escape
from itertools import groupby
import os
from pathlib import Path
import tempfile
from urllib.parse import quote_from_bytes

from . import saved_products


MAX_FILES = 50_000
MAX_PATH_BYTES = 8 << 20

HEADER = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Saved outputs · Tuldok</title>
<style>
body{margin:auto;max-width:64rem;padding:1.4rem 5%;background:#f5f7f5;color:#162f3b;
 font:1rem/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
header{padding:1rem 0;border-bottom:1px solid #cddbd6}
header strong{letter-spacing:.14em;color:#126053;font-size:.85rem}
h1,h2,p{margin:.5rem 0}h1{font-size:clamp(2rem,5vw,3rem)}h2{margin-top:2rem}
a{color:#07586c;text-underline-offset:.2em}
nav{display:flex;gap:1rem;flex-wrap:wrap;margin-top:1rem}
article{padding:1rem 1.2rem;margin:.75rem 0;border:1px solid #cfddd9;background:white;border-radius:.7rem}
article:target{outline:3px solid #126053;scroll-margin-top:1rem}
article div,li{display:flex;flex-wrap:wrap;gap:.35rem 1rem;justify-content:space-between}
article strong{font-size:1.1rem}code{font-size:.9rem;white-space:pre-wrap}
summary{cursor:pointer;color:#095648;font-weight:600}
ul{padding:0}li{border-top:1px solid #dae4df;padding:.4rem 0;align-items:baseline}
span{font-variant-numeric:tabular-nums}
</style>
<header><strong>TULDOK / LOCAL COPY</strong><h1>Saved outputs</h1>
"""


def _label(text):
    return escape(text if text.isprintable() else repr(text))


def _count(count, noun):
    return f'{count:,} {noun}' + ('' if count == 1 else 's')


def _title(item):
    return item['reference'] + (' · ' + item['subject'] if item['subject'] else '')


def _connections(inputs, products):
    if inputs is None:
        return {}
    by_id = {p['run_id']: p for p in products}
    forward = defaultdict(list)
    links = {}
    for run, edges in inputs.items():
        parents = []
        for name, edge in (edges or {}).items():
            source = edge['run_id']
            role = 'Subject model' if name == '{recipe}' else 'Input ' + name
            output = ' · ' + edge['output'] if edge['output'] else ''
            label = escape(role + output)
            if source in by_id:
                parents.append(f'{label} → <a href="#run-{source}">{escape(_title(by_id[source]))}</a>')
                forward[source].append(f'<a href="#run-{run}">{escape(_title(by_id[run]))}</a>')
            else:
                parents.append(f'{label} → {escape(edge["reference"])} · outside this copy · <code>{source}</code>')
        if not parents:
            parents.append('Input history unavailable' if edges is None else 'No recorded product inputs')
        links[run] = '<p>' + '<br>'.join(parents) + '</p>'
    for run, users in forward.items():
        links[run] += '<p>Used by ' + ' · '.join(dict.fromkeys(users)) + '</p>'
    return links


def _product(out, item, files, base, connections):
    run = item['run_id']
    title = _title(item)
    state = 'Adopted' if item['adopted'] else 'Working files' if item['scratch'] else 'Committed'
    revision = f' · <code>{item["commit"]}</code>' if item['commit'] else ''
    out.write(f'<article id="run-{run}"><div><strong>{escape(title)}</strong>'
              f'<a href="{base}/{run}/" aria-label="Open folder for {escape(title)}">Open folder</a></div>'
              f'<p>{state}{revision}</p><p>Run <code>{run}</code></p>'
              f'{connections}<details><summary>{_count(len(files), "file")} · {_count(sum(n for _, n in files), "byte")}</summary>'
              f'<p>Output SHA-256 <code>{item["content_sha256"]}</code></p><ul>')
    for path, size in files:
        out.write(f'<li><code>{_label(path)}</code><span>{_count(size, "byte")}</span></li>')
    out.write('</ul></details></article>\n')


def _write(out, name, inventory, files, count):
    base = './' + quote_from_bytes(os.fsencode(name), safe='')
    products = sorted(inventory['products'], key=lambda p: (
        not p['reference'].startswith('recipes/'), p['reference'], p['subject']))
    groups = {key: list(rows) for key, rows in groupby(products, lambda p: p['reference'].split('/')[0])}
    size = sum(n for entries in files.values() for _, n in entries)
    out.write(HEADER)
    out.write(f'<p>{_label(name)} · {_count(len(products), "run")} · {_count(count, "file")} · '
              f'{_count(size, "byte")}</p><p>Project <code>{inventory["project_id"]}</code></p>'
              '<p>Files matched the inventory when this page was created. Recheck after moving or editing '
              'with <code>tu verify-products DIRECTORY</code>. Open files only from sources you trust.</p>'
              f'<nav><a href="{base}/products.json">Inventory JSON</a>')
    for key, rows in groups.items():
        out.write(f'<a href="#{key}">{key.title()} ({len(rows)})</a>')
    out.write('</nav></header><main>')
    links = _connections(inventory.get('inputs'), products)
    if links:
        out.write('<p>Follow recorded product inputs by run ID. Used by lists only consumers in this copy. '
                  'Design parents and checkpoint restores are separate.</p>')
    else:
        out.write('<p>This copy has no input history. To include it, export again with '
                  '<code>products --save-to DIRECTORY --with-lineage</code>.</p>')
    for key, rows in groups.items():
        out.write(f'<h2 id="{key}">{key.title()}</h2>')
        for item in rows:
            _product(out, item, files[item['run_id']], base, links.get(item['run_id'], ''))
    out.write('</main></html>\n')


def create(directory):
    """Publish a complete index without changing the copy or replacing another file."""
    root = Path(directory)
    if root.is_symlink():
        raise ValueError('Choose the saved directory directly, without a symbolic link.')
    root = root.resolve(strict=True)
    page = root.with_name(root.name + '.html')
    if os.path.lexists(page):
        raise FileExistsError(f'Move the existing {page.name} before creating a new index.')
    files = defaultdict(list)
    count = path_bytes = 0

    def record(run, path, size):
        nonlocal count, path_bytes
        count += 1
        path_bytes += len(os.fsencode(path))
        if count > MAX_FILES or path_bytes > MAX_PATH_BYTES:
            raise ValueError('Too many files or path bytes for a page. Verify this copy without --index.')
        files[run].append((path, size))

    inventory = saved_products.verify(root, record=record)
    with tempfile.TemporaryDirectory(dir=root.parent) as staging:
        pending = Path(staging) / 'index'
        with pending.open('x', encoding='utf-8') as out:
            os.fchmod(out.fileno(), 0o600)
            _write(out, root.name, inventory, files, count)
        if saved_products._inventory(root) != inventory:
            raise ValueError('Saved run metadata changed while writing the index.')
        os.link(pending, page)
    return inventory, page
