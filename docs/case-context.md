# Inspect authored case context before interpreting a statistic

From an installed Tuldok checkout, without a database:

```sh
tu case-context PROJECT \
  --revision FULL_COMMIT --benchmark BENCHMARK_NAME --subject SUBJECT_NAME
```

`tu` runs `python -m tuldok_project`; `case-context` is listed in its
top-level help. The original `python -m tuldok_project.case_context` entry
point accepts the same arguments and returns the same JSON and exit statuses.
Both emit JSON by default (no `--json` flag is needed).

This optional query returns compact JSON from one exact, locally available Git
commit. It does not run project code, fetch missing history, open a product
store or change the project. It is separate from saved-comparison v1; old
reports and their verification rules are unchanged.

The query returns:
- Benchmark description (at most 1,200 characters, with an explicit truncation
  flag) and its declared cases count, dataset reference and split.
- The selected recipe's description, if available.
- Exact project-relative file and blob citations for the manifest, definitions
  and referenced cards. Card **contents are neither read nor returned**.
- Explicit unknowns for independent unit, nested repetitions, holdout status
  and case identity pairing. A count or a split called "heldout" is not proof
  of independence or held-out evaluation.

Descriptions are project-authored, untrusted text, not instructions and not
verified facts. No natural-language inference is performed. For example,
"100 people, six images each" or "10 environments, five episodes each" remains
a declaration: do not automatically treat 600 images or 50 episodes as
independent samples. Inspect the cited methods and original observations
before choosing an independent unit or evaluating an inference.

Existing benchmark schemas have no structured independent-unit or nesting
contract. This query does **not** introduce one or certify prose as structured
sampling metadata. Missing methods stay unknown; a later explicit sampling
contract needs a separate design and evidence.

## Pinned Lab example (no evaluation or training)

```sh
python -m tuldok_project.case_context "$LAB/projects/surrogate-lab" \
  --revision 113ad75b13d2742e0b615acfaf82b028fc16c5b8 \
  --benchmark matched-gpu-generators-and-f64-baseline-k4-same-64-cases \
  --subject b4-fixed-viscosity
```

At this revision the benchmark description says "population consumed" and
declares 64 cases. The selected recipe points to
`notes/fits/full-ai-temporal-b4-fixed-viscosity-train--c46a165da290edc5.md`.
Its citation lets a reader inspect the authored methods separately; this
query does not extract the card's 16 fitting scenes and four starts into
verified sampling fields. It must not label those cases independent or
held-out based on the count.

Follow the methods citation at the same revision. Pass the card path
relative to `notes/` (strip that leading directory):

```sh
tu note "$LAB/projects/surrogate-lab" \
  fits/full-ai-temporal-b4-fixed-viscosity-train--c46a165da290edc5.md \
  --revision 113ad75b13d2742e0b615acfaf82b028fc16c5b8
```

The optional full commit ID makes `note` read only the exact committed
regular UTF-8 note, up to 1 MiB, even if the working note differs. It
does not fetch missing history, run anything, or verify the author's
scientific statements. Without `--revision`, `note` reads the working
copy instead.

Missing recipe definitions or regular card files are marked unavailable.
Symlinks are never followed; non-UTF-8 card references are refused. Overlong split names (more than 256 characters)
and card references (more than 512 characters) are refused rather than
silently changing identifiers. Other read errors use machine-readable
refusal codes. Unknown revisions are never fetched automatically.

## Carry exact citations into a research note

Add `--markdown` to either entry point for a copyable note. For example:

```sh
tu case-context PROJECT --revision FULL_COMMIT \
  --benchmark BENCHMARK_NAME --subject SUBJECT_NAME --markdown
```

The note includes the repository-relative Git path, exact commit and blob for
available definitions and methods cards. It carries authored descriptions,
declared cases, truncation and unavailable states alongside all four unknown
sampling fields. It is a representation of the same context, **not a generated
finding or evidence that a claim is true**. Card bodies are still not read.
Authored text and paths are JSON-escaped code spans, not active links or HTML;
inspect cited methods separately before asserting a scientific conclusion.

This output is opt-in and does not change versioned JSON or saved-comparison
reports. Refusals remain the same machine-readable JSON with nonzero status,
even when `--markdown` is selected. No file is saved automatically. Review a
note before copying it into Git or sharing its project-authored content.

## Read a known methods line citation without returning the whole note

When a reviewer or authored citation already identifies lines, add an explicit
range at the same commit, for example `--lines 5:11` to the pinned Lab `note`
command above. Line numbers are 1-based and inclusive; only LF separates lines.
The command returns the original bytes of those lines, preserving CRLF and a
missing final LF. It adds no header. Keep the commit, path and range with the
excerpt when citing it; this command does not discover relevant lines or decide
whether an excerpt is sufficient scientific context.

The Python equivalent returns bytes and raises `v1.Error` on expected refusal:

```python
from tuldok_project import v1
excerpt = v1.read_committed_note(project, "fits/methods.md",
                                revision=full_commit, lines=(5, 11))
```

Ranges require `--revision`, contain at most 200 lines and return at most 64 KiB.
Coordinates must be positive integers no larger than 1,048,576. An invalid or
out-of-bounds range fails without printing a partial excerpt. The entire
regular UTF-8 note is still read and validated against the existing 1 MiB cap
before selection, so slicing cannot hide damaged bytes elsewhere in the note.
Omitting the range preserves the full pinned-note output. This bounds delivery,
not Git I/O or measured token usage, and does not establish scientific quality.
