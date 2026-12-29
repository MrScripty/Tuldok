# W42 · Does JEPA benefit more at the same displacement?

The [previous transfer](https://github.com/MrScripty/Tuldok/pull/446)
applied the mean correction learned for each objective on another
cohort. JEPA moved by 7/24 of the commanded displacement and direct
by 41/192. Is differential improvement an artifact of moving one
forecast further?

## Design before observing the new panel

Use the original six pairs from the readouts study and twelve from
replication. Freeze both networks and both readouts. Apply no shift,
41/192 and 7/24 to **every** output. Both models see the same true
commands. Forecast step 16 from step 8 for both branches of 128 new
sharp families beginning at 79000000. Verify distinct starts against
the original scenes and earlier motion panels. Use periodic translation
with Nyquist phase held fixed. Preserve the W17 relative L2 score per
field. Translate density before computing gradient magnitude. Also
translate directly predicted magnitude. No tuning or new training.

Average futures within family, families within fit and paired fits
within each cohort. Report individual seeds and all arms. For each
fixed displacement, subtract direct improvement from JEPA improvement
in density error, where improvement is raw minus shifted. Require all
four lower bounds above zero to support greater benefit at equal
displacement. Require both arms to improve in each cohort at both
settings to conclude a common lag. Neither test establishes a cause
during training.

Secondary checks, reported irrespective of the primary result

* At each shift subtract the JEPA minus direct learned magnitude gap
  from the derived magnitude gap. Check for positive lower bounds and
  mean swings over one percentage point, separately by cohort.
* Contrast longer against shorter displacement for each model and
  report the difference in those gains. Recreate the unequal treatment
  and report how much of its gap reduction changes at each common shift.
  Keep every result even if longer displacement increases direct error.

Use two-sided 95% paired t intervals across fit seeds. Assume independent
approximately normal contrasts conditional on this panel. Prior reuse
of weights, common simulator and a shared test panel limit inference.
No independent intervals across pixels or futures.

Verify every row against separately reconstructed ridge probes using
a different shift algorithm with absolute and relative tolerance 1e-9.
Verify byte-identical independent replay, active earlier run IDs,
and zero builds for note-only changes. Limit each new step to 0.1 CPU
hours wall time on one math thread and 0.1 GB output. Keep both projects.
