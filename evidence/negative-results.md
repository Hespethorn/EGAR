# Selected negative development evidence — bounded historical record

## Fixed SUFF projection comparison (historical R10)

| Members | Events | Full scan reads | Indexed count reads | Witness cutoff reads |
|---:|---:|---:|---:|---:|
|8|11|291|11|11|
|32|11|4971|11|11|
|128|11|81291|11|11|

15 trajectories / 33 events; 15/15 output comparisons passed. Per size: initialization reads respectively 140, 2480, 40640 for each path; counter updates 10 for count and 2 for witness; witness index insertions 14 incl initialization, deletions 4, replacement lookups 3. Consumer changes 4, explicit witness tuple changes 10. SQLite 3.46.1 / Python 3.13.5 replayed the same 15 trajectories using indexed EXISTS, trigger-maintained counts and scan; same outputs. No timing result, general full-semantics claim or independent formal sample. No exclusive witness-cutoff advantage established.

## R12 finite projection check
Historical development record reports eight analyst-coded source records and 243 synthetic truth-table controls: 251/251 direct rule vs SQLite CASE agreement. This projection was not rerun in the current publication review; its raw execution evidence is not included. Not independent episodes or adjudication; no method superiority or cost claim.

## Exit
The evidence did not establish standalone algorithm novelty or sufficient independent empirical contribution. This is a research investment decision, not proof of universal nonnovelty. No formal samples. Raw private logs, internal identifiers and patent candidates are deliberately not exported. See [release notes](../docs/release-notes.md) for scope and limitations.
