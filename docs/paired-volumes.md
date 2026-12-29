# Inspect a multi-stage result

Run `python -m tuldok_project run FOLDER RUN_ID --lineage` in the Tuldok environment. Add `--json` for a machine-readable record. Each committed producer is listed once. Follow each named input to its exact run and output. Give roles meaningful names in the step definition, for example `clean_train`, `rollout` and `held_out`. A selection or verification dependency can appear in the graph without contributing samples to the fit. Check the recorded input name and the producer code.

This view follows recorded IDs even if a newer product occupies the same name. It reads metadata only. It does not verify current file contents. Only successful committed runs qualify. Missing, cyclic or inconsistent records yield unavailable history. Over 64 runs yields truncated history. Neither state publishes a partial graph. An unavailable trace doesn't establish independence.

For a resumed fit, follow `checkpoint_history.selections` from the latest
step back to earlier interrupted attempts. These attempts are separate
from successful product inputs. Check the history's own state before
assuming the list is complete. A recorded checkpoint identity alone
cannot establish that the saved files are intact.

## Inspect a dataset in 3D

Open **Data**, select **3D voxels only** and choose **View 3D voxels**.
Pick a record, drag the canvas to rotate, and use **Play** or the time
slider. **Layers** cuts away upper layers. **Depth** exposes a vertical section along Z. **Solids only** hides the scalar.
The cutoff changes the surface, while the reported volume integrates the
original fractions over all unmasked cells. Use **Files** to read the other
outputs. Selecting a declared binary file there opens the same viewer.

The **below cutoff** percentage measures the share of the first material's
full-grid volume in unmasked cells that fall below the selected fraction.
A cell just below 0.50 stays below that cutoff. Camera position and cutaways
do not affect the calculation. A surface can disappear while its material
remains dispersed across cells.

Select **Fraction slice** to inspect those mixed cells on an XY plane.
**Depth** selects the Z layer. The colours range from dark at zero through
blue at one, with solids in orange. The slice follows the same playback
clock and uses the same frame. Switching back restores the 3D settings.

A dataset can declare this layout in its definition.

```json
{
  "view": {
    "files": "samples/*.bin",
    "kind": "file",
    "volume": {
      "format": "masked-f32le-v1",
      "frames": 71,
      "step_seconds": 0.1,
      "labels": ["Liquid", "Gas", "Solid"],
      "grids": {
        "samples/release.bin": {
          "counts": [40, 12, 6],
          "spacing": 0.0625,
          "frame_bytes": 11528
        }
      }
    }
  }
}
```

Each grid names a regular file under the product, with XYZ counts and
cubic spacing in metres. The file starts with one byte per cell, 1 for a
solid and 0 elsewhere. Each frame starts with a little-endian float64
timestamp in seconds, followed by one little-endian float32 fraction
between 0 and 1 per cell. Both arrays use X fastest, then Y, then Z.
Include any trailing fields in `frame_bytes`. The clock starts at zero.

Optional grid fields include a human-readable `caption` and `section_z`,
the initial number of visible layers along Z, starting at the back.
Changing either cutaway leaves the volume measurement unchanged.
For a grid translating along periodic X, set `periodic_x_translation`
to true. Insert one little-endian float64 displacement in metres immediately
after each timestamp and include those eight bytes in the frame stride.
The viewer translates the mask and field together in world coordinates,
splitting cells at the periodic boundary. This layout assumes rigid translation.

The browser checks total length, requested ranges, mask, sampled timestamps
and fraction bounds. It reads the mask and the selected fraction field
on demand. It does not hash the full file. A malformed sample clears the
view. The display uses 255 fraction levels plus a solid colour.

The limits are 4,096 declared grids, 10,000 frames per file, 4,096 cells
per axis and four million cells per grid. Files in archives need unpacking
for byte-range access. Other binary layouts require their own reader.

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
