# S9 · Does density feedback explain the worse plume forecast?

## Before implementing or measuring the intervention

[S8](s8-endpoint-error.md) decomposed the final error at Gather
updates 2,500 and 3,500. The later checkpoint lost 0.788 percentage
points. The signed contribution from changes in routing rose 1.314
points. That accounting holds the recorded path fixed. What happens
if the model makes different routing decisions during the rollout?

Use the same interrupted S6 trajectory and 12 validation families.
Reproduce S8 first. Keep each checkpoint, action and starting field
fixed. At each affected step feed the true **previous** density into
the network that chooses the five weights. Apply those weights to
the model's own evolving field. Never replace the transported density,
supply the next truth to the network or change the training. This
uses information unavailable to a free forecast. Exclude it from
ordinary scores, selection, and test evaluation.

Compare four policies. Free uses the ordinary forecast. Prefix
guides routing only through step 8, before the command fork.
Suffix guides only steps 9–48. Full guides every step. For each
report step 48 relative L2, average the two commands per family,
then average families. Compare late minus early on identical cases.
The primary result is the free gap minus the full gap. A positive
difference means feedback increased the late disadvantage. Only
call it a reversal if the full gap is negative. Report family signs,
both commands, and the same result leaving out each family. Use
prefix and suffix descriptively, including the interaction computed
as full minus prefix minus suffix plus free in the checkpoint gaps.
Do not treat commands or checkpoints as independent replications,
or infer how a retrained model would behave.

Require verified parentage, trainer and data compatibility, identical
default outputs and scores, and an independent replay of all four
policies at both checkpoints. For the replay construct the routing
inputs and neighbor lookup explicitly. Check each command endpoint
within 1e-5 relative L2 units and the reported arithmetic within
1e-12. Test a model insensitive to density, a model sensitive to it,
a broken input and the fork boundary. Reuse routing work from the
existing teacher prediction. Count network evaluations and measure
elapsed cost for the full diagnostic. No comparative speed claim.

Use the S7 restore procedure, CPU only, PyTorch 2.10.0+cu128 with
CUDA hidden, one math thread on CPU 4, a 4 GiB client limit and no
swap. Keep the original pilot and desktop library untouched. Archive
the derived comparison with source IDs and the earlier scores.
