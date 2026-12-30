# M11 · What can the interrupted plume model learn by training longer?

## Before reading the validation scores

The two interrupted gather attempts of the retained S6 study belong to
one seed (17). Use all four verified saves, at steps 2,000, 2,500,
3,000 and 3,500. Compare 2,500 to 3,500 as the primary pair because
the continuation started at the former checkpoint. The other two saves
check whether a change is consistent across the intervening trajectory.
Use CPU FP32 inference with CUDA hidden, the original PyTorch build and
one math thread. Use only the twelve validation families, keeping both
command sequences together. Do not run training, score reserved test
cases, alter the preselected finalist or treat saves as independent fits.

1. Does continued optimization help? Compute the mean of each family's
   two relative L2 errors at step 48. Report the mean change and count
   of families that got worse. Compare one-step errors using the true
   previous field. Show the worst regression with synchronized fields.
2. How much one-step squared error is unavoidable for any gather rule?
   For every true previous field, compute the smallest and largest of
   the five densities available at each destination on the periodic
   grid. The softmax mixture cannot leave this interval. Project the
   true next density onto the interval. Sum squared projection errors
   across cells, times and branches and divide by total squared
   one-step error. Also report the range across families. This is a
   lower bound that permits independent coefficients for every cell.
   Verify that actual one-step predictions stay within the interval
   and the bound holds within 1e-6 absolute tolerance per density.
3. Can a wrong total alone explain the endpoint error? Scale each
   forecast's last frame to its known initial mass. Report its mean
   relative error and count of improved families. A mean residual
   above 1% rules out a pure global scaling error at this tolerance.
   The correction tests the last frame only. It cannot identify the
   dynamics responsible for the spatial error.

Reject unverified checkpoints, incompatible trainer or data, mixed fits
and incomplete or nonfinite forecasts. Preserve exact run and checkpoint
identities and all case scores. Compare aggregate metrics independently
within 1e-6 and repeat from the restored database. Use an offline
interactive view to inspect both commands and the signed errors. Report
the limits of this single trajectory and leave final evaluation untouched.
