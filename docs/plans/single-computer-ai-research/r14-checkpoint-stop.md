# R14 · Stop a fit between scheduled saves

## Protocol before implementation

B33 repeated two updates on each restart. For a planned interruption
the researcher can ask a participating trainer to save the next safe
state. Keep immediate cancellation, resource limits, ordinary errors
and unexpected crashes independent of this choice.

Exercise a live committed recipe in a private PostgreSQL project. Opt
in after constructing the trainer. A request must be specific to one
running attempt, retryable, and incapable of publishing a partial
product. Test refusal before opt-in, a late request, an invalid save
and ordinary cancellation. A trainer that exits unsuccessfully without
a verifiable completion receipt must not be credited with a save.
Use the existing review and integrity checks when continuing.

Use the model-families sound pilot at seed 17, 240 updates, unchanged
training settings on one CPU with a 3 GiB limit. Request a stop after
observing at least 150 updates. The ordinary midpoint is update 120.
Check that the stopped attempt has a later verified checkpoint and zero
logged steps to repeat. Continue that exact step. Require all 240
training rows and final weight tensors to match an uninterrupted run.
Report request to exit and remaining work. Include any missed window
or failed comparison. Keep the runs and evidence privately. This tests
lost work on a planned interruption, not speed against a competing tool
or protection from unplanned failures.

## Follow-up after the audio study

The audio trainer completed before requests from fresh CLI processes
reached it. Repeat on the model-families policy gradient controller
at seed 17 with its custom optimizer. Use a fresh CLI process after
observing 210 of 360 updates, past the periodic save at 180. Use the
same single CPU, memory cap and equality checks. Accept a missed
window as a failure to demonstrate the stop, preserving the completed
fit. Do not delay the trainer to make the window easier to hit.
