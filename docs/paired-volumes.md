# Inspect a multi-stage result

Run `python -m tuldok_project run FOLDER RUN_ID --lineage` in the Tuldok environment. Add `--json` for a machine-readable record. Each committed producer is listed once. Follow each named input to its exact run and output. Give roles meaningful names in the step definition, for example `clean_train`, `rollout` and `held_out`. A selection or verification dependency can appear in the graph without contributing samples to the fit. Check the recorded input name and the producer code.

This view follows recorded IDs even if a newer product occupies the same name. It reads metadata only. It does not verify current file contents. Only successful committed runs qualify. Missing, cyclic or inconsistent records yield unavailable history. Over 64 runs yields truncated history. Neither state publishes a partial graph. An unavailable trace doesn't establish independence.

## Compare one case

1. Use the run’s product directory to locate a paired `.tvol` file. In the project workspace choose **3D replay**. You can also open [volumes.html](../static/project-workspace/volumes.html) directly in Chromium. Use localhost or a secure browser context for digest verification.
2. Select the file. The two cameras and the clock move together. Arrow keys step through samples, Home and End select the endpoints. **First failure** jumps to the earliest error strictly exceeding the producer’s tolerance. The clock uses the actual indexed seconds, including irregular intervals.
3. Adjust orbit and elevation to see behind a body. The fraction cutoff controls the visible surface only. Solids only reveals geometry occluded by the phase. Check the numerical score independently of the quantized display. A missing or damaged sample clears both views. Move to a different time to continue.

Files stay local. This viewer verifies individual frame bytes against the selected index. Compare the reference and checkpoint identities with your recorded evidence before relying on the index. The file chooser remains a manual step. The viewer does not discover files or execute project code.

## Paired volume v1

Start with a little-endian unsigned 32-bit byte count followed by that many bytes of UTF-8 JSON, at most 2 MiB. The object carries these fields.

| Key | Meaning |
|---|---|
| format | `paired-volume-v1` |
| case, metric, labels | Nonempty case and error names, and a pair of view names. Each string is at most 160 UTF-16 code units. |
| counts, spacing | Three XYZ cell counts from 1 to 4096, at most four million cells total. One positive finite edge length in metres for all axes. |
| source, checkpoint | Lowercase SHA-256 hex digests of the reference and model artifacts |
| threshold | Finite nonnegative upper tolerance |
| frames | 1–10,000 entries with strictly increasing nonnegative `seconds`, nonnegative `error`, both finite, and `sha256` for the entire pair or null for a missing pair |

Append one fixed-size slot per entry, first view then second, one byte per cell, X fastest, then Y (up), then Z. Values 0–254 encode a fraction from zero to one. Reserve 255 for solid. Missing slots retain their full length. The producer must align both volumes to the same physical box, location and instant, and compute scores from source precision before quantizing. Include all expected samples, even gaps. A null entry may carry an independently known score. No interpolation or time matching occurs in the viewer.

Run `node tests/test_project_volumes.cjs` for file-contract tests. With Playwright installed, `node tests/browser_paired_volumes.cjs /path/to/example.tvol` checks a pair that starts equal and visibly diverges before its last sample. Set `CHROMIUM` to an installed executable if needed.
