# F4 · Does a clock improve steering?

## Protocol before training

The two policies in the previous [control pilot](../../../examples/model-families/)
differed in avoidable late cost. Test whether observing the finite
horizon helps new policies make the final ten choices. These new
fits cannot establish why those two particular seeds diverged.

Fork model-families revision `487aeef5`. Use 16 consecutive fresh
training seeds 101–116. Within each seed initialize two 3–24–3
tanh networks identically. Keep signed momentum, learning rate 0.008,
entropy term, 360 updates, batch 64 and 20 actions from the pilot.
The third input is either zero or a linear clock from +1 on decision
one to −1 on decision twenty. Match initial states and random streams
for action sampling. Sampled actions and subsequent states can differ.
Check every update's generator digest. Use one CPU math thread,
CPython 3.12, PyTorch CPU 2.14, no CUDA, private PostgreSQL 16 and
a 4 GiB client limit without swap. Allow 300 seconds per run.
Use all final fits without selection.

Draw 512 fresh starts once with the pilot generator and seed 81629.
Advance all of them through ten steps with the same fixed controller
taking the negative sign of position plus three times velocity.
Measure the greedy policy's **remaining ten-step cost** from those
identical states. Any optimal remaining cost would cancel in a paired
difference. This isolates late decisions under one handover rule.
Also report total greedy cost from the original starts and the effect
of setting the clock to zero at evaluation on the same handovers.
This last intervention checks reliance on time and may cause input
distribution shift. Use the pilot's float32 simulator.

For each seed average each cost over the fixed panel. Report clock
minus constant. Require both a lower mean late cost across seeds and
a two-sided exact paired sign test below 0.05 to declare improvement.
Omit exact ties for that test. Treat training seeds as the independent
units conditional on these starts. Report all paired differences,
including losses. Other outcomes are descriptive. Recompute the
scores from saved actions within 1e-5 absolute cost and check the
paired results against Tuldok. Rebuild in fresh storage and compare
all actions, weights and measurements exactly. Preserve the new
study as a Git child with its actual evaluation-to-fit links.
