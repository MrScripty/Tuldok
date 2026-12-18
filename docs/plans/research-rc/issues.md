# Candidate findings

|ID|Evidence and impact|Owner and disposition|Gate|
|---|---|---|---|
|I1 High|Size-only product checks allow false reproduction claims across managed dependencies.|Builder and adoption. Fixed with persisted tree identity and recheck at use.|I mutation and reuse tests|
|I2 High|Git comparison failure can appear clean.|Builder. Fixed. Propagate uncertainty to publication.|I failure injection|
|I3 Medium|Presentation changes schedule recomputation.|Builder. Separated display labels from execution inputs.|I zero-job plan|
|I4 High|An external source can change independently of its imported copy.|Builder and import. Fixed. Check the approved file selection before reuse.|I external line import|
|W1 Medium|Reported intermittent chart creation failure.|Workspace. Fixed stale response overwrite and tested repeated creation, save and reopening.|W browser|
|P1 High|Current-tree export can omit the revision cited by a finding.|Desktop Git. Added ancestry and missing-file checks, snapshot warning and revision guard. Republished the two affected studies from reachable revisions.|P independent clone|
|V1 Medium|The browser harness could read the preceding route before navigation completed or click during reflow.|Acceptance harness. Wait for rendered controls and verify geometry before clicking.|V browser replay|
|V2 High|A full run stopped in an HTTP test when a worker collected the prior Tk interpreter. Desktop tests alone passed.|Desktop fixture. Collect callback cycles on the main thread after shutdown and assert the root was released. Eight desktop and HTTP client tests passed together.|V regression suite|
|V3 Medium|Curation receipt reported 9 px of page overflow at 390 px.|Workspace. Fixed drawer sizing and removed the narrow-screen test exception.|V browser layouts|
|V4 Medium|The generation retry test used a title change to trigger a request. Reuse after a rename is intentional.|Generation tests. `dbe41202` checks zero requests for a rename and three attempts after a prompt change.|V regression suite|
