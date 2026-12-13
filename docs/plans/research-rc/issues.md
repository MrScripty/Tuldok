# Candidate findings

|ID|Evidence and impact|Owner and disposition|Gate|
|---|---|---|---|
|I1 High|Size-only product checks allow false reproduction claims across managed dependencies.|Builder and adoption. Fix now with persisted tree identity and recheck at use.|I mutation and reuse tests|
|I2 High|Git comparison failure can appear clean.|Builder. Fix now and propagate uncertainty to publication.|I failure injection|
|I3 Medium|Presentation changes schedule recomputation.|Builder. Separate display labels from execution inputs.|I zero-job plan|
|W1 Medium|Reported intermittent chart creation failure.|Workspace. Investigate and test repeated creation, save and reopening.|W browser|
|P1 High|Current-tree export can omit the revision cited by a finding.|Desktop Git. Verify reconstruction and availability before recommending a sharing mode.|P independent clone|
